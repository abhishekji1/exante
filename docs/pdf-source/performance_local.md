Measured 2026-12-21 01:34 UTC against the **local** app at `http://127.0.0.1:7877`, from Windows 11 (8 CPUs, Python 3.14.5). Local figures exclude internet latency.

### Response times (pings)

| Endpoint | Requests | OK | First | p50 | p95 | p99 | Max |
|---|---|---|---|---|---|---|---|
| Home page `GET /` | 20 | 20 | 54.9 ms | 21.1 ms | 25.7 ms | 49.1 ms | 54.9 ms |
| App config (Gradio) `GET /config` | 20 | 20 | 43.3 ms | 12.7 ms | 16.2 ms | 37.8 ms | 43.3 ms |
| API info (Gradio) `GET /gradio_api/info` | 20 | 20 | 30.0 ms | 10.4 ms | 12.1 ms | 26.4 ms | 30.0 ms |

### Load capacity

Endpoint `/config` (App config (Gradio)), 15 s per step. A step passes when p95 is at most 1000 ms and at most 1% of requests fail.

| Concurrent users | Requests | Req/s | p50 | p95 | p99 | Errors | 429s | Result |
|---|---|---|---|---|---|---|---|---|
| 1 | 1,178 | 78.5 | 12.3 ms | 16.1 ms | 21.7 ms | 0.0% | 0 | Pass |
| 5 | 1,278 | 85.0 | 57.3 ms | 77.2 ms | 109 ms | 0.0% | 0 | Pass |
| 10 | 1,251 | 83.1 | 117 ms | 156 ms | 414 ms | 0.0% | 0 | Pass |
| 25 | 1,247 | 81.8 | 290 ms | 392 ms | 738 ms | 0.0% | 0 | Pass |
| 50 | 1,211 | 78.7 | 600 ms | 902 ms | 1,505 ms | 0.0% | 0 | Pass |

**Sustained:** 50 concurrent users at 78.7 requests per second, p95 902 ms. Every step passed; the limit is higher than the largest step.

### Server resources during the load test

| Measure | Value |
|---|---|
| Peak memory (RSS, app and children) | 2,158 MB |
| Average CPU | 101% of one core |
| Peak CPU | 124% of one core |

### Model evaluation metrics

**ExAnte v2 (all models, all test sets)**: `docs/pdf-source/eval_summary.json` (PredEx test 2,795 (and clean 2,670), FIRAC 2024-26 1,356, NyayaFacts gold 2,288; dataset kabhishekk1/exante-v2-prepared v2, file dated 2026-12-21)

| Test set | Model | n | Accuracy | Macro F1 | ROC AUC |
|---|---|---|---|---|---|
| FIRAC 2024-26 | Majority class | 1,356 | 0.7485 | 0.4281 | 0.5000 |
| FIRAC 2024-26 | TF-IDF + LogReg (facts) | 1,356 | 0.7279 | 0.6147 | 0.6990 |
| FIRAC 2024-26 | v1 InLegalBERT last-512 (deployed) | 1,356 | 0.7382 | 0.4827 | 0.5694 |
| FIRAC 2024-26 | v2 facts | 1,356 | 0.7928 | 0.7166 | 0.8073 |
| FIRAC 2024-26 | v2 full | 1,356 | 0.7168 | 0.5485 | 0.6144 |
| NyayaFacts gold | Majority class | 2,288 | 0.4869 | 0.3275 | 0.5000 |
| NyayaFacts gold | TF-IDF + LogReg (facts) | 2,288 | 0.6119 | 0.6118 | 0.6622 |
| NyayaFacts gold | v1 InLegalBERT last-512 (deployed) | 2,288 | 0.5647 | 0.5394 | 0.6311 |
| NyayaFacts gold | v2 facts | 2,288 | 0.5966 | 0.5949 | 0.6459 |
| NyayaFacts gold | v2 full | 2,288 | 0.5809 | 0.5768 | 0.6278 |
| PredEx test | Majority class | 2,795 | 0.4941 | 0.3307 | 0.5000 |
| PredEx test | TF-IDF + LogReg (full) | 2,795 | 0.6490 | 0.6489 | 0.7149 |
| PredEx test | v1 InLegalBERT last-512 (deployed) | 2,795 | 0.7624 | 0.7624 | 0.8452 |
| PredEx test | v1 TF-IDF + Linear SVM | 2,795 | 0.6726 | 0.6715 | 0.7333 |
| PredEx test | v1 TF-IDF + Logistic Regression | 2,795 | 0.6691 | 0.6690 | 0.7344 |
| PredEx test | v1 TF-IDF + Naive Bayes | 2,795 | 0.6072 | 0.6071 | 0.6451 |
| PredEx test | v2 full | 2,795 | 0.7828 | 0.7828 | 0.8708 |
| PredEx clean | Majority class | 2,670 | 0.4906 | 0.3291 | 0.5000 |
| PredEx clean | TF-IDF + LogReg (full) | 2,670 | 0.6483 | 0.6483 | 0.7132 |
| PredEx clean | v1 InLegalBERT last-512 (deployed) | 2,670 | 0.7596 | 0.7595 | 0.8420 |
| PredEx clean | v1 TF-IDF + Linear SVM | 2,670 | 0.6596 | 0.6585 | 0.7160 |
| PredEx clean | v1 TF-IDF + Logistic Regression | 2,670 | 0.6562 | 0.6562 | 0.7178 |
| PredEx clean | v1 TF-IDF + Naive Bayes | 2,670 | 0.6037 | 0.6035 | 0.6397 |
| PredEx clean | v2 full | 2,670 | 0.7816 | 0.7816 | 0.8701 |

Leakage gap on the same 2,288 cases: full judgment 0.7937, facts only 0.5949.

Full per-class recall, MCC and calibration error for every row are in `docs/pdf-source/eval_summary.json`.
