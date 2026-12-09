"""Build the shareable outputs of a run: an Excel workbook with live formulas and a
self-contained HTML report. Every number traces back to an SEC filing."""

from __future__ import annotations

import html
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

DRAFT = "Draft for consultant review. Not investment advice. Public SEC data only."
LINES = [
    ("revenue", "Revenue"),
    ("cost_of_revenue", "Cost of revenue"),
    ("sm", "Sales and marketing"),
    ("rd", "Research and development"),
    ("ga", "General and administrative"),
    ("sga", "SG&A"),
    ("operating_income", "Operating income"),
]
RATIO_COLUMNS = [  # (metric, label, numerator column in Inputs)
    ("cost_of_revenue_pct", "Cost of revenue", "E"),
    ("sm_pct", "Sales and marketing", "F"),
    ("rd_pct", "Research and development", "G"),
    ("ga_pct", "General and administrative", "H"),
    ("sga_pct", "SG&A", "I"),
    ("gross_margin_pct", "Gross margin", None),
    ("operating_margin_pct", "Operating margin", "J"),
]
COST_METRICS = ["cost_of_revenue_pct", "sm_pct", "rd_pct", "ga_pct", "sga_pct"]
PCT, USD = "0.0%", '$#,##0.0,,"M"'
BOLD, BLUE, HEAD = Font(bold=True), Font(color="0000FF"), PatternFill("solid", fgColor="E7F1FB")


def fmt_pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def fmt_usd(value: float | None) -> str:
    if value is None:
        return "n/a"
    if abs(value) >= 1e9:
        return f"${value / 1e9:.2f}B"
    return f"${value / 1e6:.0f}M"


