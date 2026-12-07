# Deploy the server to Cloud Run

Chat in the Claude app needs a remote MCP server, because it ignores local ones. Claude
connects from Anthropic's cloud, so the server must be public and on HTTPS's default port.

1. Create a Google Cloud project with billing on, and enable the Artifact Registry,
   Cloud Run Admin and Cloud Build APIs. Set a budget alert.
2. `gcloud auth login` and `gcloud config set project YOUR_PROJECT_ID`.
3. From the repo root:

```bash
gcloud run deploy dayone --source . --region us-central1 \
  --allow-unauthenticated --max-instances 1 --memory 1Gi \
  --set-env-vars "TRANSPORT=http,EDGAR_IDENTITY=Your Name you@example.com"
```

4. Set `PUBLIC_BASE_URL` to the service URL (so report links work), with
   `gcloud run services update dayone --region us-central1 --update-env-vars PUBLIC_BASE_URL=https://...`.
5. Check `https://YOUR-SERVICE-URL/healthz`, then replace the `mcpServers` entry in
   `.claude-plugin/plugin.json` with the one in `deploy/mcp.remote.json` (your URL, ending in `/mcp`), zip the plugin and upload it.

Google's own tutorial deploys with `--no-allow-unauthenticated` and IAM sign-in. This server
allows unauthenticated calls only because it serves public data; keep `--max-instances` low.
The container's disk is in memory, so the cache resets when the service scales to zero.
