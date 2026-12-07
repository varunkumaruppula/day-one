# Salesforce (CRM): day-one cost diagnostic

> Draft for consultant review. Not investment advice. Public SEC data only.
> Run 962b6476e7e3 · method 1.0.0 · engine 0.1.0 · latest fiscal year ending 2026-01-31 · peers: ADBE, NOW, WDAY, INTU, ADSK, HUBS, DDOG

## Salesforce spends 6.6 points [r:stats.p0.sm_pct.gap_pts] more of its revenue on sales and marketing than the peer median; with cost of revenue, a first cut sizes the gap at $2.14B [r:sizing.total_conservative_usd] to $2.94B [r:sizing.total_stretch_usd] a year

- **Sales and marketing is the main gap.** It is 34.5% [r:stats.p0.sm_pct.target] of revenue, against a peer median of 27.9% [r:stats.p0.sm_pct.median] and a best quartile of 27.3% [r:stats.p0.sm_pct.best_quartile]. Salesforce has the second-highest sales and marketing ratio of the 8 companies; only HubSpot is higher.
- **Cost of revenue is the second gap, but it needs normalizing first.** It is 22.3% [r:stats.p0.cost_of_revenue_pct.target] of revenue against a median of 16.2% [r:stats.p0.cost_of_revenue_pct.median] (5 peers report it in standard tags; Workday and Intuit don't). Salesforce's cost of revenue includes amortization of purchased intangibles from its acquisitions, which is non-cash, so part of this gap is accounting, not operations.
- **G&A and R&D are not day-one targets.** G&A is 7.2% [r:stats.p0.ga_pct.target], below the median of 8.5% [r:stats.p0.ga_pct.median]. R&D is 14.4% [r:stats.p0.rd_pct.target] against 22.8% [r:stats.p0.rd_pct.median]: already lean, and an investment line.
- **Margins are already above the median.** Operating margin is 20.1% [r:stats.p0.operating_margin_pct.target] against 13.7% [r:stats.p0.operating_margin_pct.median], so the case is about the mix of spend, not a broken P&L.

## How the range is sized

Revenue was $41.5B [r:companies.CRM.periods.0.values.revenue]. Saving = gap x revenue x addressable share (shares from method/sizing.md, editable in the workbook).

| Line | Addressable share | Conservative (to median) | Stretch (to best quartile) |
|---|---|---|---|
| Sales and marketing | 50% [r:sizing.lines.sm.share] | $1.38B [r:sizing.lines.sm.conservative_usd] | $1.50B [r:sizing.lines.sm.stretch_usd] |
| Cost of revenue | 30% [r:sizing.lines.cost_of_revenue.share] | $758M [r:sizing.lines.cost_of_revenue.conservative_usd] | $1.44B [r:sizing.lines.cost_of_revenue.stretch_usd] |

Both lines pass the sense check: no stretch saving exceeds a third of its line.

## What the company itself says (10-K for fiscal 2026, Item 7)

- "Sales and marketing expenses make up the majority of our operating expenses and consist primarily of employee-related costs and commissions for our sales and marketing staff, as well as payments to partners, marketing programs and allocated overhead."
- "We expect that sales and marketing expenses may decrease as a percentage of revenues over time as we continue to focus on leveraging our self-serve and partner-led channels and increasing our sales productivity, which includes the use of AI and agents."
- "For fiscal 2026, the increase in cost of revenues in absolute dollars was primarily due to an increase in employee-related costs, including stock-based compensation expense, and an increase to service delivery expenses partially offset by a decrease in amortization of purchased intangibles."

## Hypotheses to test in week one

1. **Coverage model.** Field sales still covers accounts that self-serve, inside sales or partners could serve more cheaply. Test: cost to serve and win rates by segment and channel.
2. **Sales productivity.** Bookings per quota-carrying rep trail peers, and the AI and agent tools the company mentions have not yet changed capacity plans. Test: bookings per rep and quota attainment, before and after the tools rolled out.
3. **Commissions and partner payments.** Commission rates and partner fees are above market. Test: compensation plans and partner fee schedules against benchmarks.
4. **Service delivery cost.** Service delivery and hosting costs grow faster than the revenue they support. Test: delivery cost per customer and data center footprint.
5. **Accounting, not operations.** Strip non-cash amortization of purchased intangibles out of cost of revenue before sizing that gap.

## Ask the client for

- Sales headcount and cost by role, segment and region, for 3 years
- Bookings, quota and attainment by rep; pipeline and win rates by channel
- Commission plans and partner fee schedules
- Cost of revenue broken out into hosting, service delivery, support and amortization
- The restructuring plan and its savings tracking to date

## Expert interview questions

- How do the best software companies split coverage between field, inside sales, self-serve and partners, by deal size?
- Where have AI and agent tools actually changed sales capacity plans, and where are they still pilots?
- What commission and partner fee levels are typical for enterprise SaaS today?

## Three-slide outline

1. **Situation:** margins are above peers; the spend mix is not.
2. **Where the gap is:** sales and marketing first, cost of revenue second (after normalizing amortization).
3. **What we test first:** coverage model and sales productivity, with the data request above.

## Caveats for the case team

- Workday and Intuit don't tag cost of revenue in standard XBRL, so that comparison uses 5 peers.
- 1.4% [r:companies.CRM.periods.0.ratios.other_opex_pct] of Salesforce's revenue sits in operating lines outside the taxonomy (for example amortization or restructuring).
- Peers' fiscal years end in different months; each is matched to the year closest to Salesforce's.