def _rows(result: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """(ticker, aligned latest period) for the target and every included peer."""
    rows = []
    for ticker in [result["target"], *result["peers"]]:
        company = result["companies"][ticker]
        end = result["alignment"][ticker][0]
        period = next(p for p in company["periods"] if p["end"] == end)
        if period["recon"].get("status") != "over_mapped":
            rows.append((ticker, period))
    return rows


def build_workbook(result: dict[str, Any], path: Path) -> Path:
    wb = Workbook()
    meta = result["meta"]
    readme = wb.active
    readme.title = "Read me"
    readme.append([f"Day-One cost benchmark: {result['target']} vs {len(result['peers'])} peers"])
    readme["A1"].font = Font(bold=True, size=14)
    for row in [
        [DRAFT],
        [],
        ["Run ID", meta["run_id"]],
        ["Method version", meta["method_version"]],
        ["Engine version", meta["engine_version"]],
        ["Data as of", meta.get("as_of") or "latest filings"],
        ["Generated (UTC)", meta["generated_at"]],
        [],
        [
            "How to use",
            "Blue cells on the Assumptions sheet are inputs. Change one and the "
            "Sizing sheet updates. Check columns compare each formula with the engine.",
        ],
        [],
        ["Flags"],
        *[[f["type"], f"{f['ticker']}: {f['detail']}"] for f in result["flags"]],
    ]:
        readme.append(row)
    readme.column_dimensions["A"].width = 22
    readme.column_dimensions["B"].width = 110

    rows = _rows(result)
    last = len(rows) + 1
    inputs = wb.create_sheet("Inputs")
    inputs.append(["Company", "Ticker", "Period end", *[label for _, label in LINES], "Source"])
    for ticker, period in rows:
        name = result["companies"][ticker]["name"]
        source = period["sources"].get("revenue", {})
        inputs.append(
            [
                name,
                ticker,
                period["end"],
                *[period["values"].get(key) for key, _ in LINES],
                source.get("url", ""),
            ]
        )
        cell = inputs.cell(row=inputs.max_row, column=11)
        if cell.value:
            cell.hyperlink, cell.style = cell.value, "Hyperlink"
    for col in range(4, 11):
        for r in range(2, last + 1):
            inputs.cell(row=r, column=col).number_format = USD

    ratios = wb.create_sheet("Ratios")
    ratios.append(["Company", "Ticker", *[label for _, label, _ in RATIO_COLUMNS]])
    for r in range(2, last + 1):
        ratios.cell(row=r, column=1, value=f"=Inputs!A{r}")
        ratios.cell(row=r, column=2, value=f"=Inputs!B{r}")
        for c, (_metric, _label, source_col) in enumerate(RATIO_COLUMNS, start=3):
            if source_col is None:  # gross margin = 1 - cost of revenue share
                formula = f'=IF(C{r}="","",1-C{r})'
            else:
                formula = f'=IF(Inputs!{source_col}{r}="","",Inputs!{source_col}{r}/Inputs!D{r})'
            ratios.cell(row=r, column=c, value=formula).number_format = PCT

    stats_sheet = wb.create_sheet("Peer stats")
    stats_sheet.append(
        [
            "Metric",
            "Target",
            "Peer median",
            "25th percentile",
            "75th percentile",
            "Gap to median (pts)",
            "Engine median",
            "Check",
        ]
    )
    p0 = result["stats"].get("p0", {})
    stat_row: dict[str, int] = {}
    for c, (metric, label, _) in enumerate(RATIO_COLUMNS, start=3):
        if metric not in result["metrics"] or metric not in p0:
            continue
        col = get_column_letter(c)
        span = f"Ratios!{col}3:{col}{last}"
        r = stats_sheet.max_row + 1
        stat_row[metric] = r
        stats_sheet.append(
            [
                label,
                f"=Ratios!{col}2",
                f"=MEDIAN({span})",
                f"=_xlfn.QUARTILE.INC({span},1)",
                f"=_xlfn.QUARTILE.INC({span},3)",
                f'=IF(B{r}="","",(B{r}-C{r})*100)',
                p0[metric]["median"],
                f'=IF(ABS(C{r}-G{r})<0.000001,"OK","CHECK")',
            ]
        )
        for col_letter in "BCDEG":
            stats_sheet[f"{col_letter}{r}"].number_format = PCT
        stats_sheet[f"F{r}"].number_format = "0.0"

    assumptions = wb.create_sheet("Assumptions")
    assumptions.append(["Line", "Addressable share", "Source"])
    sizing_sheet = wb.create_sheet("Sizing")
    sizing_sheet.append(
        [
            "Line",
            "Target",
            "Peer median",
            "Best quartile",
            "Revenue",
            "Addressable share",
            "Conservative",
            "Stretch",
            "Engine conservative",
            "Engine stretch",
            "Check",
        ]
    )
    for key, line in result["sizing"]["lines"].items():
        metric = f"{key}_pct"
        if not line["sized"] or metric not in stat_row:
            continue
        assumptions.append(
            [line["bucket"], line["share"], f"method/sizing.md v{meta['method_version']}"]
        )
        a = assumptions.max_row
        assumptions[f"B{a}"].font, assumptions[f"B{a}"].number_format = BLUE, "0%"
        s = stat_row[metric]
        r = sizing_sheet.max_row + 1
        sizing_sheet.append(
            [
                line["bucket"],
                f"='Peer stats'!B{s}",
                f"='Peer stats'!C{s}",
                f"='Peer stats'!D{s}",
                "=Inputs!D2",
                f"=Assumptions!B{a}",
                f"=MAX(0,B{r}-C{r})*E{r}*F{r}",
                f"=MAX(0,B{r}-D{r})*E{r}*F{r}",
                line.get("conservative_usd", 0.0),
                line.get("stretch_usd", 0.0),
                f'=IF(AND(ABS(G{r}-I{r})<1,ABS(H{r}-J{r})<1),"OK","CHECK")',
            ]
        )
        for col_letter in "BCD":
            sizing_sheet[f"{col_letter}{r}"].number_format = PCT
        sizing_sheet[f"F{r}"].number_format = "0%"
        for col_letter in "EGHIJ":
            sizing_sheet[f"{col_letter}{r}"].number_format = USD
    first, end = 2, sizing_sheet.max_row
    sizing_sheet.append(
        ["Total", None, None, None, None, None, f"=SUM(G{first}:G{end})", f"=SUM(H{first}:H{end})"]
    )
    for col_letter in "GH":
        sizing_sheet[f"{col_letter}{sizing_sheet.max_row}"].number_format = USD

    sources = wb.create_sheet("Sources")
    sources.append(
        [
            "Company",
            "Line",
            "XBRL tag",
            "Value",
            "Period start",
            "Period end",
            "Form",
            "Filed",
            "Accession",
            "Filing",
        ]
    )
    for ticker, period in rows:
        for key, fact in period["sources"].items():
            sources.append(
                [
                    ticker,
                    key,
                    fact["tag"],
                    fact["value"],
                    fact["start"],
                    fact["end"],
                    fact["form"],
                    fact["filed"],
                    fact["accn"],
                    fact["url"],
                ]
            )
            cell = sources.cell(row=sources.max_row, column=10)
            cell.hyperlink, cell.style = fact["url"], "Hyperlink"
            sources.cell(row=sources.max_row, column=4).number_format = "#,##0"

    for sheet in wb.worksheets[1:]:
        for cell in sheet[1]:
            cell.font, cell.fill = BOLD, HEAD
        for i in range(1, sheet.max_column + 1):
            sheet.column_dimensions[get_column_letter(i)].width = 18
    inputs.column_dimensions["A"].width = 34
    wb.save(path)
    return path


def _bars(result: dict[str, Any]) -> str:
    p0 = result["stats"].get("p0", {})
    metrics = [m for m in COST_METRICS if m in p0 and "target" in p0[m]]
    if not metrics:
        return ""
    top = max(max(p0[m]["target"], p0[m]["median"], p0[m]["best_quartile"]) for m in metrics)
    width, label_w, bar_h, gap = 640, 190, 14, 8
    group_h = 3 * (bar_h + 4) + gap + 16
    height = len(metrics) * group_h + 10
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Cost lines as a share '
        f'of revenue: target versus peer median and best quartile" class="bars">'
    ]
    y = 10
    series = [
        ("target", "Target", "#1f6feb"),
        ("median", "Peer median", "#8c959f"),
        ("best_quartile", "Best quartile", "#2da44e"),
    ]
    for metric in metrics:
        st = p0[metric]
        name = html.escape(_label(metric))
        parts.append(f'<text x="0" y="{y + 10}" class="m">{name}</text>')
        y += 16
        for field, label, color in series:
            w = (width - label_w - 70) * st[field] / top
            parts.append(
                f'<text x="0" y="{y + 11}" class="s">{label}</text>'
                f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" rx="3" '
                f'fill="{color}"/><text x="{label_w + w + 6:.1f}" y="{y + 11}" class="s">'
                f"{fmt_pct(st[field])}</text>"
            )
            y += bar_h + 4
        y += gap
    parts.append("</svg>")
    return "".join(parts)


