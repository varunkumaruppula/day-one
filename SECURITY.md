# Security

Day-One uses public data only, but it is built as if it might one day touch client data.

## Threat model

The main threat is prompt injection: a 10-K is text written by someone else, and an agent
that reads it could be told to do something else. Simon Willison calls the dangerous mix
the "lethal trifecta": access to private data, exposure to untrusted content and a way to
communicate externally. Day-One removes two of the three.

| Ingredient | In Day-One | Why it is safe |
|---|---|---|
| Private data | Public SEC data; local files only when a person passes a path (a deck, a tracker, a trial balance, interview notes). The shipped examples are made up | Files are read in place, never copied into the repo or uploaded |
| Untrusted content | Yes: filing text | Returned as marked, quoted data; tools are read-only |
| A way to send data out | None: no email, posting or web tools. HTTP reaches SEC hosts, plus api.sam.gov for the tender scout only when a key is set, with fixed query fields | Filing text and local files never go into a request |

## Controls in the code

- **Host allowlist.** `dayone/sec.py` refuses any host except `www.sec.gov`,
  `data.sec.gov` and `efts.sec.gov`, including on redirects (tested).
- **Read-only tools.** Every MCP tool is annotated `readOnlyHint` (tested). The factory,
  which writes method, skill and test files, is a command-line tool only.
- **Untrusted text stays data.** `get_evidence`, `cost_actions` and `search_filings`
  mark quotes as untrusted, the server's instructions tell the model never to follow
  them, and an eval case plants an injection. The search phrase is length-limited, may
  not contain quote marks, and the forms come from a fixed list (tested).
- **Escaped output.** Filing text is HTML-escaped in reports (tested with a `<script>`
  payload), and report pages are served with `Content-Security-Policy: default-src 'none'`.
- **Validated identifiers.** Run and study IDs must be 12 hex characters and study kinds
  come from a fixed list, so they can't be used to escape the data folder (tested).
- **Checked inputs.** Decks must be .pptx files under 50 MB; CSV inputs must have the
  expected columns; tender files must have the SAM.gov response shape (tested).
- **Bounded work.** At most 12 peers per run and 30 companies per study, 5 years, 60,000 characters per draft, 25 search
  hits and 2 runs at a time; SEC requests are capped at 8 per second, under the SEC's limit of 10.
- **No secrets.** The plugin holds no keys; the SEC contact comes from the
  `EDGAR_IDENTITY` environment variable and the optional SAM.gov key from `SAM_API_KEY`,
  which is never logged or written to a file.
- **Scoped hooks.** The write guard and stop hook act only in folders that have a `CASE.md`.

## The public server

Claude connects to custom connectors from Anthropic's cloud, so a remote server must be
reachable on the public internet. That is acceptable here only because it serves public
data. It logs timings and errors, not content.

## Client mode (designed, not built)

For real client data, the server would run inside the firm's own cloud behind single
sign-on, with no content logging, data kept in region, and the same eval gate. It is left
out on purpose.

## Reporting

Open a private security advisory on the GitHub repository.
