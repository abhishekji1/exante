---
title: ExAnte
subtitle: Indian Supreme Court judgment analytics and leakage-aware outcome prediction (developer documentation)
version: 2.0.0
date: 2026-12-21
author: K Abhishek
---

# 1. Overview
ExAnte predicts whether an appeal before the Supreme Court of India is likely to be accepted, from a pasted judgment or from the facts in a user's own words, shows the five most similar decided cases and the laws they cite, writes a short checked AI explanation, and offers a dashboard of 46,578 decisions (1950 to 2026). Version 2 replaces the v1 capstone model with a chunked full-judgment model and a separate facts-only model, both evaluated on de-duplicated test sets. Status: live at https://huggingface.co/spaces/abhishek-1-gglacc/exante (verified 2026-12-21); the CI deploy job is not yet enabled (section 13).

# 2. Version history
| Version | Date | Change | Sections updated |
|---|---|---|---|
| 1.0.0 | 2026-12-07 | v1 capstone app (InLegalBERT last-512, PredEx only) deployed to the Space | All |
| 2.0.0 | 2026-12-21 | v2: chunked full-judgment model, facts-only model, de-duplicated data, hybrid search over 46,578 cases, checked explanations, Metrics & Status tab; artifacts moved to a model repo | All |

# 3. Requirements and scope
Request (2026-12-21): improve and re-host ExAnte after reviewing the literature and better alternatives, put the metrics in the last tab, use a better dataset if needed, and rework the project on the base idea if better. Acceptance criteria and their results:

| ID | Criterion | Result |
|---|---|---|
| A1 | v2 full-judgment macro F1 at least v1's on the same PredEx test cases | Met: 0.783 vs 0.762 (McNemar p = 0.005); clean subset 0.782 vs 0.760 (p = 0.003) |
| A2 | Facts model beats majority and TF-IDF baselines on FIRAC 2024-26 | Met: 0.717 vs 0.615 and 0.428 |
| A3 | No training case in any test set | Met after the review fix (normalised text, opening, ending, name) |
| A4 | Prediction p50 under 5 s on the Space | Met: 3.1 s (judgment), 2.5 s (description) |
| A5 | Last tab shows comparison, published results and live status | Met |
| A6 | LLM only through the router; router tests pass | Met (41 tests pass) |
| A7 | Live Space answers; CI green on a real push | Partly met: live and CI tests verified; CI deploy waits for the HF_TOKEN secret |

Not in scope: legal advice, other courts, regional languages, LLM fine-tuning.

# 4. Architecture
![Architecture](images/architecture.png)

A request goes through `gradio_app.py` to `app/core.py`. The core decides the track (judgment or facts), runs the matching InLegalBERT model on CPU, calibrates the probability, finds similar cases (BGE-small vectors + BM25, reciprocal rank fusion, the pasted case excluded by opening match and passage fingerprints), collects their laws, and asks the LLM router for the rewrite (facts track) and the explanation. The explanation is post-checked: citations to cases not retrieved are replaced, sentences claiming which side wins are removed, and provisions not in the retrieved laws or the input are flagged. All artifacts are loaded once at start-up from `ARTIFACTS_DIR`, downloaded from the model repo `ARTIFACTS_REPO` at revision `ARTIFACTS_REVISION` when missing.

## 4.1 Key decisions
| Decision | Chosen | Rejected alternative | Why |
|---|---|---|---|
| Full-judgment model | InLegalBERT, opening + last 3 chunks, attention pooling | last-512 truncation (v1), RoBERTa-large | +6 F1 for hierarchical reading on ILDC; RoBERTa-large 3x slower on CPU |
| Facts model data | FIRAC-APPEALS + de-duplicated NyayaFacts | NyayaFacts as released | its train file contains every test row |
| Duplicate check | normalised text, first and last 400 normalised characters, normalised name | hash of the first 2,000 characters | missed 75 whitespace-variant copies (independent review) |
| Artifact storage | public HF model repo, downloaded at start-up | inside the Space | Space storage cap 1 GB, v1 files kept for rollback |
| Client IP for rate limits | right-most public X-Forwarded-For hop | first hop | the first hop is client-controlled |

# 5. Tech stack
| Layer | Technology | Version |
|---|---|---|
| UI | Gradio, Plotly | 6.34 (Space card sdk_version), Plotly 7 |
| Models | PyTorch, Transformers, safetensors | torch 2.11.0 (ZeroGPU-supported), transformers 5.27.1 at serving (trained with 5.20.2) |
| Classical ML | scikit-learn, SciPy | scikit-learn 1.6.1 (must match the pickled baselines and BM25 vectoriser) |
| Data | pandas, pyarrow | pandas 3.x locally, 2.3.3 on Kaggle |
| Base models | law-ai/InLegalBERT, BAAI/bge-small-en-v1.5 | Hub revisions of 2026-12-21 |
| LLM | Groq openai/gpt-oss-120b and gpt-oss-20b, OpenAI gpt-4.1-mini | via app/llm_router.py |
| Hosting | Hugging Face Space (Gradio SDK, zero-a10g), Python 3.12 | |
| Training | Kaggle notebook, 2x Tesla T4, Python 3.13 | |
| CI | GitHub Actions (checkout v7, setup-python v7) | |

