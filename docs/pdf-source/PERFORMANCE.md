---
doc: Performance Metrics
order: 4
title: ExAnte
subtitle: How fast it answers, how much load it takes, when it sleeps, and how well its models score
version: 2.0.0
date: 2026-12-21
author: K Abhishek
status: partial
---

# 1. Headline numbers
| Measure | Local | Live | Target |
|---|---|---|---|
| Typical response time (p50, home page) | 21 ms | 333 ms | under 1,000 ms |
| Slow response time (p95, home page) | 26 ms | 390 ms | under 1,000 ms |
| Prediction from a judgment, with the AI explanation (p50) | 5.5 s | **3.1 s** | under 5 s (A4) |
| Prediction from a description, with rewrite and explanation (p50) | 2.5 s | 2.5 s | under 5 s |
| Concurrent users sustained | 50 users at 78.7 req/s (p95 902 ms) | not tested (live load test not approved) | |
| First failing load step | none up to 50 users | not tested | |
| Sleeps after | n/a | 48 h without visitors | |
| Wake-up (cold start) time | n/a | not measured (the Space was awake) | |
| Main model score | full-judgment model: macro F1 0.783 on PredEx test (2,795 cases) | same files | at least v1's 0.762 (A1) |

> [!LAYMAN]
> On a normal visit the page answers in about a third of a second. A prediction from a whole judgment, including the AI's written note, takes about three seconds on the live site. On this PC the site served 50 people clicking at the same time without errors. If nobody visits for two days the site goes to sleep and the next visitor waits while it wakes. Out of 100 Supreme Court appeals it had never seen, the full-judgment model called the outcome right about 78 times; from facts alone, the honest forecast, about 60 to 79 times depending on the test set.

# 2. How it was measured
| Item | Value |
|---|---|
| Tools | `scripts/measure_performance.py` (pings, load, sleep, LLM providers) with `docs/pdf-source/performance.json`; `scripts/measure_predict.py` (predictions, search and dashboard through the Gradio API) |
| When | 2026-12-21, 01:32 to 01:36 UTC |
| From | the owner's Windows 11 PC (8 CPUs); live figures include its internet round trip |
| Server | local: the same PC, 4 torch threads; live: Hugging Face Space, ZeroGPU hardware (models run on its CPU) |
| Load test | local only, `GET /config`, 1, 5, 10, 25 and 50 concurrent users, 15 s each; pass rule p95 under 1,000 ms and at most 1% errors |
| Not tested | load on prediction endpoints (each one spends LLM quota); live load test (not approved); Space wake-up time |

> [!LAYMAN]
> p50 is the typical wait: half of the requests were faster. p95 is the slow end: 95 out of 100 requests were faster than this, so 1 in 20 users waited longer.

# 3. Response times
## 3.1 Local
<!-- include: performance_local.md -->

### Predictions, search and dashboard (local)
<!-- include: predict_timing_local.md -->

## 3.2 Live deployment
<!-- include: performance_live.md -->

### Predictions, search and dashboard (live)
<!-- include: predict_timing_live.md -->

The first live prediction (8.2 s) includes the Space warming up its queue after a quiet spell; later ones took 3.0 to 3.1 s. Search takes about 2 s live although the search itself takes 0.4 s: the rest is the Gradio queue round trip from this PC, the same overhead the status call shows (1.4 s).

# 4. Load handling capacity
Locally the app served 50 concurrent users at 79 requests per second on the page-configuration route with no errors; throughput stayed flat at about 80 requests per second from 5 users up, and the p95 grew with the queue (902 ms at 50 users). Predictions are a different matter: the app runs two predictions at a time (Gradio concurrency limit 2), each taking about 3 s on the Space, so about 40 predictions a minute is the ceiling before visitors queue. The app's own limit of 30 a minute for all visitors stops it before that.

| Bottleneck | Seen at | Evidence | Fix if more capacity is needed |
|---|---|---|---|
| Daily AI quota | about 100 predictions a day | Groq free tier: 100 requests a day per model (live headers) | add OpenAI credit or another provider to the list |
| Prediction concurrency | 2 at a time, about 3 s each | `default_concurrency_limit=2`, live timing | raise the limit on bigger hardware |
| Global rate limit | 30 predictions a minute | `PREDICT_PER_MINUTE_ALL` | raise the variable |

# 5. Sleep, cold start and availability
| Environment | Sleeps | After | Wake-up time | What a visitor sees | Keep awake option and cost |
|---|---|---|---|---|---|
| HF Space, ZeroGPU | yes | 48 h without visitors (runtime API) | not measured; its parts: 742 MB download at 206 MB/s (about 4 s) and model load 14.9 s, plus container start | "Space is starting" | paid CPU hardware (none used) |
| ZeroGPU GPU | not used for predictions | - | - | - | the models run on the Space CPU |
| Local PC | no | - | loads in 28.7 to 43 s | - | - |

