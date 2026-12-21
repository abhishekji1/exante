---
doc: Project Blueprint
order: 1
title: ExAnte
subtitle: Indian Supreme Court judgment analytics and leakage-aware outcome prediction
version: 2.0.0
date: 2026-12-21
author: K Abhishek
status: partial
---

# 1. Summary
ExAnte predicts whether an appeal before the Supreme Court of India is likely to be accepted or rejected. It shows the five most similar decided cases and the laws they cite, writes a short AI explanation, and offers an interactive dashboard of 46,578 decisions from 1950 to 2026. Version 2 reworks the deployed capstone app (v1) with two research-backed changes:

- a model that reads a long judgment in several chunks instead of only its last 512 tokens;
- a separate facts-only model, so that a user's own description is no longer judged by a model that learned to read the court's reasoning.

The last tab, Metrics & Status, reports every model on every test set next to published results, and shows the live system status. v2 runs on the existing Hugging Face Space: https://huggingface.co/spaces/abhishek-1-gglacc/exante

| Result (macro F1, test cases never used in training) | v1 (deployed before) | v2 |
|---|---|---|
| PredEx test, full judgments (2,795 cases) | 0.762 | **0.783** (McNemar p = 0.005) |
| PredEx test, clean subset (2,670 cases with no copy in v1's training data) | 0.760 | **0.782** (p = 0.003) |
| FIRAC-APPEALS facts, decided July 2024 to 2026 (1,356 cases) | 0.483 | **0.717** (facts model) |
| NyayaFacts expert facts of PredEx test cases (2,288 cases) | 0.539 | 0.595 (TF-IDF baseline: 0.612) |

> [!LAYMAN]
> Think of two trainee lawyers. One has read the full judgment, including the judges' reasoning, so of course they often guess the verdict. The other has only the facts as they stood before the hearing, which is what a real client brings in. ExAnte v2 trains and reports both separately, so you can see how good a genuine forecast is (about 0.6 to 0.7) and how much of the full-text score (about 0.8) came from reading the judges' minds.

# 2. Source of this blueprint
Written by OmniAgent from the owner's request on 2026-12-21; no owner blueprint folder was supplied. The owner's earlier design notes (ExAnte Model Architecture, Literature Review Notes, Sections/Tools/Platforms, Capstone proposal) were read and used as the base idea. The draft (2.0.0-draft) was approved by the owner at the architecture checkpoint; this version records what was built and measured.

| Item | Value |
|---|---|
| Request | Improve and re-host ExAnte after reviewing papers and better alternatives; put the metrics in the last tab; use a better dataset if needed; rework the project on the base idea if better |
| Tier | L: research, two Kaggle GPU training runs, application rework, deployment, CI |
| Current status | partial: live and verified; the CI deploy step awaits the owner's approval to store the HF token in GitHub, and the OpenAI fallback has no credit (Failure Report) |

# 3. Goals, scope and acceptance criteria
## 3.1 Goals
- Beat the deployed v1 model on the same PredEx test cases, with a significance test.
- Add a leakage-aware, facts-only model and report it on a temporal test set, next to majority-class and TF-IDF baselines.
- Route each input to the right model: a pasted judgment to the full-judgment model; facts or a plain-language situation to the facts model.
- Search similar cases across about 46,000 judgments instead of 14,785.
- Show all metrics, published comparisons and live status in a final Metrics & Status tab.
- Keep it free to run: Hugging Face ZeroGPU Space, CPU inference, LLM through a fallback router.

## 3.2 Acceptance criteria
| ID | Criterion | How it was checked | Result |
|---|---|---|---|
| A1 | v2 full-judgment macro F1 at least v1's on the same PredEx test cases | metrics.json, McNemar test | **Met**: 0.783 vs 0.762, p = 0.005; clean subset 0.782 vs 0.760, p = 0.003 |
| A2 | Facts model beats the majority and TF-IDF baselines on the FIRAC-2024 temporal test | metrics.json | **Met**: 0.717 vs 0.615 (TF-IDF) and 0.428 (majority) |
| A3 | No training case appears in any test set | build_data.py audit: normalised text, opening, ending and case name | **Met** after a fix: the independent review found 75 test cases that were whitespace variants of training cases; the check was rebuilt, 174 training rows removed and the models retrained |
| A4 | Prediction answers in under 5 s on the Space (p50) | scripts/measure_predict.py on the live Space | **Met**: 3.1 s p50 for a pasted judgment, 2.5 s for a description |
| A5 | Last tab shows model comparison, published results and live status | capture_samples.py (S7), review | **Met** |
| A6 | The LLM is called only through the router; offline router tests pass | grep, pytest (41 passed) | **Met** |
| A7 | Live Space answers a real prediction; CI green on a real push | gradio_client on the live URL; GitHub Actions run 50708680929 | **Partly met**: live verified and CI tests green; the CI deploy job is not yet enabled (needs the HF_TOKEN GitHub secret) |

## 3.3 Out of scope
- Legal advice, High Court and district court prediction, regional languages.
- QLoRA fine-tuning of an 8B LLM: the literature shows fine-tuned 7B to 8B LLMs score 0.43 to 0.55 macro F1 on long Indian judgments, below an InLegalBERT classifier, so they are not worth the GPU budget for prediction.
- Power BI (replaced by the Plotly dashboard already in v1).

# 4. Architecture
![Architecture](images/architecture.png)

A request flows like this:
1. The input box decides whether the text is a judgment (long, or medium length with court-style wording) or a description. The user can override this.
2. **Judgment:** the full-judgment model reads the opening chunk and the last three 510-token chunks; an attention layer weighs them.
3. **Facts or a description:** the LLM first rewrites the text as neutral facts (no new names, dates or amounts), and the facts model reads that.
4. Probabilities are temperature-calibrated. The 20% least confident results (threshold set on tuning data) are shown as "too close to call".
5. Hybrid search (BGE-small vectors plus BM25, merged with reciprocal rank fusion) finds the five most similar decided cases and the laws they cite. The pasted case itself is never returned: its opening and sampled 8-word passages are matched against every judgment.
6. The LLM writes a short explanation from those inputs only. Code then removes citations to cases that were not retrieved, removes sentences that claim which side wins, and flags any Section or Article not in the retrieved laws or the user's text.

> [!LAYMAN]
> It works like a law clerk's desk. The clerk first sorts what you hand in: a full judgment goes to the senior reader, a story about your problem goes to the facts specialist. Then the clerk pulls the five most similar old files from the archive and writes a short note on why the case leans one way, and a supervisor crosses out anything in the note that is not in those files.

## 4.1 Components
| Component | What it does | Technology | Runs on |
|---|---|---|---|
| Data builder | Cleans, de-duplicates and splits PredEx, NyayaFacts and FIRAC; extracts laws and case types; leak checks | pandas, regex (training/build_data.py) | local CPU |
| Trainer | Full-judgment model, facts model, baselines, search index, metrics | PyTorch 2.11, Transformers 5.20, scikit-learn 1.6.1 (training/train_kaggle.py) | Kaggle, 2x Tesla T4, 69 min |
| Fingerprints | Sampled 8-word passage hashes of all 14,785 PredEx judgments | training/build_fingerprints.py | local CPU |
| Artifacts repo | Models, index, data, metrics (808 MB) | HF model repo abhishek-1-gglacc/exante-v2-artifacts | Hugging Face |
| Model service | Loads everything once; predict, search, case lookup, status | app/core.py | HF Space CPU |
| LLM router | Ordered fallback Groq then OpenAI, with cooldowns | app/llm_router.py | HF Space |
| Website | Dashboard, Predict, Case lookup, About, Metrics & Status | Gradio 6.34, Plotly (gradio_app.py) | HF ZeroGPU Space |
| CI | Offline tests on every push; deploy job ready | GitHub Actions | GitHub |

# 5. Models and tools chosen
## 5.1 InLegalBERT (both prediction models)
- **Job:** encoder of the full-judgment model and of the facts model.
- **Identity:** law-ai/InLegalBERT (BERT-base, 110M parameters, MIT licence), https://huggingface.co/law-ai/InLegalBERT. Fine-tuned for 3 epochs each; stored in fp16 (209 MB each).
- **Why:** pre-trained on 5.4 million Indian legal documents, so it knows the vocabulary of Indian judgments; v1 already showed it beats TF-IDF models by about 9 macro-F1 points. Alternatives: RoBERTa-large (about 3x slower on a CPU Space, no Indian legal pre-training), Longformer (needs a GPU at inference for long inputs), a fine-tuned 8B LLM (lower scores in the literature, far higher cost).
- **How it works:** the judgment is cut into 510-token chunks; the opening chunk and the last three go through the encoder; a small attention layer learns how much each chunk matters and pools them; a linear layer outputs accepted or rejected. Hierarchical reading beat last-512 truncation by about 6 macro-F1 on ILDC (Malik et al., ACL 2021).

> [!LAYMAN]
> Like a reader who skims the first page and the last few pages of a long file, then decides which pages mattered most before giving a verdict.

## 5.2 Facts-only training data
- **Job:** teaches the facts model to forecast from facts alone.
- **Identity:** FIRAC-APPEALS supreme_court (mborcin/firac-appeals, CC-BY-4.0, 37,894 appeals 1950 to 2026, machine-written facts and silver labels) plus NyayaFacts expert facts (L-NLProc, Apache-2.0).
- **Why:** facts written without the court's reasoning reduce outcome leakage. NyayaFacts as released was rejected: its train_multi.csv contains every test and dev row. Cases decided from July 2024 form a temporal test, so the model is tested on decisions later than anything it trained on.

> [!LAYMAN]
> Like practising for an exam with case summaries that stop before the verdict, and then being tested on cases from a later year.

## 5.3 Search: BGE-small, BM25 and fusion
- **Job:** finds similar decided cases.
- **Identity:** BAAI/bge-small-en-v1.5 (33M parameters, MIT), BM25 (k1 1.5, b 0.75) over the same texts, reciprocal rank fusion (Cormack et al. 2009).
- **Why:** vectors catch cases that mean the same thing in other words; BM25 catches exact legal terms such as section numbers. BGE-small runs on CPU in about 0.1 s per query.

> [!LAYMAN]
> Two librarians search the archive, one by meaning and one by exact words, and you get the files both of them rank highly.

## 5.4 LLM through the router
- **Job:** rewrites descriptions as neutral facts; writes the explanation.
- **Identity:** Groq openai/gpt-oss-120b, then openai/gpt-oss-20b (key LLM_1_Groq_API_KEY), then OpenAI gpt-4.1-mini (key LLM_2_OpenAI_API_KEY), in app/llm_router.py.
- **Why:** Groq answers in about 0.5 s and has a free tier; the router moves to the next model on a limit or error, so the prediction never waits on one provider. The prediction itself never depends on the LLM.

> [!LAYMAN]
> Like an assistant who writes the cover note: if the first assistant is busy, the next one in line writes it, and the verdict is already decided before either is asked.

## 5.5 Hosting and tools
| Tool | Version | Why |
|---|---|---|
| Hugging Face Space, Gradio SDK, ZeroGPU hardware | Gradio 6.34, Python 3.12, torch 2.11 | Free hosting for Gradio apps; the models run on its CPU |
| HF model repo | exante-v2-artifacts, revision 1e22f24 | The Space's own storage is capped at 1 GB; v1 files already used 650 MB |
| Kaggle notebooks | 2x Tesla T4 | Free GPU; both models trained in parallel in 69 minutes |
| GitHub Actions | checkout v7, setup-python v7 | Offline tests on every push |

# 6. Data
| Dataset | Source | Licence | Rows used | Use |
|---|---|---|---|---|
| PredEx | L-NLProc/PredEx | Apache-2.0 | 14,785 cases; 10,613 train, 1,199 tuning, 2,795 test (v1 split) | Full-judgment model |
| NyayaFacts | L-NLProc/TathyaNyaya-and-FactLegalLlama-NyayaFacts-Datasets | Apache-2.0 | 12,080 PredEx cases with expert facts | Facts model (train split only); gold-facts test |
| FIRAC-APPEALS (supreme_court) | mborcin/firac-appeals | CC-BY-4.0 | 36,055 binary-outcome rows | Facts model; temporal test (1,356 cases from 2024-07); search corpus |

**De-duplication (after the independent review).** Text is compared after removing everything but letters and digits, and training rows are also dropped when their first or last 400 normalised characters, or their normalised case name, match a tuning or test case. Result: 178 PredEx training rows removed (48 before the fix), 0 remaining overlaps; 125 test cases had such a copy in v1's training data and form the excluded part of the "clean" test subset.

# 7. Key decisions
| Decision | Chosen | Rejected alternative | Why |
|---|---|---|---|
| Full-judgment model | InLegalBERT chunk encoder with attention pooling | RoBERTa-large last-512 | Hierarchical reading +6 F1 on ILDC; RoBERTa-large about 3x slower on CPU |
| Facts data | FIRAC-APPEALS + de-duplicated NyayaFacts | NyayaFacts as released | train_multi.csv contains every test row |
| Duplicate check | Normalised text, opening, ending and name | Hash of the first 2,000 characters | The review found 75 whitespace-variant copies the old hash missed |
| Where the artifacts live | Separate public HF model repo, downloaded at start-up | Delete v1's files from the Space | Space storage cap 1 GB; keeps v1 files for rollback (owner's choice, 2026-12-21) |
| Explanation wording | "Appeal accepted / rejected" only; side claims removed | Letting the LLM say who wins | In live tests the LLM misread who the appellant was |