EXTRA_LABELS = {
    "other_opex_pct": "Other operating items",
    "opex_pct": "Total operating expenses",
    "sbc_pct": "Stock-based compensation",
}


def _label(metric: str) -> str:
    found = next((label for m, label, _ in RATIO_COLUMNS if m == metric), None)
    return found or EXTRA_LABELS.get(metric, metric)


def _sizing_row(line: dict[str, Any]) -> str:
    esc = html.escape
    share = f"{line['share']:.0%}" if line["sized"] else "\u2013"
    note = line.get("sense_check", line.get("note", ""))
    return (
        f"<tr><th scope='row'>{esc(line['bucket'])}</th><td>{fmt_pct(line['target_pct'])}</td>"
        f"<td>{fmt_pct(line['median_pct'])}</td><td>{fmt_pct(line['best_pct'])}</td>"
        f"<td>{share}</td><td>{fmt_usd(line.get('conservative_usd'))}</td>"
        f"<td>{fmt_usd(line.get('stretch_usd'))}</td><td>{esc(note)}</td></tr>"
    )


def _checks(extras: dict[str, Any]) -> str:
    """The automatic checks and searches saved with the run, if any were run."""
    esc = html.escape
    parts: list[str] = []
    check = extras.get("crosscheck")
    if check:
        counts = ", ".join(
            f"{n} {status.replace('_', ' ')}" for status, n in sorted(check["counts"].items())
        )
        problems = "".join(
            f"<li>{esc(r['status'].replace('_', ' '))}: {esc(r['company'])} {esc(r['line'])} "
            f"{esc(r['period_end'])}</li>"
            for r in check["rows"]
            if r["status"] != "match"
        )
        parts.append(
            "<h3>Numbers found in the filed 10-Ks</h3>"
            f"<p>Checked {check['checked']} numbers against the tags inside "
            f"{check['documents']} filed 10-K documents: {esc(counts)}.</p>"
            + (f"<ul>{problems}</ul>" if problems else "")
        )
    robust = extras.get("robustness")
    if robust and robust.get("lines"):
        rows = ""
        for line in robust["lines"].values():
            dollars = (
                f"{fmt_usd(line['low_conservative_usd'])} to "
                f"{fmt_usd(line['high_conservative_usd'])}"
                if line["sized"] and line["gap_pts"] > 0
                else "–"
            )
            rows += (
                f"<tr><th>{esc(line['bucket'])}</th><td>{line['gap_pts']:.1f}</td>"
                f"<td>{line['low_gap_pts']:.1f} to {line['high_gap_pts']:.1f}</td>"
                f"<td>{'yes' if line['same_side_every_time'] else '<b>no</b>'}"
                f"{' (fragile)' if line['fragile'] else ''}</td>"
                f"<td>{esc(', '.join(line['biggest_move_when_dropping']) or 'none moves it')}</td>"
                f"<td>{dollars}</td></tr>"
            )
        parts.append(
            "<h3>Leave one peer out</h3><p>Each peer is dropped in turn and the median is "
            "recomputed. Fragile: fewer than the minimum peers remain.</p>"
            "<table><thead><tr><th>Line</th><th>Gap (pts)</th><th>Dropping one peer</th>"
            "<th>Same side every time</th><th>Biggest move when dropping</th>"
            "<th>Conservative range</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>"
        )
    actions = extras.get("cost_actions")
    if actions:
        items = "".join(
            f"<li><b>{esc(a['ticker'])}</b> · <a href='{esc(a['url'])}'>8-K filed "
            f"{esc(a['filed'])}</a>"
            + (f": “{esc(a['quotes'][0])}”" if a["quotes"] else "")
            + "</li>"
            for a in actions["actions"]
        )
        without = ", ".join(actions["companies_without"]) or "none"
        parts.append(
            "<h3>Cost actions announced (8-K Item 2.05)</h3>"
            f"<p>From {esc(actions['since'])} to {esc(actions['until'])}. "
            f"No Item 2.05 filing: {esc(without)}.</p>"
            f"<ul>{items or '<li>None found.</li>'}</ul>"
        )
    return "".join(parts)


