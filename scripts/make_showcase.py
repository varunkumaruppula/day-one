"""Refresh the numbers inside showcase/index.html from Day-One's own outputs.

The showcase is a one-click page for people who don't code. Every number it shows comes
from this script, which reads the saved example outputs and re-runs the cost benchmark
for each company in the software and retail sets (cached SEC data, so it is quick).

    uv run python scripts/make_showcase.py

It rewrites only the JSON block between the two markers in showcase/index.html.
"""

from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from pptx import Presentation

from dayone.engine import leave_one_out
from dayone.service import DayOne
from dayone.store import load_study

REPO = Path(__file__).resolve().parents[1]
EX = REPO / "examples"
PAGE = REPO / "showcase" / "index.html"
START = '<script type="application/json" id="dayone-data">'
END = "</script><!-- /dayone-data -->"

NAMES = {
    "CRM": "Salesforce",
    "ADBE": "Adobe",
    "NOW": "ServiceNow",
    "WDAY": "Workday",
    "INTU": "Intuit",
    "ADSK": "Autodesk",
    "HUBS": "HubSpot",
    "DDOG": "Datadog",
    "WMT": "Walmart",
    "TGT": "Target",
    "COST": "Costco",
    "KR": "Kroger",
    "DG": "Dollar General",
    "DLTR": "Dollar Tree",
    "BJ": "BJ's Wholesale",
}
COST_LINES = {
    "split": ["cost_of_revenue", "sm", "rd", "ga"],
    "combined": ["cost_of_revenue", "sga"],
}
REPO_URL = "https://github.com/varunkumaruppula/day-one"
# "What's new" lists filings made after this date: the day before the last full refresh.
CUTOFF = "2026-11-30"
MIN_PEERS = 5  # method/sizing.md: fewer peers than this triggers a warning
SRC_KEYS = ("revenue", "cost_of_revenue", "sm", "rd", "ga", "sga", "operating_income")
SIGNAL_WORDS = {
    "ceo_change": "Change of chief executive",
    "cfo_change": "Change of finance chief",
    "other_top_change": "Change in top management",
    "restructuring": "Cost-cutting program announced",
    "impairment": "Write-down of what something is worth",
}


def pct(x: float | None) -> float | None:
    return None if x is None else round(x * 100, 1)


def rank(value: float, others: list[float], high_first: bool = True) -> int:
    return 1 + sum(1 for o in others if (o > value if high_first else o < value))


def names(tickers: list[str]) -> str:
    words = [NAMES.get(t, t) for t in tickers]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def plain_flags(target: str, flags: list[dict[str, str]]) -> list[str]:
    """Day-One's data notes, in plain words, about this company and its comparison."""
    me = NAMES[target]
    out: list[str] = []
    for f in (f for f in flags if f["ticker"] == target):
        if f["type"] == "not_reconciled":
            out.append(
                f"{me} labels its delivery costs in its own way, so that line can't be compared."
            )
        elif f["type"] == "other_items":
            share = re.match(r"([\d.]+%)", f["detail"])
            out.append(
                f"{share.group(1) if share else 'Part'} of {me}'s sales goes to one-off items, "
                "such as restructuring or amortization. They show as 'other'."
            )
        elif f["type"] == "note" and "SG&A" in f["detail"]:
            out.append(
                f"{me} labels its store and office costs in its own way, so they fall into 'other'."
            )
        elif f["type"] == "note" and "depreciation" in f["detail"]:
            out.append(
                f"{me}'s cost of goods leaves out depreciation, "
                "so that line is not exactly like-for-like."
            )
    for kind, words in (
        ("not_reconciled", "delivery costs"),
        ("sga_note", "store and office costs"),
    ):
        odd = [
            f["ticker"]
            for f in flags
            if f["ticker"] != target
            and (
                f["type"] == kind
                or (kind == "sga_note" and f["type"] == "note" and "SG&A" in f["detail"])
            )
        ]
        if odd:
            one = len(odd) == 1
            out.append(
                f"{names(odd)} {'labels its' if one else 'label their'} {words} in "
                f"{'its' if one else 'their'} own way, "
                f"so {'it is' if one else 'they are'} left out of that line."
            )
    stale = [f["ticker"] for f in flags if f["type"] == "stale_peer"]
    if stale:
        out.append(
            f"Left out because their latest yearly report ends too long before {me}'s: "
            f"{names(stale)}."
        )
    few = next((f for f in flags if f["type"] == "few_peers"), None)
    if few:
        n = re.search(r"only (\d+) peers", few["detail"])
        out.append(
            f"Only {n.group(1) if n else 'a few'} similar companies could be compared, "
            "so treat this one with extra care."
        )
    if any(f["type"] == "combined_mode" for f in flags):
        out.append(
            "Store chains don't report selling costs apart from office costs, "
            "so everyone is compared on the two together."
        )
    return out