# 8. Deployment
| Environment | URL | Hosting | Owner account (key name) | Status |
|---|---|---|---|---|
| Live | https://huggingface.co/spaces/abhishek-1-gglacc/exante | HF Space, Gradio, zero-a10g | abhishek-1-gglacc (HUGGINGFACE_FULL_ACCESS_API_KEY_1) | v2.0.0 running, verified 2026-12-21 |
| Artifacts | https://huggingface.co/abhishek-1-gglacc/exante-v2-artifacts | HF model repo, public | abhishek-1-gglacc | revision 1e22f24 |
| Source | https://github.com/abhishekji1/exante | GitHub, private | abhishekji1 | CI tests green |
| Training | https://www.kaggle.com/code/kabhishekk1/exante-v2-training | Kaggle, private | kabhishekk1 | version 2 complete |

# 9. Risks and limitations
| Risk | Effect | Mitigation |
|---|---|---|
| A full judgment contains the court's reasoning | Full-text scores overstate a true forecast | Facts-only scores reported beside them: 0.794 vs 0.595 macro F1 on the same 2,288 cases |
| FIRAC facts and labels are machine-generated | Silver labels; some facts may hint at the outcome | Also tested on expert NyayaFacts facts, where the facts model (0.595) is slightly below TF-IDF (0.612) |
| LLM explanations can misstate details | Wrong side or provision named | Side claims removed, unknown provisions flagged, citations checked; the prediction does not depend on the LLM |
| Groq free tier: 100 requests a day per model | Explanations stop after about 100 predictions a day | Predictions, cases and laws keep working; add OpenAI credit or another provider |
| Space restarts or sleeps after 48 h | The first visitor waits for the restart: the 742 MB download took about 4 s (206 MB/s) and the model load 14.9 s; the full wake-up was not timed | Artifacts pinned to one revision; status shows load time |

# 10. Version history
| Version | Date | Change |
|---|---|---|
| 2.0.0-draft | 2026-12-21 | v2 plan approved |
| 2.0.0 | 2026-12-21 | Built, retrained on de-duplicated data after the independent review, deployed to the Space |

# 11. Sources
- Malik et al., ILDC for CJPE, ACL 2021: https://aclanthology.org/2021.acl-long.313.pdf
- Nigam et al., PredEx, Findings of ACL 2024: https://arxiv.org/abs/2406.04136
- Borcin and Jose, FIRAC-APPEALS, NLLP 2026: https://aclanthology.org/2026.nllp-1.36/
- Nigam et al., TathyaNyaya and FactLegalLlama (local PDF in Base Papers)
- Benedetto et al., AI and Law 33 (2025): https://doi.org/10.1007/s10506-024-09397-8
- Paul et al., InLegalBERT, ICAIL 2023: https://huggingface.co/law-ai/InLegalBERT
- Cormack et al., Reciprocal rank fusion, SIGIR 2009
- Hugging Face ZeroGPU documentation (torch 2.8.0 to 2.13.0 supported, checked 2026-12-21): https://huggingface.co/docs/hub/spaces-zerogpu
