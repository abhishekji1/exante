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

| Metric | Value |
|---|---|
| tests.firac_2024.models.Majority class.n | 1,356 |
| tests.firac_2024.models.Majority class.accuracy | 0.7485 |
| tests.firac_2024.models.Majority class.macro_f1 | 0.4281 |
| tests.firac_2024.models.Majority class.balanced_accuracy | 0.5 |
| tests.firac_2024.models.Majority class.mcc | 0 |
| tests.firac_2024.models.Majority class.roc_auc | 0.5 |
| tests.firac_2024.models.Majority class.ece | 0.2515 |
| tests.firac_2024.models.Majority class.recall_accepted | 1 |
| tests.firac_2024.models.Majority class.recall_rejected | 0 |
| tests.firac_2024.models.TF-IDF + LogReg (facts).n | 1,356 |
| tests.firac_2024.models.TF-IDF + LogReg (facts).accuracy | 0.7279 |
| tests.firac_2024.models.TF-IDF + LogReg (facts).macro_f1 | 0.6147 |
| tests.firac_2024.models.TF-IDF + LogReg (facts).balanced_accuracy | 0.6089 |
| tests.firac_2024.models.TF-IDF + LogReg (facts).mcc | 0.2334 |
| tests.firac_2024.models.TF-IDF + LogReg (facts).roc_auc | 0.699 |
| tests.firac_2024.models.TF-IDF + LogReg (facts).ece | 0.0318 |
| tests.firac_2024.models.TF-IDF + LogReg (facts).recall_accepted | 0.8483 |
| tests.firac_2024.models.TF-IDF + LogReg (facts).recall_rejected | 0.3695 |
| tests.firac_2024.models.v1 InLegalBERT last-512 (deployed).n | 1,356 |
| tests.firac_2024.models.v1 InLegalBERT last-512 (deployed).accuracy | 0.7382 |
| tests.firac_2024.models.v1 InLegalBERT last-512 (deployed).macro_f1 | 0.4827 |
| tests.firac_2024.models.v1 InLegalBERT last-512 (deployed).balanced_accuracy | 0.5165 |
| tests.firac_2024.models.v1 InLegalBERT last-512 (deployed).mcc | 0.0684 |
| tests.firac_2024.models.v1 InLegalBERT last-512 (deployed).roc_auc | 0.5694 |
| tests.firac_2024.models.v1 InLegalBERT last-512 (deployed).ece | 0.0452 |
| tests.firac_2024.models.v1 InLegalBERT last-512 (deployed).recall_accepted | 0.9626 |
| tests.firac_2024.models.v1 InLegalBERT last-512 (deployed).recall_rejected | 0.0704 |
| tests.firac_2024.models.v2 facts.n | 1,356 |
| tests.firac_2024.models.v2 facts.accuracy | 0.7928 |
| tests.firac_2024.models.v2 facts.macro_f1 | 0.7166 |
| tests.firac_2024.models.v2 facts.balanced_accuracy | 0.7107 |
| tests.firac_2024.models.v2 facts.mcc | 0.4343 |
| tests.firac_2024.models.v2 facts.roc_auc | 0.8073 |
| tests.firac_2024.models.v2 facts.ece | 0.0445 |
| tests.firac_2024.models.v2 facts.recall_accepted | 0.8759 |
| tests.firac_2024.models.v2 facts.recall_rejected | 0.5455 |
| tests.firac_2024.models.v2 full.n | 1,356 |
| tests.firac_2024.models.v2 full.accuracy | 0.7168 |
| tests.firac_2024.models.v2 full.macro_f1 | 0.5485 |
| tests.firac_2024.models.v2 full.balanced_accuracy | 0.5489 |
| tests.firac_2024.models.v2 full.mcc | 0.1231 |
| tests.firac_2024.models.v2 full.roc_auc | 0.6144 |
| tests.firac_2024.models.v2 full.ece | 0.1022 |
| tests.firac_2024.models.v2 full.recall_accepted | 0.8867 |
| tests.firac_2024.models.v2 full.recall_rejected | 0.2111 |
| tests.nyayafacts_gold.models.Majority class.n | 2,288 |
| tests.nyayafacts_gold.models.Majority class.accuracy | 0.4869 |
| tests.nyayafacts_gold.models.Majority class.macro_f1 | 0.3275 |
| tests.nyayafacts_gold.models.Majority class.balanced_accuracy | 0.5 |
| tests.nyayafacts_gold.models.Majority class.mcc | 0 |
| tests.nyayafacts_gold.models.Majority class.roc_auc | 0.5 |
| tests.nyayafacts_gold.models.Majority class.ece | 0.5131 |
| tests.nyayafacts_gold.models.Majority class.recall_accepted | 1 |
| tests.nyayafacts_gold.models.Majority class.recall_rejected | 0 |
| tests.nyayafacts_gold.models.TF-IDF + LogReg (facts).n | 2,288 |
| tests.nyayafacts_gold.models.TF-IDF + LogReg (facts).accuracy | 0.6119 |
| tests.nyayafacts_gold.models.TF-IDF + LogReg (facts).macro_f1 | 0.6118 |
| tests.nyayafacts_gold.models.TF-IDF + LogReg (facts).balanced_accuracy | 0.6119 |
| tests.nyayafacts_gold.models.TF-IDF + LogReg (facts).mcc | 0.2236 |
| tests.nyayafacts_gold.models.TF-IDF + LogReg (facts).roc_auc | 0.6622 |
| tests.nyayafacts_gold.models.TF-IDF + LogReg (facts).ece | 0.0565 |
| tests.nyayafacts_gold.models.TF-IDF + LogReg (facts).recall_accepted | 0.6104 |
| tests.nyayafacts_gold.models.TF-IDF + LogReg (facts).recall_rejected | 0.6133 |
| tests.nyayafacts_gold.models.v1 InLegalBERT last-512 (deployed).n | 2,288 |
| tests.nyayafacts_gold.models.v1 InLegalBERT last-512 (deployed).accuracy | 0.5647 |
| tests.nyayafacts_gold.models.v1 InLegalBERT last-512 (deployed).macro_f1 | 0.5394 |
| tests.nyayafacts_gold.models.v1 InLegalBERT last-512 (deployed).balanced_accuracy | 0.5712 |
| tests.nyayafacts_gold.models.v1 InLegalBERT last-512 (deployed).mcc | 0.1639 |
| tests.nyayafacts_gold.models.v1 InLegalBERT last-512 (deployed).roc_auc | 0.6311 |
| tests.nyayafacts_gold.models.v1 InLegalBERT last-512 (deployed).ece | 0.1163 |
| tests.nyayafacts_gold.models.v1 InLegalBERT last-512 (deployed).recall_accepted | 0.8205 |
| tests.nyayafacts_gold.models.v1 InLegalBERT last-512 (deployed).recall_rejected | 0.322 |
| tests.nyayafacts_gold.models.v2 facts.n | 2,288 |
| tests.nyayafacts_gold.models.v2 facts.accuracy | 0.5966 |
| tests.nyayafacts_gold.models.v2 facts.macro_f1 | 0.5949 |
| tests.nyayafacts_gold.models.v2 facts.balanced_accuracy | 0.5953 |
| tests.nyayafacts_gold.models.v2 facts.mcc | 0.1916 |
| tests.nyayafacts_gold.models.v2 facts.roc_auc | 0.6459 |
| tests.nyayafacts_gold.models.v2 facts.ece | 0.0438 |
| tests.nyayafacts_gold.models.v2 facts.recall_accepted | 0.5458 |
| tests.nyayafacts_gold.models.v2 facts.recall_rejected | 0.6448 |
| tests.nyayafacts_gold.models.v2 full.n | 2,288 |
| tests.nyayafacts_gold.models.v2 full.accuracy | 0.5809 |
| tests.nyayafacts_gold.models.v2 full.macro_f1 | 0.5768 |
| tests.nyayafacts_gold.models.v2 full.balanced_accuracy | 0.5838 |
| tests.nyayafacts_gold.models.v2 full.mcc | 0.1718 |
| tests.nyayafacts_gold.models.v2 full.roc_auc | 0.6278 |
| tests.nyayafacts_gold.models.v2 full.ece | 0.0651 |
| tests.nyayafacts_gold.models.v2 full.recall_accepted | 0.6966 |
| tests.nyayafacts_gold.models.v2 full.recall_rejected | 0.471 |
| tests.predex_test.models.Majority class.n | 2,795 |
| tests.predex_test.models.Majority class.accuracy | 0.4941 |
| tests.predex_test.models.Majority class.macro_f1 | 0.3307 |
| tests.predex_test.models.Majority class.balanced_accuracy | 0.5 |
| tests.predex_test.models.Majority class.mcc | 0 |
| tests.predex_test.models.Majority class.roc_auc | 0.5 |
| tests.predex_test.models.Majority class.ece | 0.5059 |
| tests.predex_test.models.Majority class.recall_accepted | 1 |
| tests.predex_test.models.Majority class.recall_rejected | 0 |
| tests.predex_test.models.TF-IDF + LogReg (full).n | 2,795 |
| tests.predex_test.models.TF-IDF + LogReg (full).accuracy | 0.649 |
| tests.predex_test.models.TF-IDF + LogReg (full).macro_f1 | 0.6489 |
| tests.predex_test.models.TF-IDF + LogReg (full).balanced_accuracy | 0.6493 |
| tests.predex_test.models.TF-IDF + LogReg (full).mcc | 0.2988 |
| tests.predex_test.models.TF-IDF + LogReg (full).roc_auc | 0.7149 |
| tests.predex_test.models.TF-IDF + LogReg (full).ece | 0.0239 |
| tests.predex_test.models.TF-IDF + LogReg (full).recall_accepted | 0.6727 |
| tests.predex_test.models.TF-IDF + LogReg (full).recall_rejected | 0.6259 |
| tests.predex_test.models.v1 InLegalBERT last-512 (deployed).n | 2,795 |
| tests.predex_test.models.v1 InLegalBERT last-512 (deployed).accuracy | 0.7624 |
| tests.predex_test.models.v1 InLegalBERT last-512 (deployed).macro_f1 | 0.7624 |
| tests.predex_test.models.v1 InLegalBERT last-512 (deployed).balanced_accuracy | 0.7624 |
| tests.predex_test.models.v1 InLegalBERT last-512 (deployed).mcc | 0.5248 |
| tests.predex_test.models.v1 InLegalBERT last-512 (deployed).roc_auc | 0.8452 |
| tests.predex_test.models.v1 InLegalBERT last-512 (deployed).ece | 0.0255 |
| tests.predex_test.models.v1 InLegalBERT last-512 (deployed).recall_accepted | 0.7618 |
| tests.predex_test.models.v1 InLegalBERT last-512 (deployed).recall_rejected | 0.7631 |
| tests.predex_test.models.v1 TF-IDF + Linear SVM.n | 2,795 |
| tests.predex_test.models.v1 TF-IDF + Linear SVM.accuracy | 0.6726 |
| tests.predex_test.models.v1 TF-IDF + Linear SVM.macro_f1 | 0.6715 |
| tests.predex_test.models.v1 TF-IDF + Linear SVM.balanced_accuracy | 0.6734 |
| tests.predex_test.models.v1 TF-IDF + Linear SVM.mcc | 0.3498 |
| tests.predex_test.models.v1 TF-IDF + Linear SVM.roc_auc | 0.7333 |
| tests.predex_test.models.v1 TF-IDF + Linear SVM.ece | 0.0308 |
| tests.predex_test.models.v1 TF-IDF + Linear SVM.recall_accepted | 0.7408 |
| tests.predex_test.models.v1 TF-IDF + Linear SVM.recall_rejected | 0.6061 |
| tests.predex_test.models.v1 TF-IDF + Logistic Regression.n | 2,795 |
| tests.predex_test.models.v1 TF-IDF + Logistic Regression.accuracy | 0.6691 |
| tests.predex_test.models.v1 TF-IDF + Logistic Regression.macro_f1 | 0.669 |
| tests.predex_test.models.v1 TF-IDF + Logistic Regression.balanced_accuracy | 0.6693 |
| tests.predex_test.models.v1 TF-IDF + Logistic Regression.mcc | 0.3387 |
| tests.predex_test.models.v1 TF-IDF + Logistic Regression.roc_auc | 0.7344 |
| tests.predex_test.models.v1 TF-IDF + Logistic Regression.ece | 0.0252 |
| tests.predex_test.models.v1 TF-IDF + Logistic Regression.recall_accepted | 0.6879 |
| tests.predex_test.models.v1 TF-IDF + Logistic Regression.recall_rejected | 0.6506 |
| tests.predex_test.models.v1 TF-IDF + Naive Bayes.n | 2,795 |
| tests.predex_test.models.v1 TF-IDF + Naive Bayes.accuracy | 0.6072 |
| tests.predex_test.models.v1 TF-IDF + Naive Bayes.macro_f1 | 0.6071 |
| tests.predex_test.models.v1 TF-IDF + Naive Bayes.balanced_accuracy | 0.6072 |
| tests.predex_test.models.v1 TF-IDF + Naive Bayes.mcc | 0.2143 |
| tests.predex_test.models.v1 TF-IDF + Naive Bayes.roc_auc | 0.6451 |
| tests.predex_test.models.v1 TF-IDF + Naive Bayes.ece | 0.168 |
| tests.predex_test.models.v1 TF-IDF + Naive Bayes.recall_accepted | 0.6075 |
| tests.predex_test.models.v1 TF-IDF + Naive Bayes.recall_rejected | 0.6068 |
| tests.predex_test.models.v2 full.n | 2,795 |
| tests.predex_test.models.v2 full.accuracy | 0.7828 |
| tests.predex_test.models.v2 full.macro_f1 | 0.7828 |
| tests.predex_test.models.v2 full.balanced_accuracy | 0.783 |
| tests.predex_test.models.v2 full.mcc | 0.566 |
| tests.predex_test.models.v2 full.roc_auc | 0.8708 |
| tests.predex_test.models.v2 full.ece | 0.0354 |
| tests.predex_test.models.v2 full.recall_accepted | 0.7958 |
| tests.predex_test.models.v2 full.recall_rejected | 0.7702 |
| tests.predex_test_clean.models.Majority class.n | 2,670 |
| tests.predex_test_clean.models.Majority class.accuracy | 0.4906 |
| tests.predex_test_clean.models.Majority class.macro_f1 | 0.3291 |
| tests.predex_test_clean.models.Majority class.balanced_accuracy | 0.5 |
| tests.predex_test_clean.models.Majority class.mcc | 0 |
| tests.predex_test_clean.models.Majority class.roc_auc | 0.5 |
| tests.predex_test_clean.models.Majority class.ece | 0.5094 |
| tests.predex_test_clean.models.Majority class.recall_accepted | 1 |
| tests.predex_test_clean.models.Majority class.recall_rejected | 0 |
| tests.predex_test_clean.models.TF-IDF + LogReg (full).n | 2,670 |
| tests.predex_test_clean.models.TF-IDF + LogReg (full).accuracy | 0.6483 |
| tests.predex_test_clean.models.TF-IDF + LogReg (full).macro_f1 | 0.6483 |
| tests.predex_test_clean.models.TF-IDF + LogReg (full).balanced_accuracy | 0.6486 |
| tests.predex_test_clean.models.TF-IDF + LogReg (full).mcc | 0.2973 |
| tests.predex_test_clean.models.TF-IDF + LogReg (full).roc_auc | 0.7132 |
| tests.predex_test_clean.models.TF-IDF + LogReg (full).ece | 0.0237 |
| tests.predex_test_clean.models.TF-IDF + LogReg (full).recall_accepted | 0.6641 |
| tests.predex_test_clean.models.TF-IDF + LogReg (full).recall_rejected | 0.6331 |
| tests.predex_test_clean.models.v1 InLegalBERT last-512 (deployed).n | 2,670 |
| tests.predex_test_clean.models.v1 InLegalBERT last-512 (deployed).accuracy | 0.7596 |
| tests.predex_test_clean.models.v1 InLegalBERT last-512 (deployed).macro_f1 | 0.7595 |
| tests.predex_test_clean.models.v1 InLegalBERT last-512 (deployed).balanced_accuracy | 0.7595 |
| tests.predex_test_clean.models.v1 InLegalBERT last-512 (deployed).mcc | 0.519 |
| tests.predex_test_clean.models.v1 InLegalBERT last-512 (deployed).roc_auc | 0.842 |
| tests.predex_test_clean.models.v1 InLegalBERT last-512 (deployed).ece | 0.0263 |
| tests.predex_test_clean.models.v1 InLegalBERT last-512 (deployed).recall_accepted | 0.7573 |
| tests.predex_test_clean.models.v1 InLegalBERT last-512 (deployed).recall_rejected | 0.7618 |
| tests.predex_test_clean.models.v1 TF-IDF + Linear SVM.n | 2,670 |
| tests.predex_test_clean.models.v1 TF-IDF + Linear SVM.accuracy | 0.6596 |
| tests.predex_test_clean.models.v1 TF-IDF + Linear SVM.macro_f1 | 0.6585 |
| tests.predex_test_clean.models.v1 TF-IDF + Linear SVM.balanced_accuracy | 0.6608 |
| tests.predex_test_clean.models.v1 TF-IDF + Linear SVM.mcc | 0.3243 |
| tests.predex_test_clean.models.v1 TF-IDF + Linear SVM.roc_auc | 0.716 |
| tests.predex_test_clean.models.v1 TF-IDF + Linear SVM.ece | 0.0246 |
| tests.predex_test_clean.models.v1 TF-IDF + Linear SVM.recall_accepted | 0.7282 |
| tests.predex_test_clean.models.v1 TF-IDF + Linear SVM.recall_rejected | 0.5934 |
| tests.predex_test_clean.models.v1 TF-IDF + Logistic Regression.n | 2,670 |
| tests.predex_test_clean.models.v1 TF-IDF + Logistic Regression.accuracy | 0.6562 |
| tests.predex_test_clean.models.v1 TF-IDF + Logistic Regression.macro_f1 | 0.6562 |
| tests.predex_test_clean.models.v1 TF-IDF + Logistic Regression.balanced_accuracy | 0.6565 |
| tests.predex_test_clean.models.v1 TF-IDF + Logistic Regression.mcc | 0.3131 |
| tests.predex_test_clean.models.v1 TF-IDF + Logistic Regression.roc_auc | 0.7178 |
| tests.predex_test_clean.models.v1 TF-IDF + Logistic Regression.ece | 0.031 |
| tests.predex_test_clean.models.v1 TF-IDF + Logistic Regression.recall_accepted | 0.6733 |
| tests.predex_test_clean.models.v1 TF-IDF + Logistic Regression.recall_rejected | 0.6397 |
| tests.predex_test_clean.models.v1 TF-IDF + Naive Bayes.n | 2,670 |
| tests.predex_test_clean.models.v1 TF-IDF + Naive Bayes.accuracy | 0.6037 |
| tests.predex_test_clean.models.v1 TF-IDF + Naive Bayes.macro_f1 | 0.6035 |
| tests.predex_test_clean.models.v1 TF-IDF + Naive Bayes.balanced_accuracy | 0.6035 |
| tests.predex_test_clean.models.v1 TF-IDF + Naive Bayes.mcc | 0.2071 |
| tests.predex_test_clean.models.v1 TF-IDF + Naive Bayes.roc_auc | 0.6397 |
| tests.predex_test_clean.models.v1 TF-IDF + Naive Bayes.ece | 0.1702 |
| tests.predex_test_clean.models.v1 TF-IDF + Naive Bayes.recall_accepted | 0.5916 |
| tests.predex_test_clean.models.v1 TF-IDF + Naive Bayes.recall_rejected | 0.6154 |
| tests.predex_test_clean.models.v2 full.n | 2,670 |
| tests.predex_test_clean.models.v2 full.accuracy | 0.7816 |
| tests.predex_test_clean.models.v2 full.macro_f1 | 0.7816 |
| tests.predex_test_clean.models.v2 full.balanced_accuracy | 0.7818 |
| tests.predex_test_clean.models.v2 full.mcc | 0.5636 |
| tests.predex_test_clean.models.v2 full.roc_auc | 0.8701 |
| tests.predex_test_clean.models.v2 full.ece | 0.0354 |
| tests.predex_test_clean.models.v2 full.recall_accepted | 0.7924 |
| tests.predex_test_clean.models.v2 full.recall_rejected | 0.7713 |
| comparisons.v2_full_vs_v1_on_predex_test.cases | 2,795 |
| comparisons.v2_full_vs_v1_on_predex_test.b_right_a_wrong | 227 |
| comparisons.v2_full_vs_v1_on_predex_test.a_right_b_wrong | 170 |
| comparisons.v2_full_vs_v1_on_predex_test.p_value | 0.004883 |
| comparisons.v2_full_vs_v1_on_predex_test_clean.cases | 2,670 |
| comparisons.v2_full_vs_v1_on_predex_test_clean.b_right_a_wrong | 218 |
| comparisons.v2_full_vs_v1_on_predex_test_clean.a_right_b_wrong | 159 |
| comparisons.v2_full_vs_v1_on_predex_test_clean.p_value | 0.002768 |
| leakage_gap_macro_f1.cases | 2,288 |
| leakage_gap_macro_f1.full_judgment | 0.7937 |
| leakage_gap_macro_f1.facts_only | 0.5949 |