# 6. Models
## 6.1 LLM providers
| Priority | Provider and model | Calls OK | p50 | Speed | Note |
|---|---|---|---|---|---|
| 1 | Groq openai/gpt-oss-120b | 3 of 3 | 0.47 s | 179 tokens/s | free tier, 100 requests a day |
| 2 | OpenAI gpt-4.1-mini | 0 of 3 | - | - | HTTP 429: no credit left on the account |

When gpt-oss-120b reaches its limit the router moves to gpt-oss-20b (seen answering in the live samples), then to OpenAI.

## 6.2 Model quality
Macro F1 on test cases never used in training; dataset kabhishekk1/exante-v2-prepared version 2; Kaggle notebook version 2.

| Model | Task | Split and size | Macro F1 (95% CI) | Accuracy | Baseline or target |
|---|---|---|---|---|---|
| v2 full-judgment model | judgment to outcome | PredEx test, 2,795 | 0.783 (0.766 to 0.799) | 0.783 | v1 0.762; McNemar p = 0.005 |
| v2 full-judgment model | judgment to outcome | PredEx test, clean, 2,670 | 0.782 (0.766 to 0.798) | 0.782 | v1 0.760; p = 0.003 |
| v2 facts model | facts to outcome | FIRAC 2024-26 (temporal), 1,356 | 0.717 (0.689 to 0.744) | 0.793 | TF-IDF 0.615; majority 0.428 |
| v2 facts model | facts to outcome | NyayaFacts expert facts, 2,288 | 0.595 (0.576 to 0.614) | 0.597 | TF-IDF 0.612; majority 0.328 |
| v1 InLegalBERT last-512 | judgment to outcome | PredEx test, 2,795 | 0.762 (0.746 to 0.778) | 0.762 | |
| TF-IDF + logistic regression | judgment to outcome | PredEx test, 2,795 | 0.649 | 0.649 | |

**Leakage gap.** On the same 2,288 cases, the full judgment gives 0.794 macro F1 and the expert facts alone give 0.595: about 0.2 of the full-text score comes from text written after the hearing.

> [!LAYMAN]
> Read 0.78 as "right about 78 times in 100, balanced across wins and losses". From facts alone, the kind of forecast a lawyer makes before the hearing, it is right about 60 to 79 times in 100 depending on the test set, and on the expert-written facts a simple word-counting model does about as well.

The model evaluation table produced by `measure_performance.py` is in section 3.1.

## 6.3 Inference speed and size
| Model | Hardware | Load time | Time per request (p50) | Memory | File size |
|---|---|---|---|---|---|
| Full-judgment model (4 chunks) | local CPU, 4 threads | whole app 43 s (local), 14.9 s (Space) | 3.0 s | app in all: 1,218 MB RSS after loading (2,158 MB peak under load) | 209 MB (fp16) |
| Facts model (1 to 2 chunks) | local CPU, 4 threads | (same) | 0.72 s | (same) | 209 MB (fp16) |
| Similar-case search (BGE-small + BM25 + fingerprints) | local CPU | (same) | 0.40 s | (same) | 129 MB model, 94 MB index |

# 7. Server resources
| Measure | Value | How measured |
|---|---|---|
| Peak memory under load | 2,158 MB | psutil during the local load test |
| Average CPU under load | 101% of one core | psutil during the local load test |
| Start-up time | 28.7 s (local app), 14.9 s (Space model load) | the app's own load timer, shown on the status card |

# 8. Findings and recommendations
| Finding | Effect | Recommendation | Cost |
|---|---|---|---|
| OpenAI fallback has no credit | after Groq's 200 daily calls, no explanations | add credit, or add a free provider (for example Cloudflare Workers AI) as LLM_3 | small, or free |
| Groq free tier 100 requests a day per model | about 100 explained predictions a day | lower LLM_CALLS_PER_DAY to 200 so the status card matches the real ceiling | free |
| Full model dev score still rising at epoch 3 (0.746, 0.776, 0.800) | some accuracy left on the table | train 1 to 2 more epochs on Kaggle | free GPU time |
| Facts model below TF-IDF on expert facts | expert facts differ in style from FIRAC's machine facts | weight NyayaFacts rows more in training | free GPU time |

# 9. Re-running the measurements
```
python scripts/measure_performance.py --base-url http://127.0.0.1:7860 --environment local --pid <app pid>
python scripts/measure_performance.py --base-url https://abhishek-1-gglacc-exante.hf.space --environment live --only ping sleep llm
python scripts/measure_predict.py --base-url abhishek-1-gglacc/exante --environment live
python scripts/build_pdf.py --only PERFORMANCE.md
```
