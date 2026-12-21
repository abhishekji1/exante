Measured 2026-12-21 01:34 UTC against abhishek-1-gglacc/exante (live), through the Gradio API as a visitor's browser calls it.

| Call | Requests | First | p50 | p95 | Max |
|---|---|---|---|---|---|
| Predict, pasted judgment (LLM explanation) | 3 | 8,195 ms | 3,070 ms | 8,195 ms | 8,195 ms |
| Predict, description (LLM rewrite + explanation) | 2 | 2,560 ms | 2,511 ms | 2,560 ms | 2,560 ms |
| Case lookup search | 20 | 2,008 ms | 2,038 ms | 2,140 ms | 2,145 ms |
| Dashboard, laws page | 5 | 2,439 ms | 2,269 ms | 2,439 ms | 2,439 ms |