def render_html(
    result: dict[str, Any],
    evidence: dict[str, dict[str, Any]] | None = None,
    extras: dict[str, Any] | None = None,
) -> str:
    esc = html.escape
    meta, target = result["meta"], result["target"]
    company = result["companies"][target]
    rows = _rows(result)
    p0 = result["stats"].get("p0", {})
    metrics = [m for m, _, _ in RATIO_COLUMNS if m in result["metrics"] and m in p0]

    def cell(ticker: str, period: dict[str, Any], metric: str) -> str:
        value = period["ratios"].get(metric)
        return f"<td>{fmt_pct(value)}</td>"

    ratio_rows = "".join(
        f'<tr{" class=t" if ticker == target else ""}><th scope="row"><a href="'
        f'{esc(period["sources"]["revenue"]["url"])}">{esc(ticker)}</a></th>'
        f"<td>{esc(period['end'])}</td><td>{fmt_usd(period['values']['revenue'])}</td>"
        + "".join(cell(ticker, period, m) for m in metrics)
        + "</tr>"
        for ticker, period in rows
    )
    stat_rows = "".join(
        f"<tr><th scope='row'>Peer {label}</th><td></td><td></td>"
        + "".join(f"<td>{fmt_pct(p0[m][field])}</td>" for m in metrics)
        + "</tr>"
        for field, label in (
            ("median", "median"),
            ("p25", "25th percentile"),
            ("p75", "75th percentile"),
        )
    )
    sizing_rows = "".join(_sizing_row(line) for line in result["sizing"]["lines"].values())
    evidence_html = ""
    for ticker, ev in (evidence or {}).items():
        items = "".join(
            f"<li><span class=k>{esc(_label(line + '_pct'))}</span> “{esc(q['text'])}”</li>"
            for line, quotes in ev.get("quotes", {}).items()
            for q in quotes
        )
        if items:
            evidence_html += (
                f"<h3>{esc(ticker)} · <a href='{esc(ev['url'])}'>10-K filed "
                f"{esc(ev['filed'])}</a>, {esc(ev['section'])}</h3><ul>{items}</ul>"
            )
    flags = "".join(
        f"<li><b>{esc(f['ticker'])}</b>: {esc(f['detail'])}</li>" for f in result["flags"]
    )
    total_c = fmt_usd(result["sizing"]["total_conservative_usd"])
    total_s = fmt_usd(result["sizing"]["total_stretch_usd"])
    total_line = (
        f"Total: {total_c} to {total_s} a year."
        if result["sizing"]["total_stretch_usd"] > 0
        else "No sized cost line is above the peer median, so there is no first-cut gap to size."
    )
    peers = ", ".join(result["peers"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Day-One: {esc(target)} cost benchmark</title>
<style>
body{{font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;color:#1f2328;max-width:1000px;
margin:24px auto;padding:0 16px}}
.draft{{background:#fff8c5;border:1px solid #d4a72c;padding:8px 12px;border-radius:6px}}
h1{{font-size:26px;margin:16px 0 4px}} h2{{font-size:19px;margin-top:32px}}
table{{border-collapse:collapse;width:100%;font-size:14px}} th,td{{padding:6px 8px;
border-bottom:1px solid #d0d7de;text-align:right}} th:first-child{{text-align:left}}
thead th{{background:#f6f8fa}} td{{white-space:nowrap}} tr.t{{background:#ddf4ff;font-weight:600}}
.bars text.m{{font-weight:600;font-size:13px}} .bars text.s{{font-size:12px}}
.meta{{color:#59636e}} .k{{font-weight:600;margin-right:6px}} li{{margin:6px 0}}
</style></head><body>
<p class="draft">{DRAFT}</p>
<h1>{esc(company["name"])} ({esc(target)}): day-one cost benchmark</h1>
<p class="meta">Peers: {esc(peers)} · Latest fiscal year ending {esc(rows[0][1]["end"])}
· Comparison on {
        "separate sales and marketing and G&amp;A"
        if result["mode"] == "split"
        else "combined SG&amp;A"
    } · Run {esc(meta["run_id"])} · Method {esc(meta["method_version"])}
· Engine {esc(meta["engine_version"])}</p>
<h2>Where costs look high</h2>{_bars(result)}
<h2>Cost lines as a share of revenue</h2>
<table><thead><tr><th>Company</th><th>Year ending</th><th>Revenue</th>
{"".join(f"<th>{esc(_label(m))}</th>" for m in metrics)}</tr></thead>
<tbody>{ratio_rows}{stat_rows}</tbody></table>
<h2>Savings range (first cut)</h2>
<p>Conservative closes the gap to the peer median; stretch closes it to the best quartile.
Saving = gap × revenue × addressable share. {total_line}</p>
<table><thead><tr><th>Line</th><th>Target</th><th>Median</th><th>Best quartile</th>
<th>Share</th><th>Conservative</th><th>Stretch</th><th>Note</th></tr></thead>
<tbody>{sizing_rows}</tbody></table>
<h2>Evidence from the filings</h2>{evidence_html or "<p>No evidence fetched yet.</p>"}
<h2>Automatic checks and searches</h2>{
        _checks(extras or {})
        or "<p>Not run yet: crosscheck, robustness and radar add their results here.</p>"
    }
<h2>Flags for the case team</h2><ul>{flags}</ul>
<p class="meta">Generated {esc(meta["generated_at"])} by Day-One. Company names link to the
filing each number came from. Workbook with live formulas: benchmark.xlsx.</p>
</body></html>"""


def write_reports(
    result: dict[str, Any],
    folder: Path,
    evidence: dict[str, dict[str, Any]] | None = None,
    extras: dict[str, Any] | None = None,
) -> dict[str, str]:
    folder.mkdir(parents=True, exist_ok=True)
    xlsx = build_workbook(result, folder / "benchmark.xlsx")
    page = folder / "report.html"
    page.write_text(render_html(result, evidence, extras), encoding="utf-8")
    return {"html": str(page), "xlsx": str(xlsx)}


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
