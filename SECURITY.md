# Security

Day-One uses public data only, but it is built as if it might one day touch client data.

## Threat model

The main threat is prompt injection: a 10-K is text written by someone else, and an agent
that reads it could be told to do something else. Simon Willison calls the dangerous mix
the "lethal trifecta": access to private data, exposure to untrusted content and a way to
communicate externally. Day-One removes two of the three.

| Ingredient | In Day-One | Why it is safe |
|---|---|---|
| Private data | None: public SEC data only, no uploads | Nothing to steal |
| Untrusted content | Yes: filing text | Returned as marked, quoted data; tools are read-only |
| A way to send data out | None: no email, posting or web tools; the HTTP client reaches SEC hosts only | Nowhere to send it |

## Controls in the code

- **Host allowlist.** `dayone/sec.py` refuses any host except `www.sec.gov`,
  `data.sec.gov` and `efts.sec.gov`, including on redirects (tested).
- **Read-only tools.** Every MCP tool is annotated `readOnlyHint` (tested).
- **Untrusted text stays data.** `get_evidence` marks quotes as untrusted, the server's
  instructions tell the model never to follow them, and an eval case plants an injection.
- **Escaped output.** Filing text is HTML-escaped in reports (tested with a `<script>`
  payload), and report pages are served with `Content-Security-Policy: default-src 'none'`.
- **Validated identifiers.** Run IDs must be 12 hex characters, so they can't be used to
  escape the data folder (tested).
- **Bounded work.** At most 12 peers, 5 years, 60,000 characters per draft and 2 runs at a
  time; SEC requests are capped at 8 per second, under the SEC's limit of 10.
- **No secrets.** The plugin holds no keys; the SEC contact comes from the
  `EDGAR_IDENTITY` environment variable.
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