# 6. Project structure
| Path | What it is |
|---|---|
| `gradio_app.py` | The website: tabs, formatting, launch |
| `app/core.py` | Model service: loading, predict, similar cases, laws, LLM calls, search, case lookup, status |
| `app/exante_model.py` | Chunked classifier shared by training and serving (chunking, collate, save, load) |
| `app/dashboard.py` | Dashboard figures and takeaways, all computed from the artifacts |
| `app/text_utils.py` | Pure helpers: judgment detection, fusion, citation and provision checks, side-claim removal, fingerprints |
| `app/guard.py` | Rate limiter, daily LLM budget, client IP |
| `app/llm_router.py` | Ordered LLM fallback with cooldowns |
| `app/published.json` | Published results shown for context |
| `training/build_data.py` | Builds `prepared/` from PredEx, NyayaFacts, FIRAC and the v1 Space files; leak checks |
| `training/train_kaggle.py` | Kaggle training, baselines, index, metrics |
| `training/build_fingerprints.py` | Passage fingerprints of the PredEx judgments into `<artifacts>/index/shingles.npz` |
| `scripts/` | deploy_space.py, capture_samples.py, measure_performance.py, measure_predict.py, build_docx.py, build_pdf.py, build_description.py |
| `tests/` | Offline tests (no model files, no network) |
| `deploy/hf/README.md` | The Space card (front matter) |
| `.omni/` | Ledger tool, handoff notes, Kaggle kernel metadata (outputs are gitignored) |

# 7. Setup and running locally
In Git Bash from the project folder `ExAnte/exante`:

```
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('abhishek-1-gglacc/exante-v2-artifacts', revision='1e22f24f383e4ddb1c6e4b7cace9e677358b7e2d', local_dir='artifacts')"
.venv/Scripts/python.exe gradio_app.py
```

Open http://127.0.0.1:7860. Without LLM keys in the environment the app still predicts and searches; the rewrite and explanation are skipped with a note. Tests: `.venv/Scripts/python.exe -m pytest -q tests`. Documentation tools need `pip install python-docx reportlab matplotlib`.

To rebuild the data and retrain: `python training/build_data.py` (writes `prepared/`, fails on any leak), upload `prepared/` to the Kaggle dataset `kabhishekk1/exante-v2-prepared` (flattened: `v1/x` as `v1__x`, `code/exante_model.py` at the top), push `.omni/kaggle/kernel` with `kaggle kernels push --accelerator NvidiaTeslaT4`, download the output, run `python training/build_fingerprints.py <out>`, and upload `<out>` to the artifacts repo.

# 8. Configuration and environment variables
| Variable | Purpose | Required | Where it is stored when deployed |
|---|---|---|---|
| `LLM_1_Groq_API_KEY` | Groq key, priority 1 | for AI text | Space secret |
| `LLM_2_OpenAI_API_KEY` | OpenAI key, priority 2 | optional | Space secret |
| `ARTIFACTS_REPO` | Model repo to download the artifacts from | on the Space | Space variable |
| `ARTIFACTS_REVISION` | Pinned revision of that repo | recommended | Space variable |
| `ARTIFACTS_DIR` | Local artifacts folder (default `./artifacts`) | no | - |
| `PREDICT_PER_HOUR` | Predictions per visitor per hour (default 40) | no | - |
| `PREDICT_PER_MINUTE_ALL` | Predictions per minute for all visitors (default 30) | no | - |
| `LLM_CALLS_PER_DAY` | App-side daily LLM budget (default 400) | no | - |
| `TORCH_THREADS` | CPU threads for torch (default min(4, CPUs)) | no | - |
| `HOST`, `PORT` | Bind address; on a Space it binds 0.0.0.0:7860 automatically | no | - |

# 9. LLM providers and fallback
| Priority | Provider | Models (in order) | Limit behaviour |
|---|---|---|---|
| 1 | Groq | openai/gpt-oss-120b, openai/gpt-oss-20b | free tier: 100 requests a day per model; on 429 the router cools the model down and moves on |
| 2 | OpenAI | gpt-4.1-mini | currently no credit (429 insufficient_quota): skipped |

The router is only called from `app/core.py` (`ask_llm`). When every entry fails, predictions continue without the rewrite and the explanation, and the user sees a note. The status badge and the Metrics & Status tab show the answering model.

# 10. API reference
The Space exposes the Gradio API (Python: `gradio_client.Client("abhishek-1-gglacc/exante")`).

