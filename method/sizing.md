# Sizing rules

Owned by the cost practice. Change a share here and every new run uses it. The share is printed on every output.

How sizing works:

- Only cost lines above the peer median get a range.
- Conservative case: close the gap to the peer median. Stretch case: close the gap to the best quartile, which for costs is the 25th percentile, because lower is better.
- Saving = gap (as a share of revenue) x revenue x addressable share.

| Key | Bucket | Sized on day one? | Addressable share | Note |
|---|---|---|---|---|
| cost_of_revenue | Cost of revenue | yes | 30% | Much of it moves with volume; only part is addressable |
| sm | Sales and marketing | yes | 50% | |
| ga | General and administrative | yes | 50% | |
| sga | SG&A, combined | yes | 50% | Used when peers don't split sales and marketing from G&A |
| rd | Research and development | no | - | An investment line: raise hypotheses, don't size on day one |
| other_opex | Other operating items | no | - | Lines outside the taxonomy: review before sizing |

| Parameter | Value | Note |
|---|---|---|
| sense_check_max_share | 33% | If a stretch saving is more than this share of its line, the memo asks for a reason. BCG's 2015 nonpersonnel-cost article put savings at up to 20-35% for marketing. |
| min_peers | 5 | Fewer peers than this triggers a warning |
| recon_tolerance | 1% | Lines must reconcile to operating income within this share of revenue |
| stale_period_days | 200 | A peer whose latest year ends this many days before the target's is left out |
