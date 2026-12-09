# Filing scanners

Owned by the research team and the experts for each topic. Each scanner reads companies'
annual reports (and, for tariffs, the latest quarterly report too), counts the topic's
words, and quotes the sentences that match. A count shows how much a company talks about
a topic; it is not a measure of how well it does it.

How words work: a comma-separated list. A short all-capitals word (AI) matches only in
capitals as a whole word. Other words match at the start of a word, in any case, so
"efficien" matches "efficiency" and "efficiencies". "Also needs" means the same sentence
must contain one of those words too; with groups separated by a semicolon, one word from
each group. "Section" limits the search to one 10-K item (1, 1A
or 7); blank means the whole report.

| Scanner | Topic | Words | Also needs | Section | Number needed | Weight |
|---|---|---|---|---|---|---|
| ai_index | talk | artificial intelligence, AI, generative, machine learning, large language model | | | no | 1 |
| ai_index | agents | AI agent, agentic, autonomous agent, digital agent | | | no | 1 |
| ai_index | invest | | | | no | 1 |
| ai_index | cost | | | | no | 1 |
| ai_governance | risk_factor | artificial intelligence, AI, generative, machine learning | | 1A | no | 1 |
| ai_governance | regulation | AI Act, AI regulation, regulation of artificial intelligence, laws governing artificial intelligence, AI laws | | | no | 1 |
| ai_governance | board_oversight | board of directors, our board, the board, committee | artificial intelligence, AI; oversee, oversees, oversight, responsible for, review, monitor | | no | 1 |
| ai_governance | responsible_ai | responsible AI, AI principles, AI governance, ethical AI, trustworthy AI, AI policy, responsible use of AI | | | no | 1 |
| ai_governance | intellectual_property | intellectual property, copyright | artificial intelligence, AI, generative | | no | 1 |
| ai_governance | privacy | privacy, personal data, personal information | artificial intelligence, AI | | no | 1 |
| ai_governance | security | cybersecurity, security threats, cyberattack | artificial intelligence, AI | | no | 1 |
| tariffs | talk | tariff, trade war, import duties, customs duties | | | no | 1 |
| tariffs | quantified | tariff | | | yes | 2 |
| tariffs | sourcing | China, Mexico, Vietnam, India, Canada, Taiwan, Indonesia, Bangladesh, Cambodia, Thailand | tariff, sourc, import, supplier, manufactur | | no | 1 |
| ai_promise | statement | artificial intelligence, AI, generative, machine learning, automation | efficien, productiv, cost savings, cost reduction, reduce costs, reduce our costs, lower costs, lower our costs, streamlin | | no | 1 |
| synergy | promise | synerg | | | yes | 1 |
| climate | emissions_targets | net zero, net-zero, emissions reduction target, science-based | | | no | 1 |
| climate | scope3 | Scope 3, value chain emissions | | | no | 1 |
| climate | climate_risk | climate change, extreme weather, physical risk | | | no | 1 |

Notes:

- **AI value index:** talk = AI words per 10,000 words of the latest 10-K; agents = mentions
  of AI agents; invest = the change in R&D as a share of revenue over two years; cost = the
  change in core cost against the others in the set (lower ranks better). Each is ranked
  within the set from 0 to 1, and the index is the weighted average of the ranks, times 100.
- **AI governance benchmark:** a topic counts as covered when the latest 10-K has at least
  one matching sentence. Proxy statements also describe board oversight; this scan reads
  the 10-K only.
- **Tariff exposure:** the score adds the ranks of talk (per 10,000 words, in the 10-K and
  the latest 10-Q), quantified sentences (with a dollar amount or a percentage) and the
  number of sourcing countries named, each times its weight.
- **AI promise vs. proof:** a promise is the first annual report in which a company ties
  AI or automation to efficiency, productivity or cost. Its core cost is then measured
  against the others in the set, the same way as Promise vs. Proof.
- **Deal synergy check:** a completed deal is an 8-K Item 2.01. A promise is a sentence
  about synergies with a dollar amount in that 8-K or the company's next annual report.

| Parameter | Value | Note |
|---|---|---|
| deal_min_share | 5% | Cash paid for acquisitions in a fiscal year (PaymentsToAcquireBusinessesNetOfCashAcquired), as a share of revenue, that makes it a deal year. Most deals are too small for an 8-K Item 2.01, so this finds them in the cash flow statement. |
| overlap_days | 365 | A cost program this close to an AI statement or a deal is flagged, because it moves core cost too |