| API name | Purpose | Inputs | Outputs |
|---|---|---|---|
| `/predict` | Predict an outcome | text (80 to 200,000 characters); mode: "Auto-detect", "Pasted judgment" or "Facts or my situation" | result Markdown, laws Markdown, similar cases Markdown |
| `/search` | Find cases | name fragment or case ID | dropdown update with up to 20 matches, message |
| `/case` | Open a case (from the dropdown in the same session) | choice string | case Markdown |
| `/overview`, `/laws` | Dashboard pages | decades, case types, sources (lists; empty = all) | cards HTML, figures, takeaways |
| `/models_page` | Model performance page | test set, model | cards, figures |
| `/status_view` | Live status | none | cards HTML, LLM priority table |

# 11. Data and models
- **Data:** PredEx (Apache-2.0) 14,785 cases on v1's split (10,613 train after removing 178 copies, 1,199 tuning, 2,795 test); NyayaFacts expert facts (Apache-2.0) for 12,080 of them; FIRAC-APPEALS supreme_court (CC-BY-4.0) 36,055 binary-outcome rows, with July 2024 to 2026 as the temporal test. Corpus for search and the dashboard: 46,578 cases. Audit in `artifacts/data/audit.json`.
- **Models:** full-judgment model (InLegalBERT, max 4 chunks, 3 epochs, lr 2e-5, temperature 1.67, abstains below confidence 0.666); facts model (InLegalBERT, max 2 chunks, 3 epochs, temperature 1.84, abstains below 0.584); TF-IDF + logistic regression baselines; BGE-small embeddings and BM25 for search.
- **Test results (macro F1):** PredEx test 0.783 (v1 0.762), clean 0.782 (v1 0.760); FIRAC 2024-26 0.717 (TF-IDF 0.615); NyayaFacts gold 0.595 (TF-IDF 0.612). Leakage gap on the same 2,288 cases: 0.794 full judgment vs 0.595 facts only.

# 12. Testing
| Suite | What it covers | Result (date) | Mocked or live |
|---|---|---|---|
| `tests/test_offline.py` | chunking, data helpers, de-duplication keys, laws, metrics, dashboard logic, client IP, budget, provision and side-claim checks | pass (2026-12-21) | offline, no model files |
| `tests/test_llm_router.py` | priority order, fallback, cooldowns, status | pass (2026-12-21) | mocked HTTP |
| GitHub Actions CI | both suites on Python 3.12 | green, run 50708680929 | offline |
| Independent review | code, data leakage, HTTP behaviour (15 live calls) | 2 critical and 5 major findings, all fixed and re-checked | local app |
| Sample capture | 8 cases (every feature, an edge case, an error case) | 8 of 8 pass locally and live | live HTTP |
| Serving vs training | 15 test judgments and 15 FIRAC facts | max probability difference 0.0004 | local |

# 13. Deployment and CI/CD
- **Space:** `python scripts/deploy_space.py --space abhishek-1-gglacc/exante --wait` uploads the allow-listed code (`app/*.py`, `app/*.json`, `gradio_app.py`, `requirements.txt`, and `deploy/hf/README.md` as the card). Secrets: add `--secrets-from <key file> --secret-keys "LLM_1_Groq_API_KEY,LLM_2_OpenAI_API_KEY"`.
- **Artifacts:** upload a new training output to `abhishek-1-gglacc/exante-v2-artifacts` and set the Space variable `ARTIFACTS_REVISION` to the new commit.
- **CI:** `.github/workflows/ci.yml` runs the tests on every push and pull request. Its `deploy-hf` job runs on pushes to main once the repository secret `HF_TOKEN` (a write token for the Space) and variable `HF_SPACE` are set; until then it is skipped.

# 14. Access
| What | Link | Status |
|---|---|---|
| Live app | https://huggingface.co/spaces/abhishek-1-gglacc/exante | public, running |
| Artifacts | https://huggingface.co/abhishek-1-gglacc/exante-v2-artifacts | public |
| Source | https://github.com/abhishekji1/exante | private |
| Training notebook | https://www.kaggle.com/code/kabhishekk1/exante-v2-training | private |
| Logins | none | the app has no accounts |

# 15. Operations: stop, restart, tear down
- Pause or restart the Space: `HfApi().pause_space("abhishek-1-gglacc/exante")` / `restart_space(...)`.
- Roll back to v1: restore `README.md` and `requirements.txt` from Space commit `e4cf71e` (v1 files in `final/` are kept).
- Delete the artifacts repo: `hf repos delete abhishek-1-gglacc/exante-v2-artifacts` (the v2 Space then cannot start).
- Disable CI: `gh workflow disable CI -R abhishekji1/exante`.

# 16. Known limitations and next steps
- Full-judgment scores include the court's reasoning; the facts-only scores are the honest forecast.
- FIRAC facts and labels are machine-generated; on expert facts the facts model is slightly below TF-IDF.
- The LLM can misstate details; the post-checks catch case citations, side claims and unknown provisions, not every error.
- About 100 explained predictions a day on Groq's free tier; OpenAI fallback needs credit.
- Next: enable the CI deploy job; add a third LLM provider; train the full model 1 to 2 more epochs (its tuning score was still rising); weight NyayaFacts rows more in the facts model.
