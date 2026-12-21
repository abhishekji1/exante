Measured 2026-12-21 01:35 UTC against the **live** app at `https://abhishek-1-gglacc-exante.hf.space`, from Windows 11 (8 CPUs, Python 3.14.5). Live figures include the internet round trip from this machine to the host.

### Response times (pings)

| Endpoint | Requests | OK | First | p50 | p95 | p99 | Max |
|---|---|---|---|---|---|---|---|
| Home page `GET /` | 20 | 20 | 1,240 ms | 333 ms | 390 ms | 1,070 ms | 1,240 ms |
| App config (Gradio) `GET /config` | 20 | 20 | 1,461 ms | 295 ms | 529 ms | 1,274 ms | 1,461 ms |
| API info (Gradio) `GET /gradio_api/info` | 20 | 20 | 1,280 ms | 275 ms | 544 ms | 1,133 ms | 1,280 ms |

### Sleep and cold start

| Item | Value |
|---|---|
| Hugging Face Space | `abhishek-1-gglacc/exante` |
| Stage when checked | RUNNING |
| Hardware | zero-a10g |
| Sleeps after | 48 h without visitors (172,800 s) |
| Checked | 2026-12-21 01:35 UTC (Hugging Face runtime API) |
| Wake-up time | not measured: the Space was awake (it is timed only when found asleep) |

### LLM providers

Each provider in the priority list was called directly (no fallback) with the same prompt, max 64 output tokens.

| Priority | Provider | Model | Calls OK | p50 latency | Slowest | Output tokens/s | Errors |
|---|---|---|---|---|---|---|---|
| 1 | GROQ | `openai/gpt-oss-120b` | 3 of 3 | 0.47 s | 0.57 s | 179 | - |
| 2 | OPENAI | `gpt-4.1-mini` | 0 of 3 | - | - | - | HTTP 429 |
