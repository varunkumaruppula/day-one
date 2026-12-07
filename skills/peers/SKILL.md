---
name: peers
description: Propose, explain and confirm a peer set for a Day-One cost benchmark. Use when someone asks who a company's peers are, or wants to change the peers in a benchmark.
argument-hint: <ticker>
---

# Peer set for $ARGUMENTS

1. Call `propose_peers` with the ticker.
2. Show the peers in a short list with the reason they were suggested.
3. Point out anything that would make a comparison weak: very different size, a
   different business model, a fiscal year that ends months apart, or a peer that
   reports SG&A as one line.
4. Ask the user to confirm, add or remove peers. Suggest 5 to 10 peers in total.
5. When they confirm, record the list in `CASE.md` if you can write files, and offer to
   run the benchmark.
