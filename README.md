# ExAnte

Estimates whether an appeal before the Supreme Court of India will be accepted, from the judgment or from the facts in plain words. It shows the five most similar decided cases and the laws they cite.

[![Live demo](https://img.shields.io/badge/live%20demo-open-2ea44f)](https://huggingface.co/spaces/abhishek-1-gglacc/exante)
[![CI](https://github.com/abhishekji1/exante/actions/workflows/ci.yml/badge.svg)](https://github.com/abhishekji1/exante/actions/workflows/ci.yml)
[![Live check](https://github.com/abhishekji1/exante/actions/workflows/live-check.yml/badge.svg)](https://github.com/abhishekji1/exante/actions/workflows/live-check.yml)

<p align="center">
  <a href="https://huggingface.co/spaces/abhishek-1-gglacc/exante"><img src="docs/media/demo.gif" width="900" alt="Describe a dismissal case in plain words, press Predict, and get the outcome, a checked explanation and the five most similar decided cases"></a>
</p>
<p align="center">
  <a href="https://github.com/abhishekji1/exante/releases/download/v2.0.0/demo.mp4"><b>▶ Watch the full 69-second demo</b></a>
  · recorded from the live app on 2026-12-21 (version 2.0.0)
</p>

## Try it

| | |
|---|---|
| **Live app** | https://huggingface.co/spaces/abhishek-1-gglacc/exante. It's a free Hugging Face Space: after 48 hours without visitors it sleeps, and the first visit takes about a minute to wake it. A prediction takes about 3 seconds. |
| **Login** | None needed |

> Academic project, not legal advice. Full judgments contain the court's reasoning, so scores on them run higher than a real forecast from facts.

## What it does

- **Predict an outcome:** paste a judgment, or describe the situation in your own words. You get "appeal likely accepted", "likely rejected" or "too close to call", with a calibrated confidence and how often the model was right at that confidence on test cases.
- **Two models, one honest:** a judgment is read by a full-text model. A description is first rewritten as neutral facts and read by a facts-only model, which never learned from the judges' reasoning.
- **Similar cases and laws:** the five closest of 46,578 decided cases (1950 to 2026) and the Acts, Sections and Articles they cite. The pasted case itself is never returned.
- **Checked explanation:** an AI explanation built only from those cases. Code removes case IDs that weren't retrieved and claims about who wins, and flags Sections the cases don't cite.
- **Case lookup and dashboard:** search any case by name or ID, and explore decisions by decade, Act and case type.
- **Metrics & Status:** every model on every test set, the significance test against v1, and live status, including which AI model answered.

## Quick start

Windows (PowerShell):

```powershell
git clone https://github.com/abhishekji1/exante.git
cd exante
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:ARTIFACTS_REPO = "abhishek-1-gglacc/exante-v2-artifacts"
python gradio_app.py        # then open http://127.0.0.1:7860
```

macOS or Linux:

```bash
git clone https://github.com/abhishekji1/exante.git && cd exante
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
ARTIFACTS_REPO=abhishek-1-gglacc/exante-v2-artifacts python gradio_app.py   # then open http://127.0.0.1:7860
```

The first start downloads the 808 MB of models and indexes from the public model repo. Keys it reads (names only; put the values in `.env`, never in Git): `LLM_1_Groq_API_KEY`, `LLM_2_OpenAI_API_KEY`. Without them predictions, similar cases and laws still work, but descriptions are used as typed and there is no explanation.

## How it works

```mermaid
flowchart LR
  U[Browser] --> G[gradio_app.py]
  G --> C{judgment or description?}
  C -->|judgment| F[Full-judgment InLegalBERT<br/>opening + last 3 chunks]
  C -->|description| R[LLM rewrite to facts] --> X[Facts-only InLegalBERT]
  F --> S[Hybrid search<br/>BGE-small + BM25 + RRF<br/>46,578 cases]
  X --> S
  S --> E[LLM explanation<br/>Groq gpt-oss-120b, then 20b, then OpenAI]
  E --> K[Post-checks: case IDs, side claims, provisions]
  K --> G
  A[(HF model repo<br/>exante-v2-artifacts)] -.downloaded at start-up.-> G
```

The app works out whether you pasted a judgment or described a situation, and sends the text to the matching InLegalBERT model. Temperature scaling calibrates its probability, and the 20% least confident cases become "too close to call". Hybrid search then finds similar cases and their laws, and an LLM writes an explanation from those alone, which code checks before it is shown.

## Results

Test cases the models never trained on (macro F1):

| Test set | v2 | Comparison |
|---|---|---|
| PredEx test, full judgments (2,795) | **0.783** | v1 0.762; McNemar p = 0.005 |
| PredEx clean subset (2,670, no copy in v1's training data) | **0.782** | v1 0.760; p = 0.003 |
| FIRAC-APPEALS facts, decided July 2024 to 2026 (1,356) | **0.717** (facts model) | TF-IDF 0.615, always "accepted" 0.428, v1 0.483 |
| NyayaFacts expert facts (2,288) | 0.595 (facts model) | TF-IDF 0.612 |

On the same 2,288 cases, the full model reading the judgment gets 0.794 and the facts model 0.595. That gap is how much the judges' reasoning gives away.

## Example

Captured from the live app on 2026-12-21 (sample S2 in the [User Manual](Documentations/03_ExAnte_User_Manual_and_Sample_Tests.pdf)):

| Input | Output |
|---|---|
| "My employer, a state electricity board, dismissed me after 12 years of service without holding any inquiry, saying my post was abolished. The High Court dismissed my writ petition. I want reinstatement with back wages." (Auto-detect) | **Appeal likely accepted.** Confidence 89%; similar decided cases accepted: 4 of 5. "On FIRAC 2024-26 test facts …, this model was right 88% of the time when its confidence was 80% to 90% (356 cases)." Answered in 2.5 s. |

## Tech stack

| Part | Choice | Why |
|---|---|---|
| Outcome models | `law-ai/InLegalBERT`, fine-tuned, chunked with attention pooling | Pre-trained on Indian legal text; about 3 s per prediction on CPU |
| Search | `BAAI/bge-small-en-v1.5` + BM25, reciprocal rank fusion | Meaning and exact names (Sections, parties) together |
| LLM | Groq `openai/gpt-oss-120b`, then `openai/gpt-oss-20b`, then OpenAI `gpt-4.1-mini` | Free tier, fast (0.47 s p50); used only to rewrite and explain, never for the verdict |
| Front-end | Gradio 6.34 | Tabs, charts and an API in one Python app |
| Training | Kaggle, 2x Tesla T4, 69 minutes | Free GPU |
| Hosting | Hugging Face Space (ZeroGPU hardware, models on CPU) plus a model repo for artifacts | Free; the Space has a 1 GB cap, so artifacts live in the model repo |

## Tests and quality

41 offline tests (`python -m pytest -q tests`), run by CI on every push. On the live app a judgment prediction takes 3.1 s at p50, and a description 2.5 s. Locally the app served 50 concurrent users at 78.7 requests a second with no errors.

## Documentation

- [Project Blueprint](Documentations/01_ExAnte_Project_Blueprint.pdf): design, models and why they were chosen
- [Resources and Quotas](Documentations/02_ExAnte_Resources_and_Quotas.pdf): services used, limits and costs
- [User Manual and Sample Tests](Documentations/03_ExAnte_User_Manual_and_Sample_Tests.pdf)
- [Performance Metrics](Documentations/04_ExAnte_Performance_Metrics.pdf)
- [Project Failure Report](Documentations/00_ExAnte_Project_Failure_Report.pdf): the two open items
- Developer documentation: [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md) (Word copy in `docs/`)

## Project layout

```
app/                 core service, models, search, LLM router, rate limits, dashboard
gradio_app.py        the web app (five tabs)
training/            dataset builder, Kaggle trainer, passage fingerprints
tests/               offline tests (no model files, no network)
scripts/             Space deploy, docs builders, sample capture, measurements, demo recorder
deploy/hf/README.md  Hugging Face Space card
docs/                developer documentation, PDF sources, demo media
Documentations/      the PDF pack
```

## Deployment and costs

Everything runs on free tiers: the Hugging Face Space and model repo, Groq's free API tier (100 requests a day per model, the tightest limit), Kaggle for training and GitHub Actions. Code is deployed with `python scripts/deploy_space.py`. The CI deploy job takes over once the `HF_TOKEN` secret and the `HF_SPACE` variable are set. Nothing bills. To pause the Space, use its Settings page or `HfApi().pause_space("abhishek-1-gglacc/exante")`.

## License

All rights reserved (private project). Data: PredEx and NyayaFacts (Apache-2.0), FIRAC-APPEALS (CC-BY-4.0).
