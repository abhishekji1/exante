---
doc: Project Blueprint
order: 1
title: ExAnte
subtitle: Indian Supreme Court judgment analytics and leakage-aware outcome prediction
version: 2.0.0-draft
date: 2026-12-21
author: K Abhishek
status: draft
---

# 1. Summary
ExAnte predicts whether an appeal before the Supreme Court of India is likely to be accepted or rejected. It also shows the most similar earlier cases, the laws they cite and a short AI explanation, and it offers an interactive dashboard of seventy years of decisions. Version 2 reworks the deployed capstone app with two research-backed changes:

- a model that reads long judgments in several chunks instead of only the last 512 tokens;
- a separate facts-only model, so predictions from a user's own description are no longer made by a model that learned to read the court's reasoning.

A last tab reports every model's metrics side by side with published results, and shows the live system status. It runs on the existing Hugging Face Space.

> [!LAYMAN]
> Think of two trainee lawyers. One has read the full judgment, including the judges' reasoning, so of course they often guess the verdict. The other has only the facts as they stood before the hearing, which is what a real client brings in. ExAnte v2 trains and reports both separately, so you can see how good a genuine forecast is and how much of the full-text score came from reading the judges' minds.

# 2. Source of this blueprint
Written by OmniAgent from the owner's request on 2026-12-21. No owner blueprint folder was supplied. The owner's earlier design notes (ExAnte Model Architecture, Literature Review Notes, Sections/Tools/Platforms, Capstone proposal) were read and used as the base idea.

| Item | Value |
|---|---|
| Request | Improve and re-host ExAnte after reviewing papers and better alternatives; put the metrics in the last tab; use a better dataset if needed; rework the project on the base idea if better |
| Tier | L: research, two training runs on Kaggle GPU, application rework, deployment and CI |
| Blueprint coverage | not a blueprint run |
| Current status | draft (architecture approved by the owner on 2026-12-21) |

# 3. Goals, scope and acceptance criteria
## 3.1 Goals
- Beat the deployed v1 model (InLegalBERT, last 512 tokens, PredEx test accuracy 0.762, macro-F1 0.762) on the same 2,795 test cases, with a significance test.
- Add a leakage-aware, facts-only model and report it on a temporal test set (cases decided from July 2024 on), next to a majority-class baseline and a TF-IDF baseline.
- Route each input to the right model: a pasted judgment goes to the full-judgment model; facts or a plain-language situation go to the facts model.
- Search earlier cases across about 50,000 judgments instead of 14,785.
- Show all metrics, published comparisons and live status in a final "Metrics & Status" tab.
- Keep it free to run: Hugging Face ZeroGPU Space, CPU inference, LLM through a fallback router.

## 3.2 Acceptance criteria
| ID | Criterion | How it is checked | Result |
|---|---|---|---|
| A1 | v2 full-judgment model macro-F1 >= v1 (0.762) on the same PredEx test cases | metrics.json, McNemar test | pending |
| A2 | Facts model beats the majority and TF-IDF baselines on the FIRAC-2024 temporal test (macro-F1) | metrics.json | pending |
| A3 | No training case appears in any test set (case name and text-hash check) | build_data.py audit output | pending |
| A4 | Prediction answers in under 5 s on the Space CPU (p50) | measure_performance.py | pending |
| A5 | Last tab shows model comparison, published results and live status | capture_samples.py | pending |
| A6 | The LLM is called only through the router; offline router tests pass | pytest | pending |
| A7 | Live Space answers a real prediction; CI green on a real push | gradio_client, gh run | pending |

## 3.3 Out of scope
- Legal advice, High Court and district court prediction, regional languages.
- QLoRA fine-tuning of an 8B LLM (the literature shows fine-tuned 7B to 8B LLMs score 0.43 to 0.55 macro-F1 on long Indian judgments, so they are not worth the GPU budget for prediction).
- Power BI (replaced by the Plotly dashboard already in v1).

# 4. Architecture
Requests flow as follows:
1. The input box detects whether the text is a judgment or a description.
2. **Judgment:** the chunked InLegalBERT reads the opening chunk plus the last three chunks.
3. **Description:** the LLM rewrites it as a neutral statement of facts, which the facts model reads.
4. Both models' probabilities are temperature-calibrated. Below a confidence threshold chosen on validation data, the result says "too close to call".
5. Hybrid search (BGE-small vectors plus BM25, merged with reciprocal rank fusion) finds the five most similar earlier cases and the laws they cite.
6. The LLM writes a short explanation from those inputs only, and a checker removes any case citation that was not retrieved.

