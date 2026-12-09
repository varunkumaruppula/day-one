# AI savings map

Owned by the AI and operations experts. Where AI agents could lower a company's costs, by
function. The tool multiplies three things: the cost pool (from the company's own filing),
the share of that pool a function's work makes up, and the share of that work AI could
take on. The second and third numbers are expert judgments, so they live here and nowhere
else, with their source.

**This table ships empty on purpose.** The tool computes nothing for a row until an expert
fills in both ranges and the source. Never fill it with guesses to make a demo work; for
a demo, use a separate file whose first line says it is made up (see
`examples/levers/assumptions_made_up.md`).

| Function | Cost line | Addressable share | AI impact | Source |
|---|---|---|---|---|
| Customer support | cost_of_revenue | | | |
| Service delivery operations | cost_of_revenue | | | |
| Sales operations and admin | sm | | | |
| Marketing content and campaigns | sm | | | |
| Software engineering | rd | | | |
| Testing and quality | rd | | | |
| Finance and accounting | ga | | | |
| HR and recruiting | ga | | | |
| Legal and compliance | ga | | | |
| Procurement | ga | | | |

Ranges are written like "10-20%". Cost lines are taxonomy keys; for a company that
reports only SG&A, rows on sm and ga use the SG&A pool and say so.
