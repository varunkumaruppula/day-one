# Cost taxonomy

Owned by the cost practice. Edit the table; the engine applies it exactly. No Python needed.

Rules:

- Tags are tried in order, period by period. The first tag with a value wins.
- `revenue` is the denominator. `cost` lines are benchmarked as a share of revenue. `subtotal` is used to reconcile. `memo` lines are shown but never summed.
- Never put one tag in two buckets: that double counts, and the reconciliation check will flag it.

| Key | Bucket | XBRL tags, in order of preference | Role | Note |
|---|---|---|---|---|
| revenue | Revenue | Revenues, RevenueFromContractWithCustomerExcludingAssessedTax, SalesRevenueNet, RevenueFromContractWithCustomerIncludingAssessedTax | revenue | The denominator for every ratio |
| cost_of_revenue | Cost of revenue | CostOfRevenue, CostOfGoodsAndServicesSold, CostOfGoodsSold, CostOfServices, CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization | cost | The last tag excludes depreciation (Kroger uses it), so that gross margin is not strictly like-for-like |
| sm | Sales and marketing | SellingAndMarketingExpense | cost | Software companies usually report it |
| rd | Research and development | ResearchAndDevelopmentExpense, ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost, ResearchAndDevelopmentExpenseSoftwareExcludingAcquiredInProcessCost | cost | An investment line: hypotheses only on day one. Adobe uses the software-specific tag |
| ga | General and administrative | GeneralAndAdministrativeExpense | cost | |
| sga | SG&A, combined | SellingGeneralAndAdministrativeExpense | cost | Retailers often report only this |
| operating_income | Operating income | OperatingIncomeLoss | subtotal | Used to reconcile the lines |
| sbc | Stock-based compensation | ShareBasedCompensation, AllocatedShareBasedCompensationExpense | memo | From the cash flow statement |
| restructuring | Restructuring | RestructuringCharges | memo | Often already inside other lines, so never summed |
