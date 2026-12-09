#!/usr/bin/env bash
# Rerun every example on live SEC data and save the outputs under examples/.
# Needs EDGAR_IDENTITY="Your Name your.email@example.com". Uses the SEC cache, so a rerun
# on the same day sends few requests.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${EDGAR_IDENTITY:?set EDGAR_IDENTITY to your name and email}"
run() { uv run dayone "$@" 2> >(grep -v UV_NATIVE >&2); }

mkdir -p examples/software-radar examples/meeting examples/baseline examples/stake
(cd examples/software-radar && run proof --set software --years 4 --out proof.csv > proof.txt \
  && run watch --set software --out radar.json > radar.txt)
(cd examples/meeting && run meeting-brief HUBS --set software --out hubs_brief.md > /dev/null \
  && run meeting-brief ADBE --set software --out adbe_brief.md > /dev/null)
run baseline CRM --set software --base 2023-01-31 > examples/baseline/crm_2023_program.txt
run stake fcf4a9b42083 > examples/stake/tgt.txt
run stake 962b6476e7e3 > examples/stake/crm.txt
uv run python scripts/make_sample_decks.py
run deckproof examples/deckproof/sample_deck.pptx --sources examples/deckproof/sample_sources.csv \
  > examples/deckproof/sample_deck_check.txt || true
run deckproof examples/deckproof/crm_from_run.pptx --run 962b6476e7e3 \
  > examples/deckproof/crm_from_run_check.txt
run deckproof examples/deckproof/crm_one_planted_error.pptx --run 962b6476e7e3 \
  > examples/deckproof/crm_one_planted_error_check.txt || true
mkdir -p examples/scans examples/ask examples/atlas
(cd examples/scans \
  && run scan ai_index --set software --out ai_index_software.json > ai_index_software.txt \
  && run scan ai_governance --set software --out ai_governance_software.json > ai_governance_software.txt \
  && run scan tariffs --set retail --out tariffs_retail.json > tariffs_retail.txt \
  && run scan headcount --set software --out headcount_software.json > headcount_software.txt \
  && run scan headcount --set retail --out headcount_retail.json > headcount_retail.txt \
  && run proof --kind ai --set software --out ai_promises_software.csv > ai_promises_software.txt \
  && run proof --kind synergy --set software --out synergy_software.csv > synergy_software.txt)
(cd examples/ask \
  && run ask rd --year 2025 --set software --highlight CRM --chart software_rd_2025.svg > software_rd_2025.txt \
  && run ask sga --year 2025 --set retail --highlight TGT --chart retail_sga_2025.svg > retail_sga_2025.txt)
(cd examples/atlas && run atlas --years 6 --out atlas.json > atlas.txt)
mkdir -p examples/kickoff examples/factory examples/value examples/intake examples/levers \
  examples/case examples/plan examples/interviews examples/tenders examples/gate
(cd examples/kickoff \
  && run kickoff CRM --case cost --set software --out cost.md > /dev/null \
  && run kickoff CRM --case growth --set software --out growth.md > /dev/null \
  && run kickoff TGT --case pricing --set retail --out pricing.md > /dev/null \
  && run kickoff CRM --case mna --set software --out mna.md > /dev/null)
(cd examples/factory && run scan climate --set software --out climate_software.json > climate_software.txt)
# made-up data: the files say so, and so does every output
uv run python scripts/make_value_example.py > /dev/null
uv run python scripts/make_intake_example.py > /dev/null
(cd examples/value && run value initiatives.csv actuals.csv --company "Example Co." --made-up \
  --as-of 2026-12-07 --out weekly_update.md > /dev/null)
run intake examples/intake/trial_balance.csv examples/intake/reported_pl.csv --made-up \
  > examples/intake/check.txt || true
run levers 962b6476e7e3 --assumptions examples/levers/assumptions_made_up.md \
  > examples/levers/crm_made_up_assumptions.txt
run case new 962b6476e7e3 > examples/case/crm_case.txt
run issue-tree examples/plan/issue_tree.md > examples/plan/issue_tree_check.txt || true
run interview-guide examples/interviews/hypotheses.txt > examples/interviews/guide.md
run check-synthesis examples/interviews/synthesis.md examples/interviews/hypotheses.txt \
  examples/interviews/notes_*.md > examples/interviews/synthesis_check.json
run tenders --file examples/tenders/sample_opportunities.json --as-of 2026-12-08 \
  > examples/tenders/sample_scout.txt
run gate > examples/gate/gate.txt
uv run python scripts/make_showcase.py
echo "Examples refreshed."