> [!LAYMAN]
> It works like a law clerk's desk. The clerk first sorts what you hand in: a full judgment goes to the senior reader, a story about your problem goes to the facts specialist. Then the clerk pulls the five most similar old files from the archive and writes a short note on why the case leans one way.

## 4.1 Components
| Component | What it does | Technology | Runs on |
|---|---|---|---|
| Data builder | Cleans, de-duplicates and splits PredEx, NyayaFacts and FIRAC; extracts laws and case types | pandas, regex | local CPU |
| Trainer | Trains the chunked full-judgment model, the facts model and the baselines; builds the search index | PyTorch, Transformers, scikit-learn | Kaggle 2x T4 |
| Model service | Loads the artifacts once and serves predict, search and case lookup | Python core module | HF Space CPU |
| LLM router | Ordered fallback Groq -> OpenAI with cooldowns | stdlib HTTP | HF Space |
| Website | Dashboard, Predict, Case lookup, About, Metrics & Status | Gradio 6, Plotly | HF ZeroGPU Space |
| CI/CD | Offline tests, then redeploy the Space | GitHub Actions | GitHub |

# 5. Models and tools chosen
Filled in as built (see the final version of this document).

# 6. Data
| Dataset | Source | Licence | Size | Use |
|---|---|---|---|---|
| PredEx | L-NLProc/PredEx (HF) | Apache-2.0 | 14,785 cases after dedup | Full-judgment model; same split as v1 |
| NyayaFacts | L-NLProc/TathyaNyaya-and-FactLegalLlama-NyayaFacts-Datasets | Apache-2.0 | 12,387 PredEx cases with expert facts | Facts model (train split only); gold-facts test on PredEx test cases |
| FIRAC-APPEALS (supreme_court) | mborcin/firac-appeals | CC-BY-4.0 | 37,894 cases, 1950 to 2026 | Facts model; temporal test (decided from 2024-07-01); search corpus; dashboard |

# 7. Key decisions
| Decision | Chosen | Rejected alternative | Why |
|---|---|---|---|
| Full-judgment model | InLegalBERT chunk encoder with attention pooling | RoBERTa-large tail | Hierarchical reading gave +6 F1 on ILDC (Malik et al. 2021); RoBERTa-large is about 3x slower on CPU |
| Facts data | FIRAC-APPEALS + de-duplicated NyayaFacts | NyayaFacts as released | train_multi.csv contains every test row |
| Larger corpora | not used | NyayaAnumana, ILDC | gated, and the full-text track must stay comparable with v1 |

# 8. Deployment
| Environment | URL | Hosting | Owner account (key name) | Status |
|---|---|---|---|---|
| Live | https://huggingface.co/spaces/abhishek-1-gglacc/exante | HF Space, Gradio, zero-a10g | abhishek-1-gglacc (HUGGINGFACE_FULL_ACCESS_API_KEY_1) | v1 live; v2 pending |

# 9. Risks and limitations
| Risk | Effect | Mitigation |
|---|---|---|
| FIRAC labels and facts are LLM-generated | silver labels; some facts still hint at the outcome | report as silver; also test on expert NyayaFacts facts |
| Full-judgment text contains reasoning | full-text scores overstate true forecasting | reported side by side with facts-only scores (leakage gap) |
| Kaggle session limits | training stops | per-epoch checkpoints; 9.5 h soft deadline |

# 10. Version history
| Version | Date | Change |
|---|---|---|
| 2.0.0-draft | 2026-12-21 | v2 plan approved |

# 11. Sources
- Malik et al., ILDC for CJPE, ACL 2021: https://aclanthology.org/2021.acl-long.313.pdf
- Nigam et al., PredEx, Findings ACL 2024: https://arxiv.org/abs/2406.04136
- Borcin and Jose, FIRAC-APPEALS, NLLP 2026: https://aclanthology.org/2026.nllp-1.36/
- Nigam et al., TathyaNyaya and FactLegalLlama (local PDF in Base Papers)
- Benedetto et al., AI and Law 33 (2025): https://doi.org/10.1007/s10506-024-09397-8
