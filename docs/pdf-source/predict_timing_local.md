Measured 2026-12-21 01:32 UTC against http://127.0.0.1:7877 (local), through the Gradio API as a visitor's browser calls it.

| Call | Requests | First | p50 | p95 | Max |
|---|---|---|---|---|---|
| Predict, pasted judgment (LLM explanation) | 3 | 5,900 ms | 5,499 ms | 5,900 ms | 5,900 ms |
| Predict, description (LLM rewrite + explanation) | 2 | 2,394 ms | 2,454 ms | 2,515 ms | 2,515 ms |
| Case lookup search | 20 | 929 ms | 691 ms | 835 ms | 929 ms |
| Dashboard, laws page | 5 | 2,614 ms | 2,353 ms | 2,614 ms | 2,614 ms |
