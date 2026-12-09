# Client data intake

Owned by the case teams' data leads. Rules for checking a client's data extract before
any analysis: map every account to the cost taxonomy, check the mapped totals tie to the
reported P&L, and list what doesn't fit. The example in `examples/intake` is made-up data
for a fictional company.

Accounts are matched to the first key whose words appear in the account name (most
specific keys first). Words work like the filing scanners: a short all-capitals word
(COGS) matches only in capitals; other words match at the start of a word, in any case.

| Key | Account name words | Note |
|---|---|---|
| non_operating | interest, income tax, foreign exchange, FX, dividend, gain on sale, loss on sale | Below operating income: excluded |
| other_opex | amortization of acquired, restructuring, impairment | Lines outside the taxonomy |
| sm | marketing, advertising, sales commission, sales salaries, trade show, lead generation, sponsorship | Before revenue, so "sales salaries" is a cost |
| rd | research, development, engineering, prototype, product design | |
| cost_of_revenue | cost of goods, cost of sales, COGS, hosting, freight in, customer support, cloud infrastructure, materials | |
| ga | rent, legal, audit, accounting, insurance, office, human resources, HR, finance salaries, executive, general and administrative, depreciation, utilities, travel | |
| revenue | revenue, net sales, product sales, subscription, license fee, services income | Last, so cost accounts that mention sales are matched first |

| Parameter | Value | Note |
|---|---|---|
| tie_tolerance | 0.5% | A line ties if the mapped total is within this share of the reported number |
| unmapped_limit | 1% | Unmapped accounts above this share of total cost are a blocker |
