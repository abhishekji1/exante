---
doc: Resources and Quotas
order: 2
title: ExAnte
subtitle: Every service, model, tool and account the project uses, and its limits
version: 2.0.0
date: 2026-12-21
author: K Abhishek
status: partial
---

# 1. At a glance
ExAnte runs entirely on free tiers: a Hugging Face ZeroGPU Space for the website, a public Hugging Face model repo for the 808 MB of trained files, Groq for the AI text, Kaggle for training and GitHub for the source and tests. Nothing in this project is billed. The tightest limit is Groq's free tier: 100 AI requests a day per model, which is about 100 predictions a day with an explanation. The OpenAI fallback currently has no credit.

> [!LAYMAN]
> Think of it as a shop run on borrowed rooms: the website, the storeroom and the workshop are all lent free by different companies, each with its own house rules. The rule that bites first is the AI helper's: it writes about a hundred notes a day, after which the shop still gives verdicts but without the written note.

# 2. Component map
| Component | Service | Account or key name |
|---|---|---|
| Website and model service | Hugging Face Space abhishek-1-gglacc/exante (Gradio, zero-a10g) | abhishek-1-gglacc (HUGGINGFACE_FULL_ACCESS_API_KEY_1) |
| Trained models, index, data | Hugging Face model repo abhishek-1-gglacc/exante-v2-artifacts | abhishek-1-gglacc |
| Rewrite and explanation | Groq (gpt-oss-120b, gpt-oss-20b), then OpenAI (gpt-4.1-mini) | Space secrets LLM_1_Groq_API_KEY, LLM_2_OpenAI_API_KEY |
| Training | Kaggle dataset kabhishekk1/exante-v2-prepared, notebook kabhishekk1/exante-v2-training | kabhishekk1 (Kaggle CLI, OAuth) |
| Source code and CI | GitHub abhishekji1/exante (private), GitHub Actions | abhishekji1 (gh CLI) |
| Base models | law-ai/InLegalBERT, BAAI/bge-small-en-v1.5 (Hugging Face Hub, public) | none |
| Datasets | PredEx, NyayaFacts, FIRAC-APPEALS (Hugging Face Hub, public) | none |

# 3. Limits and quotas
Every figure below was read on 2026-12-21 from the source named in its row.

| Resource | Plan | Limit | Resets | When reached, the app... | Current use | Source |
|---|---|---|---|---|---|---|
| Groq gpt-oss-120b | Free | 100 requests a day, 8,000 tokens a minute | daily (13 h 41 min left at the check) | moves to gpt-oss-20b | 57 of 100 used | x-ratelimit-* headers of a live call |
| Groq gpt-oss-20b | Free | 100 requests a day, 8,000 tokens a minute | daily (5 h 2 min left) | moves to OpenAI | 21 of 100 used | x-ratelimit-* headers of a live call |
| OpenAI gpt-4.1-mini | Pay as you go | **no credit left** (HTTP 429, insufficient_quota) | when credit is added | skips it; the explanation is left out | 0 calls succeed | live call, error code credit_balance_exhausted |
| App's own LLM budget | Set in the app | 400 calls a UTC day (LLM_CALLS_PER_DAY); up to 2 per prediction | 00:00 UTC | answers without the rewrite and explanation | shown on the Metrics & Status tab | app/core.py |
| App rate limits | Set in the app | 40 predictions an hour per visitor; 30 a minute for all visitors together | rolling window | returns "Rate limit" with the wait time | in memory | app/core.py |
| HF Space storage | Free | 1 GB per Space | none | upload refused (HTTP 403) | 814 MB (v1 files kept for rollback) | upload error message; space_info used_storage |
| HF Space hardware | Free ZeroGPU (zero-a10g) | sleeps after 172,800 s (48 h) without visitors | next visit | wakes on the next visit | RUNNING | Space runtime API (gcTimeout) |
| HF model repo storage | Free, public | public repos: unverified (no limit was hit) | none | upload refused | 790 MB | model_info used_storage |
| Kaggle GPU | Free | weekly GPU quota: unverified (the CLI does not report it) | weekly | training waits | two runs of about 70 min on 2x T4 | kaggle kernels status |
| GitHub Actions | Free, private repo | included minutes for private repos: unverified (billing endpoint not readable with this token) | monthly | CI waits | about 2 min per push | gh run list |

# 4. Keys and secrets (names only)
| Name | Where it is stored | Used for |
|---|---|---|
| LLM_1_Groq_API_KEY | HF Space secret; owner's key file | Groq calls from the Space |
| LLM_2_OpenAI_API_KEY | HF Space secret; owner's key file | OpenAI fallback (no credit) |
| HUGGINGFACE_FULL_ACCESS_API_KEY_1 | owner's key file; cached `hf auth` login | Uploading the Space and the artifacts repo |
| HF_TOKEN | GitHub secret: **not set yet** | CI deploy job (waiting for the owner's approval) |
| ARTIFACTS_REPO, ARTIFACTS_REVISION | HF Space variables (not secret) | Which artifacts the Space downloads at start-up |

# 5. Costs
No paid service is used. Groq and the Hugging Face resources are free tiers; Kaggle and GitHub Actions use their free allowances. Adding OpenAI credit is optional and pay-as-you-go.

# 6. Stop and tear-down commands
Run in Git Bash or PowerShell from the project folder, signed in as the owning account.

| What | Stop or remove |
|---|---|
| Pause the Space | `python -c "from huggingface_hub import HfApi; HfApi().pause_space('abhishek-1-gglacc/exante')"` (restart with `restart_space`) |
| Roll the Space back to v1 | restore v1's `README.md` and `requirements.txt` from Space commit `e4cf71e` (the card then points at v1's `app.py`, and v1's files in `final/` are still there): `python -c "from huggingface_hub import HfApi, hf_hub_download as d; [HfApi().upload_file(path_or_fileobj=d('abhishek-1-gglacc/exante', f, repo_type='space', revision='e4cf71e'), path_in_repo=f, repo_id='abhishek-1-gglacc/exante', repo_type='space') for f in ('README.md', 'requirements.txt')]"` |
| Delete the artifacts repo | `hf repos delete abhishek-1-gglacc/exante-v2-artifacts` (irreversible; the v2 Space then fails to start) |
| Delete the Kaggle dataset and notebook | from the Kaggle web pages (Settings, Delete); both are private |
| Stop CI | `gh workflow disable CI -R abhishekji1/exante` |
| Local app | Ctrl+C in its terminal |