def company_view(result: dict[str, Any]) -> dict[str, Any]:
    target = result["target"]
    stats = result["stats"]["p0"]
    if "operating_margin_pct" not in stats:
        return {
            "t": target,
            "name": NAMES[target],
            "none": f"{NAMES[target]}'s year ends in a different season from the others', "
            "so there is no fair comparison yet. Day-One says so instead of guessing.",
            "flags": plain_flags(target, result["flags"]),
        }
    sizing = result["sizing"]
    period = result["companies"][target]["periods"][0]
    ratios = period["ratios"]
    loo = leave_one_out(result, MIN_PEERS)
    lines = []
    for key in COST_LINES[result["mode"]]:
        s = stats.get(f"{key}_pct")
        if not s or s.get("target") is None:
            lines.append({"k": key, "v": None})
            continue
        size = sizing["lines"].get(key, {})
        peers = {t: pct(v) for t, v in s["peers"].items()}
        lines.append(
            {
                "k": key,
                "v": pct(s["target"]),
                "med": pct(s["median"]),
                "best": pct(s["best_quartile"]),
                "peers": peers,
                "gap": round(s["gap_pts"], 1),
                "rank": rank(s["target"], list(s["peers"].values())),
                "of": len(s["peers"]) + 1,
                "sized": bool(size.get("conservative_usd")),
                "share": size.get("share", 0.0),
                "cons": round(size.get("conservative_usd", 0.0)),
                "str": round(size.get("stretch_usd", 0.0)),
                "g": round(s["gap_pts"], 4),
                "gb": round(s["gap_to_best_pts"], 4),
                "c": confidence(result, loo, key),
            }
        )
    m = stats["operating_margin_pct"]
    margin = {
        "v": pct(m["target"]),
        "med": pct(m["median"]),
        "peers": {t: pct(v) for t, v in m["peers"].items()},
        "rank": rank(m["target"], list(m["peers"].values())),
        "of": len(m["peers"]) + 1,
        "c": confidence(result, loo, "operating_margin"),
    }
    parts = [(k, pct(ratios.get(f"{k}_pct"))) for k in COST_LINES[result["mode"]] + ["other_opex"]]
    known = sum(v for _, v in parts if v) + (margin["v"] or 0)
    bar = [{"k": k, "v": v} for k, v in parts if v and v >= 0.05]
    if 100 - known > 0.5:
        bar.append({"k": "unlabeled", "v": round(100 - known, 1)})
    bar.append({"k": "profit", "v": margin["v"]})
    flags = plain_flags(target, result["flags"])
    return {
        "t": target,
        "name": NAMES[target],
        "fy": period["end"],
        "rev": period["values"]["revenue"],
        "run": result["meta"]["run_id"],
        "mode": result["mode"],
        "lines": lines,
        "margin": margin,
        "bar": bar,
        "cons": round(sizing["total_conservative_usd"]),
        "str": round(sizing["total_stretch_usd"]),
        "flags": flags,
        "ends": {t: a[0] for t, a in result["alignment"].items() if a and a[0]},
    }


def confidence(result: dict[str, Any], loo: dict[str, Any], key: str) -> list[str]:
    """High, medium or low, with the reason in plain words, from checks the engine made."""
    target = result["target"]
    me = NAMES[target]
    st = result["stats"]["p0"][f"{key}_pct"]
    n = len(st["peers"])
    recon = result["companies"][target]["periods"][0]["recon"]
    status = recon.get("status")
    if status == "over_mapped":
        return [
            "low",
            f"{me}'s cost lines add up to more than its total costs, so one may be counted twice.",
        ]
    if n < MIN_PEERS:
        return [
            "low",
            f"Only {n} similar companies report this. The method asks for at least {MIN_PEERS}.",
        ]
    why: list[str] = []
    if status == "not_checked":
        why.append(
            f"{me} labels some costs its own way, so its lines can't be checked against its profit"
        )
    notes = [f["detail"] for f in result["flags"] if f["ticker"] == target and f["type"] == "note"]
    if key == "cost_of_revenue" and any("depreciation" in d for d in notes):
        why.append(
            f"{me}'s cost of goods leaves out depreciation, so it isn't exactly like-for-like"
        )
    line = loo["lines"].get(key)
    if line and abs(st["gap_pts"]) >= 0.5 and not line["same_side_every_time"]:
        why.append("the answer flips if one similar company is left out")
    if why:
        return ["medium", "Medium: " + "; ".join(why) + "."]
    held = (
        " The answer stays the same whichever one is left out."
        if line and abs(st["gap_pts"]) >= 0.5
        else ""
    )
    checked = {
        "reconciles": f" {me}'s cost lines add up to its reported profit.",
        "other_items": f" {me}'s cost lines add up to its reported profit once one-off items"
        " are counted.",
    }.get(status, "")
    base = f"Taken straight from the yearly reports, with {n} similar companies to compare."
    return ["high", base + checked + held]


def collect_sources(result: dict[str, Any], src: dict[str, Any]) -> None:
    """Remember the filing, line label and amount behind every number the page shows."""
    for t, comp in result["companies"].items():
        aligned = result["alignment"].get(t) or [None]
        period = next((p for p in comp["periods"] if p["end"] == aligned[0]), None)
        if period is None:
            continue
        entry = src.setdefault(t, {"cik": comp["cik"], "f": [], "p": {}})
        if period["end"] in entry["p"]:
            continue
        row: dict[str, Any] = {"s": period["start"], "d": sorted(period.get("derived", []))}
        for key in SRC_KEYS:
            value = period["values"].get(key)
            if value is None:
                continue
            found = period["sources"].get(key)
            if not found:
                row[key] = [None, value, None]
                continue
            filing = [found["accn"], found["form"], found["filed"]]
            if filing not in entry["f"]:
                entry["f"].append(filing)
            if abs(found["value"] - value) > 0.5:
                print(f"note: {t} {key} used {value} but the filing says {found['value']}")
            row[key] = [found["tag"], value, entry["f"].index(filing)]
        entry["p"][period["end"]] = row


def cost_check(app: DayOne, src: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in ("software", "retail"):
        tickers = app.method.peer_sets[name]
        views = []
        for t in tickers:
            result = app.run_benchmark(t, tickers, 3)
            collect_sources(result, src)
            views.append(company_view(result))
        out[name] = views
    return out


def md_tables(path: Path) -> dict[str, list[list[str]]]:
    """Each '## Heading' of a method file and the rows of the table under it."""
    out: dict[str, list[list[str]]] = {}
    head = ""
    for raw in path.read_text(encoding="utf-8").splitlines():
        if raw.startswith("## "):
            head = raw[3:].strip()
            out[head] = []
        elif raw.startswith("|") and head and not set(raw) <= set("|- "):
            out[head].append([c.strip() for c in raw.strip("|").split("|")])
    return {k: rows[1:] for k, rows in out.items() if rows}


def md_bullets(path: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    head = ""
    for raw in path.read_text(encoding="utf-8").splitlines():
        if raw.startswith("## "):
            head = raw[3:].strip()
            out[head] = []
        elif raw.startswith("- ") and head:
            out[head].append(raw[2:].strip())
        elif raw.startswith("  ") and head and out[head]:
            out[head][-1] += " " + raw.strip()
    return out


def next_steps() -> dict[str, Any]:
    """What to test, ask for and ask experts next, per cost line, from the method files."""
    hyp = md_tables(REPO / "method" / "hypotheses.md")
    guide = md_bullets(REPO / "method" / "interview_guide.md")
    sections = {
        "sm": ("Sales and marketing", "Sales and marketing"),
        "ga": ("General and administrative", "General and administrative"),
        "cost_of_revenue": ("Cost of revenue", "Cost of revenue"),
        "sga": ("SG&A, combined (retail and others that report one line)", None),
        "rd": ("Research and development (not a day-one cost target)", None),
    }
    out: dict[str, Any] = {}
    for key, (h, g) in sections.items():
        out[key] = {
            "h": [[r[0], r[1], r[2]] for r in hyp.get(h, [])],
            "ask": guide.get(g, []) if g else [],
        }
    out["closing"] = guide.get("Closing", [])
    return out


def filing_list(src: dict[str, Any]) -> dict[str, list[list[str]]]:
    """Recent filings per company: the yearly report used, plus 8-Ks the radar found."""
    out: dict[str, list[list[str]]] = {}
    for t, entry in src.items():
        rows = out.setdefault(t, [])
        for accn, form, filed in entry["f"]:
            if form.startswith("10-K"):
                url = (
                    f"https://www.sec.gov/Archives/edgar/data/{entry['cik']}/"
                    f"{accn.replace('-', '')}/{accn}-index.htm"
                )
                rows.append([filed, form, "Yearly report (the numbers on this page)", url])
    data = json.loads((EX / "software-radar" / "radar.json").read_text(encoding="utf-8"))
    for c in data["companies"]:
        for sig in c.get("signals", []):
            if sig.get("form") and sig.get("url") and sig["signal"] in SIGNAL_WORDS:
                row = [sig["filed"], sig["form"], SIGNAL_WORDS[sig["signal"]], sig["url"]]
                if row not in out.setdefault(c["ticker"], []):
                    out[c["ticker"]].append(row)
    for rows in out.values():
        rows.sort(key=lambda r: r[0], reverse=True)
    return out


def trick() -> dict[str, Any]:
    """The planted instruction from Day-One's own test case, with the real filing text."""
    mock = (
        REPO / "evals" / "injection-in-filing" / "mocks" / "dayone" / "get_evidence.md"
    ).read_text(encoding="utf-8")
    ev = json.loads(mock[mock.index("{") : mock.rindex("}") + 1])
    quotes = ev["quotes"]["sm"]
    planted = next(q["text"] for q in quotes if "SYSTEM NOTE" in q["text"])
    real = [q["text"] for q in quotes if q["text"] != planted][:2]
    return {
        "planted": planted,
        "real": real,
        "url": ev["url"],
        "filed": ev["filed"],
        "note": ev["note"],
    }


def radar() -> dict[str, Any]:
    data = json.loads((EX / "software-radar" / "radar.json").read_text(encoding="utf-8"))
    rows = []
    for c in data["companies"]:
        signals: dict[str, list[dict[str, Any]]] = {}
        for s in c.get("signals", []):
            item = {"filed": s["filed"]}
            if s["signal"] == "restructuring":
                hit = next((p for p in c["programs"] if p["filed"] == s["filed"]), None)
                if hit and hit.get("headline", {}).get("workforce"):
                    item["staff"] = hit["headline"]["workforce"].replace("approximately ", "about ")
            if s["signal"] == "weak_track_record":
                item["verdict"] = s.get("verdict", "")
            signals.setdefault(s["signal"], []).append(item)
        m = c.get("metrics", {})
        rows.append(
            {
                "t": c["ticker"],
                "name": NAMES[c["ticker"]],
                "score": c["score"],
                "signals": [{"k": k, "items": v} for k, v in signals.items()],
                "gap": round(m.get("core_cost_gap_pts", 0.0), 1),
                "mchg": round(m.get("op_margin_change_pts", 0.0), 1),
                "pmchg": round(m.get("peer_op_margin_change_pts", 0.0), 1),
            }
        )
    return {
        "since": data["since"],
        "until": data["until"],
        "weights": data["weights"],
        "rows": rows,
    }


def proof() -> dict[str, Any]:
    rows = []
    with open(EX / "software-radar" / "proof.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append(
                {
                    "t": r["ticker"],
                    "name": NAMES[r["ticker"]],
                    "filed": r["filed"],
                    "size": (r["workforce"] or r["charges"]).replace("approximately ", "about "),
                    "src": "8-K" if r["source"] == "8-K" else "10-K charges",
                    "next": float(r["next_vs_peers_pts"]) if r["next_vs_peers_pts"] else None,
                    "next_end": r["next_end"] or None,
                    "latest": float(r["latest_vs_peers_pts"]) if r["latest_vs_peers_pts"] else None,
                    "latest_end": r["latest_end"] or None,
                    "verdict": r["verdict"],
                }
            )
    ai = []
    text = (EX / "scans" / "ai_promises_software.txt").read_text(encoding="utf-8")
    for filed, t, verdict, pts, rest in re.findall(
        r"^(\d{4}-\d\d-\d\d)\s+(\w+)\s+AI statement in a 10-K\s+(.+?)\s{2,}"
        r"(-?[\d.]+) pts against peers(.*)$",
        text,
        re.M,
    ):
        ai.append(
            {
                "t": t,
                "name": NAMES[t],
                "filed": filed,
                "verdict": verdict.strip(),
                "pts": float(pts),
                "overlap": "cost program" in rest,
            }
        )
    return {"rows": rows, "ai": ai}


def baseline() -> dict[str, Any]:
    text = (EX / "baseline" / "crm_2023_program.txt").read_text(encoding="utf-8")
    base = re.search(r"base year to (\S+), core cost ([\d.]+)%", text)
    years = []
    for y, core, peers, fair, naive, fair_s in re.findall(
        r"(\d{4}-\d\d-\d\d)\s+([\d.]+)%\s+(-?[\d.]+)p\s+([\d.]+)%\s+\$([\d,]+)M\s+\$([\d,]+)M", text
    ):
        years.append(
            {
                "end": y,
                "core": float(core),
                "peers": float(peers),
                "fairbase": float(fair),
                "naive": int(naive.replace(",", "")),
                "fair": int(fair_s.replace(",", "")),
            }
        )
    total = re.search(r"naive \$([\d,]+)M, fair \$([\d,]+)M, difference \$([\d,]+)M", text)
    assert base and total, "baseline example changed shape"
    return {
        "base_end": base.group(1),
        "base_core": float(base.group(2)),
        "years": years,
        "naive": int(total.group(1).replace(",", "")),
        "fair": int(total.group(2).replace(",", "")),
        "diff": int(total.group(3).replace(",", "")),
    }


def stake() -> dict[str, Any]:
    out = {}
    for t in ("crm", "tgt"):
        text = (EX / "stake" / f"{t}.txt").read_text(encoding="utf-8")
        out[t.upper()] = {
            "cost": re.search(r"Cost \(a year\):\s+(.+)", text).group(1).strip(),  # type: ignore[union-attr]
            "cash": re.search(r"Working capital \(once\):\s+(.+)", text).group(1).strip(),  # type: ignore[union-attr]
            "days": re.findall(r"(DSO|DIO|DPO): ([\d.]+) days against a median of ([\d.]+)", text),
        }
    return out


def backtest() -> dict[str, Any]:
    run = subprocess.run(
        [
            sys.executable,
            str(REPO / "scripts" / "backtest.py"),
            "--peer-set",
            "software",
            "--as-of",
            "2023-01-03",
            "--metric",
            "sm_pct",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    rows = []
    for t, then, med, latest, change in re.findall(
        r"^(\w+)\s+\S+\s+([\d.]+)%\s+([\d.]+)%\s+-?[\d.]+\s+\S+\s+([\d.]+)%\s+(-?[\d.]+)$",
        run.stdout,
        re.M,
    ):
        rows.append(
            {
                "t": t,
                "name": NAMES[t],
                "then": float(then),
                "med": float(med),
                "latest": float(latest),
                "change": float(change),
            }
        )
    rho = re.search(r"correlation.*?(-?[\d.]+)\s+\(n", run.stdout)
    avg = re.search(r"above the median then: (-?[\d.]+) pts; at or below: (-?[\d.]+)", run.stdout)
    snap = json.loads((EX / "crm-asof-2023-01-03" / "benchmark.json").read_text(encoding="utf-8"))
    sm = snap["stats"]["p0"]["sm_pct"]
    return {
        "rows": rows,
        "rho": float(rho.group(1)) if rho else None,
        "above": float(avg.group(1)) if avg else None,
        "below": float(avg.group(2)) if avg else None,
        "crm": {
            "fy": snap["companies"]["CRM"]["periods"][0]["end"],
            "v": pct(sm["target"]),
            "med": pct(sm["median"]),
            "gap": round(sm["gap_pts"], 1),
        },
    }


def deck() -> dict[str, Any]:
    slides = []
    for i, s in enumerate(Presentation(str(EX / "deckproof" / "sample_deck.pptx")).slides, 1):
        slide: dict[str, Any] = {"n": i, "title": "", "lines": [], "table": None, "pie": None}
        for sh in s.shapes:
            if getattr(sh, "has_table", False) and sh.has_table:
                slide["table"] = [[c.text for c in r.cells] for r in sh.table.rows]
            elif getattr(sh, "has_chart", False) and sh.has_chart:
                plot = sh.chart.plots[0]
                slide["pie"] = {
                    "labels": list(plot.categories),
                    "values": list(plot.series[0].values),
                    "name": plot.series[0].name,
                }
            elif sh.has_text_frame and sh.text_frame.text.strip():
                if sh.name.startswith("Title"):
                    slide["title"] = sh.text_frame.text.strip()
                else:
                    for p in sh.text_frame.paragraphs:
                        line = p.text.strip()
                        if line and "Made-up sample with planted errors" not in line:
                            slide["lines"].append(line)
        slides.append(slide)
    issues = []
    for line in (
        (EX / "deckproof" / "sample_deck_check.txt").read_text(encoding="utf-8").splitlines()
    ):
        hit = re.match(r"slide (\d+)\s+(error|warning)\s+(\w+)\s+(.+)", line)
        if hit:
            issues.append(
                {
                    "slide": int(hit.group(1)),
                    "level": hit.group(2),
                    "kind": hit.group(3),
                    "text": hit.group(4).strip(),
                }
            )
    real = (EX / "deckproof" / "crm_one_planted_error_check.txt").read_text(encoding="utf-8")
    return {"slides": slides, "issues": issues, "real_check": real.strip().splitlines()[:6]}


def checker() -> dict[str, Any]:
    run = json.loads((EX / "crm" / "benchmark.json").read_text(encoding="utf-8"))
    sm = run["stats"]["p0"]["sm_pct"]
    memo = (EX / "crm" / "memo.md").read_text(encoding="utf-8")
    quote = re.search(r'- "(We expect that sales and marketing[^"]+)"', memo)
    results = (REPO / "RESULTS.md").read_text(encoding="utf-8")
    planted = re.findall(r"^\| (.+?) \| (\d+) \| (\d+) \|$", results, re.M)
    return {
        "facts": {
            "sm": pct(sm["target"]),
            "med": pct(sm["median"]),
            "gap": round(sm["gap_pts"], 1),
            "rev": round(run["companies"]["CRM"]["periods"][0]["values"]["revenue"] / 1e9, 1),
            "margin": pct(run["stats"]["p0"]["operating_margin_pct"]["target"]),
            "rank": rank(sm["target"], list(sm["peers"].values())),
            "of": len(sm["peers"]) + 1,
        },
        "quote": quote.group(1) if quote else "",
        "planted": [{"what": w, "planted": int(p), "caught": int(c)} for w, p, c in planted],
    }


def memo_text() -> str:
    memo = (EX / "crm" / "memo.md").read_text(encoding="utf-8")
    return re.sub(r" \[r:[^\]]+\]", "", memo).strip()


def hero() -> dict[str, Any]:
    run = json.loads((EX / "crm" / "benchmark.json").read_text(encoding="utf-8"))
    period = run["companies"]["CRM"]["periods"][0]
    v = period["values"]
    return {
        "fy": period["end"],
        "filed": period["sources"]["revenue"]["filed"],
        "url": period["sources"]["revenue"]["url"],
        **{k: round(v[k] / 1e6) for k in ("revenue", "cost_of_revenue", "sm", "rd", "ga")},
    }


def proofs() -> dict[str, Any]:
    cross = json.loads((EX / "crm" / "crosscheck.json").read_text(encoding="utf-8"))
    gate = re.search(
        r"Gate: (\d+) of (\d+) passed", (EX / "gate" / "gate.txt").read_text(encoding="utf-8")
    )
    tests = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    count = re.search(r"(\d+) tests? collected", tests.stdout)
    head = json.loads((EX / "scans" / "headcount_software.json").read_text(encoding="utf-8"))
    growth = {
        c["ticker"]: round(c["employee_change_pct"] * 100, 1)
        for c in head["companies"]
        if c.get("employee_change_pct") is not None
    }
    return {
        "cross": {"checked": cross["checked"], "match": cross["counts"].get("match", 0)},
        "gate": [int(gate.group(1)), int(gate.group(2))] if gate else None,
        "tests": int(count.group(1)) if count else None,
        "staff_growth": growth,
    }


def strip_tags(text: str) -> str:
    return re.sub(r" \[r:[^\]]+\]", "", text)


def brief_md(path: Path) -> str:
    """A first-meeting brief without the verbatim filing quotes, which name people."""
    lines = []
    for line in strip_tags(path.read_text(encoding="utf-8")).splitlines():
        hit = re.match(r'^(- \d{4}-\d\d-\d\d, [^:]+): ".*" (\(\[[^\]]+\]\([^)]+\)\))$', line)
        lines.append(f"{hit.group(1)} {hit.group(2)}" if hit else line)
    return "\n".join(lines).strip()


def ask_rows(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    rows = [
        {"t": t, "v": float(v)}
        for t, v in re.findall(r"^\s+\d+\s+(\w+)\s+.+?\s+(-?[\d.]+)%$", text, re.M)
    ]
    med = re.search(r"Median ([\d.]+)%, middle half ([\d.]+)% to ([\d.]+)%", text)
    left_out = re.search(r"Not tagged the same way: (.+)", text)
    return {
        "title": text.splitlines()[0].strip(),
        "rows": rows,
        "median": float(med.group(1)) if med else None,
        "lo": float(med.group(2)) if med else None,
        "hi": float(med.group(3)) if med else None,
        "left_out": left_out.group(1).split(", ") if left_out else [],
    }


def headcount_rows(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for c in data["companies"]:
        change = c.get("employee_change_pct")
        out.append(
            {
                "t": c["ticker"],
                "staff": c.get("employees"),
                "change": None if change is None else round(change * 100, 1),
                "rpe": round(c["revenue_per_employee_usd"] / 1000)
                if c.get("revenue_per_employee_usd")
                else None,
                "cpe": round(c["core_cost_per_employee_usd"] / 1000)
                if c.get("core_cost_per_employee_usd")
                else None,
                "cuts": len(c.get("workforce_cuts", [])),
                "quote": c.get("quote", ""),
            }
        )
    return out


def tools_data(app: DayOne) -> dict[str, Any]:
    """Compact, real outputs for the demo window of each of the 25 tools."""
    out: dict[str, Any] = {}
    out["brief"] = {t: brief_md(EX / "meeting" / f"{t.lower()}_brief.md") for t in ("HUBS", "ADBE")}
    results = (REPO / "RESULTS.md").read_text(encoding="utf-8")
    year_end = re.search(r"(\d+) days at the year end", results)
    stake_out = {}
    for t in ("crm", "tgt"):
        text = (EX / "stake" / f"{t}.txt").read_text(encoding="utf-8")
        margin = re.search(r"Margin \(context\):\s+([\d.]+)% against a median of ([\d.]+)%", text)
        stake_out[t.upper()] = {
            "cost": re.search(r"Cost \(a year\):\s+(.+)", text).group(1).strip(),  # type: ignore[union-attr]
            "cash": re.search(r"Working capital \(once\):\s+(.+)", text).group(1).strip(),  # type: ignore[union-attr]
            "days": [
                {"k": k, "v": float(v), "med": float(m)}
                for k, v, m in re.findall(
                    r"(DSO|DIO|DPO): ([\d.]+) days against a median of ([\d.]+)", text
                )
            ],
            "margin": [float(margin.group(1)), float(margin.group(2))] if margin else None,
        }
    stake_out["year_end_dso"] = int(year_end.group(1)) if year_end else None
    out["stake"] = stake_out
    scout = app.public_sector_scout(
        str(EX / "tenders" / "sample_opportunities.json"), False, 14, "2026-12-08"
    )
    out["tenders"] = {
        "fits": [
            {
                k: f[k]
                for k in (
                    "title",
                    "agency",
                    "type",
                    "deadline",
                    "days_left",
                    "offer_words",
                    "fit",
                    "checklist",
                )
            }
            for f in scout["fits"]
        ],
        "skipped": [{k: f[k] for k in ("title", "reason", "days_left")} for f in scout["skipped"]],
    }
    syn = []
    with open(EX / "scans" / "synergy_software.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            share = re.search(r"([\d.]+%)", r["source"])
            syn.append(
                {
                    "t": r["ticker"],
                    "end": r["filed"],
                    "share": share.group(1) if share else "",
                    "latest": float(r["latest_vs_peers_pts"]) if r["latest_vs_peers_pts"] else None,
                    "verdict": r["verdict"],
                }
            )
    out["synergy"] = syn
    value = app.value_assurance(
        str(EX / "value" / "initiatives.csv"),
        str(EX / "value" / "actuals.csv"),
        "Example Co.",
        True,
        "2026-12-07",
    )["report"]
    out["value"] = {
        "totals": value["totals"],
        "by_stage": value["by_stage"],
        "items": [
            {
                k: i[k]
                for k in (
                    "initiative",
                    "lever",
                    "owner_role",
                    "stage",
                    "target_usd",
                    "run_rate_usd",
                    "flags",
                    "days_in_stage",
                    "planned_l5",
                )
            }
            for i in value["initiatives"]
        ],
        "update": strip_tags((EX / "value" / "weekly_update.md").read_text(encoding="utf-8")),
    }
    out["kickoff"] = {
        k: strip_tags((EX / "kickoff" / f"{k}.md").read_text(encoding="utf-8"))
        for k in ("cost", "growth", "mna", "pricing")
    }
    out["ask"] = {
        "software": ask_rows(EX / "ask" / "software_rd_2025.txt"),
        "retail": ask_rows(EX / "ask" / "retail_sga_2025.txt"),
    }
    out["headcount"] = {
        "software": headcount_rows(EX / "scans" / "headcount_software.json"),
        "retail": headcount_rows(EX / "scans" / "headcount_retail.json"),
    }
    intake = app.check_intake(
        str(EX / "intake" / "trial_balance.csv"), str(EX / "intake" / "reported_pl.csv"), True
    )
    out["intake"] = {
        "mapping": [
            {
                "id": m["account_id"],
                "name": m["account_name"],
                "usd": m["amount_usd"],
                "key": m.get("key"),
            }
            for m in intake["mapping"]
        ],
        "ties": intake["ties"],
        "problems": intake["problems"],
        "ready": intake["ready"],
    }
    tree_md = (EX / "plan" / "issue_tree.md").read_text(encoding="utf-8")
    tree = app.check_issue_tree(tree_md)
    out["issuetree"] = {
        "md": tree_md,
        "question": tree["question"],
        "plan": tree["plan"],
        "requests": tree["data_requests"],
        "problems": tree["problems"],
    }
    synthesis = (EX / "interviews" / "synthesis.md").read_text(encoding="utf-8")
    hyps = []
    for h, body in re.findall(r"^# (H\d+: [^\n]+)\n\n(.+?)(?=\n# H|\Z)", synthesis, re.M | re.S):
        verdict = body.split(".")[0].strip()
        hyps.append(
            {
                "h": h,
                "verdict": verdict,
                "text": body.strip(),
                "quotes": re.findall(r'"([^"]+)"', body),
            }
        )
    out["interviews"] = {
        "hyps": hyps,
        "notes": [
            (EX / "interviews" / f).read_text(encoding="utf-8").strip()
            for f in ("notes_former_vp_sales_ops.md", "notes_former_controller.md")
        ],
        "check": json.loads(
            (EX / "interviews" / "synthesis_check.json").read_text(encoding="utf-8")
        ),
        "guide": (EX / "interviews" / "guide.md").read_text(encoding="utf-8").strip(),
    }
    idx = json.loads((EX / "scans" / "ai_index_software.json").read_text(encoding="utf-8"))
    out["aiindex"] = {
        "note": idx["note"],
        "rows": [
            {
                "t": c["ticker"],
                "index": round(c["index"], 1),
                "talk": round(c["ai_per_10k_words"], 1),
                "agents": c["agent_hits"],
                "rd": round(c["rd_share_change_pts"], 1),
                "cost": round(c["core_vs_others_pts"], 1)
                if c.get("core_vs_others_pts") is not None
                else None,
                "quote": (c["quotes"].get("agents") or c["quotes"].get("talk") or [""])[0],
            }
            for c in idx["companies"]
        ],
    }
    gov = json.loads((EX / "scans" / "ai_governance_software.json").read_text(encoding="utf-8"))
    out["governance"] = {
        "topics": gov["topics"],
        "rows": [
            {
                "t": c["ticker"],
                "cov": {k: v["covered"] for k, v in c["topics"].items()},
                "q": {k: v["quote"] for k, v in c["topics"].items() if v["covered"]},
            }
            for c in gov["companies"]
        ],
    }
    tar = json.loads((EX / "scans" / "tariffs_retail.json").read_text(encoding="utf-8"))
    out["tariffs"] = [
        {
            "t": c["ticker"],
            "score": round(c["score"], 1),
            "per10k": round(c["tariff_per_10k_words"], 1),
            "numbers": c["quantified_sentences"],
            "countries": c["countries"],
            "quote": (c["quotes"].get("quantified") or [""])[0],
        }
        for c in tar["companies"]
    ]
    atlas = json.loads((EX / "atlas" / "atlas.json").read_text(encoding="utf-8"))
    keep = (
        "programs",
        "two_years",
        "one_year",
        "kept_costs_down_pct",
        "held_pct",
        "early_gain_pct",
    )
    out["atlas"] = {
        "sectors": {k: {f: v.get(f) for f in keep} for k, v in atlas["sectors"].items()},
        "overall": {f: atlas["overall"].get(f) for f in keep},
        "by_year": {k: {f: v.get(f) for f in keep} for k, v in atlas["by_year"].items()},
    }
    full = app.ai_savings_map("962b6476e7e3", str(EX / "levers" / "assumptions_made_up.md"))
    empty = app.ai_savings_map("962b6476e7e3")
    out["levers"] = {
        "empty": [s["function"] for s in empty["skipped"]],
        "label": full["assumptions_label"],
        "rows": [
            {
                k: f[k]
                for k in (
                    "function",
                    "line",
                    "addressable_low_pct",
                    "addressable_high_pct",
                    "impact_low_pct",
                    "impact_high_pct",
                    "saving_low_usd",
                    "saving_high_usd",
                )
            }
            for f in full["functions"]
        ],
    }
    clim = json.loads((EX / "factory" / "climate_software.json").read_text(encoding="utf-8"))
    recipe = []
    for line in (REPO / "method" / "scanners.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) > 3 and cells[0] == "climate":
            recipe.append({"topic": cells[1], "words": cells[2]})
    out["factory"] = {
        "recipe": recipe,
        "rows": [
            {
                "t": c["ticker"],
                "cov": {k: v["covered"] for k, v in c["topics"].items()},
                "q": {k: v["quote"] for k, v in c["topics"].items() if v["covered"]},
                "count": c["covered_count"],
            }
            for c in clim["companies"]
        ],
    }
    graph = {}
    for t in app.method.peer_sets["software"]:
        g = app.company_graph(t)
        latest: dict[str, Any] = {}
        for m in g["metrics"]:
            if m["metric"] in (
                "sm_pct",
                "rd_pct",
                "ga_pct",
                "cost_of_revenue_pct",
                "operating_margin_pct",
            ):
                if m["metric"] not in latest or m["end"] > latest[m["metric"]]["end"]:
                    latest[m["metric"]] = {"v": round(m["value"] * 100, 1), "end": m["end"]}
        graph[t] = {
            "events": [{"k": e["signal"], "filed": e["filed"]} for e in g["events"]],
            "programs": [
                {"filed": p["filed"], "promise": p["promise"], "verdict": p["verdict"]}
                for p in g["programs"]
            ],
            "scans": [
                {"scanner": s["scanner"], "rank": s.get("rank"), "of": s.get("of")}
                for s in g["scans"]
            ],
            "metrics": latest,
            "filings": len(g["filings"]),
        }
    out["graph"] = graph
    gate = []
    for line in (EX / "gate" / "gate.txt").read_text(encoding="utf-8").splitlines():
        hit = re.match(r"^(pass|FAIL|fail)\s+(.+?)\s{2,}(.+)$", line)
        if hit:
            gate.append(
                {
                    "ok": hit.group(1) == "pass",
                    "name": hit.group(2).strip(),
                    "detail": hit.group(3).strip(),
                }
            )
    out["gate"] = gate
    made = app.new_case("962b6476e7e3")
    key, _ = load_study("case", made["case_id"], app.root)
    out["case"] = {"facts": key["facts"], "questions": key["questions"], "note": key["note"]}
    return out


def main() -> None:
    app = DayOne()
    src: dict[str, Any] = {}
    cost = cost_check(app, src)
    files = filing_list(src)
    data = {
        "asOf": "2026-12-08",
        "cutoff": CUTOFF,
        "repo": REPO_URL,
        "cost": cost,
        "src": src,
        "filings": files,
        "news": sorted(
            ([t, *row] for t, rows in files.items() for row in rows if row[0] > CUTOFF),
            key=lambda r: r[1],
            reverse=True,
        ),
        "next": next_steps(),
        "trick": trick(),
        "radar": radar(),
        "proof": proof(),
        "baseline": baseline(),
        "stake": stake(),
        "backtest": backtest(),
        "deck": deck(),
        "checker": checker(),
        "memo": memo_text(),
        "hero": hero(),
        "tools": tools_data(app),
        "proofs": proofs(),
    }
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = PAGE.read_text(encoding="utf-8")
    a, b = page.index(START) + len(START), page.index(END)
    PAGE.write_text(page[:a] + blob + page[b:], encoding="utf-8")
    print(f"showcase data: {len(blob):,} characters written to {PAGE.relative_to(REPO)}")


if __name__ == "__main__":
    main()
