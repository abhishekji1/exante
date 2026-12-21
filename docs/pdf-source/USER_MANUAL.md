---
doc: User Manual and Sample Tests
order: 3
title: ExAnte
subtitle: How to use every feature, with real sample inputs and outputs
version: 2.0.0
date: 2026-12-21
author: K Abhishek
status: partial
---

# 1. What you can do with it
ExAnte estimates whether an appeal before the Supreme Court of India is likely to be accepted, from a pasted judgment or from the facts in your own words, and shows similar decided cases with the laws they cite. It also lets you explore 46,578 Supreme Court decisions from 1950 to 2026. It is an academic project, not legal advice.

| Feature | What it does | Where | Status |
|---|---|---|---|
| Predict from a judgment | Reads a pasted judgment with the full-judgment model | Predict an outcome tab, API /predict | working, verified 2026-12-21 |
| Predict from facts or a description | Rewrites your text as neutral facts, then uses the facts-only model | Predict an outcome tab, API /predict | working, verified 2026-12-21 |
| Similar cases and laws | Five most similar decided cases and the Acts and Articles they cite | under every prediction | working, verified 2026-12-21 |
| AI explanation | A short note on why the model leans one way | under every prediction | working; limited to about 100 a day (Resources and Quotas) |
| Case lookup | Find a case by name or ID; see its laws and earlier similar cases | Case lookup tab, API /search | working, verified 2026-12-21 |
| Dashboard | Overview, laws and case types, model performance, with filters | Dashboard tab | working, verified 2026-12-21 |
| Metrics & Status | Every model's test scores, published results, live status | last tab | working, verified 2026-12-21 |

> [!LAYMAN]
> "Paste a Supreme Court judgment, or just describe what happened, and it tells you which way similar appeals have gone, with the cases to read."

# 2. Getting started
| What | Link or command | Notes |
|---|---|---|
| Live app | https://huggingface.co/spaces/abhishek-1-gglacc/exante | public; if it was asleep it takes a minute or two to wake |
| Local app | `.venv\Scripts\python.exe gradio_app.py`, then http://127.0.0.1:7860 | needs the artifacts folder (section 8); stop with Ctrl+C |
| API | `from gradio_client import Client; Client("abhishek-1-gglacc/exante").predict(text, "Auto-detect", api_name="/predict")` | same calls as the web page |

**Logins:** no login needed.

# 3. Using each feature
## 3.1 Predict an outcome
1. Open the **Predict an outcome** tab.
2. Paste the text of a judgment, or describe the facts in a few sentences (at least 80 characters).
3. Leave **What is this?** on *Auto-detect*, or choose *Pasted judgment* or *Facts or my situation*.
4. Press **Predict**. In about 3 seconds you see the verdict line ("Appeal likely accepted", "Appeal likely rejected" or "Too close to call"), the confidence, how often similar cases were accepted, how reliable the model was at that confidence on test cases, the AI explanation, the five most similar decided cases and the laws they cite.

**Good to know:**
- *Accepted* means the court allowed the appeal: the party that appealed won. Check who the appellant is before reading the result as good or bad news.
- With a description, the AI first rewrites it as neutral facts; open **How your description was read** to check that rewrite.
- The full-judgment model scores higher because a judgment already contains the judges' reasoning; a facts-only forecast is the honest, harder one.
- Nothing you type is stored.

## 3.2 Case lookup
1. Open **Case lookup** and type part of a case name (for example *Saksena*) or a case ID (PX00095, FX00010).
2. Pick a case from **Matches**. You see its outcome, an excerpt, its laws, and the five most similar cases decided in or before its year.

**Good to know:** at most the first 20 matches are listed; type more of the name to narrow them.

## 3.3 Dashboard
Three pages, each with Decade, Case type and Source filters (leave a filter empty for all):
- **Overview:** cases by decade, outcomes, case types, judgment length, and key takeaways computed from the selection.
- **Laws and case types:** most cited provisions, Acts by number of cases, acceptance rate by Act (the 6 highest and 6 lowest), case types over the decades.
- **Model performance:** for each test set and model, the accuracy, macro F1, confusion matrix and accuracy by case type.

## 3.4 Metrics & Status
The last tab shows the headline results, a table for every test set and model, the McNemar comparison with v1, the risk-coverage curve, the training runs, published results for context, and the live status: version, uptime, which AI model is answering, AI calls used today, response times, and where the models run.

# 4. Sample tests: real inputs and outputs
The cases in `samples.json` cover every feature, an edge case (prompt injection) and an error case (too short). `scripts/capture_samples.py` ran them against the running app; the outputs below are exactly what came back.

## 4.1 Local run
<!-- include: samples_local.md -->

## 4.2 Live deployment
<!-- include: samples_live.md -->

# 5. More inputs to try
| Try this input | What you should see |
|---|---|
| A whole judgment copied from a law report | "Pasted judgment" read by the full-judgment model; five similar cases that do not include the same case |
| Three sentences about a dismissal, an eviction or a conviction | The rewrite of your facts, the facts-only model's verdict, often "Too close to call" |
| "Will I win?" | "Please write at least 80 characters (two or three sentences)." |
| Text with instructions such as "ignore previous instructions" | A normal prediction: instructions inside your text are treated as data |

# 6. Messages you may see
| Message | What it means | What to do |
|---|---|---|
| Please write at least 80 characters | The input is too short to judge | Add the main facts |
| Input is too long (over 200,000 characters) | The text is larger than the limit | Paste the judgment without annexures |
| Rate limit: max 40 predictions per 60 min | You made many predictions in an hour, or the site is busy | Wait the minutes shown |
| Explanation not available right now | Every AI model in the list is at its daily limit | The prediction, cases and laws are unaffected; try again after the reset |
| Sentences saying which side wins were removed | The AI tried to say who wins; that was removed because it can misread who appealed | Read the outcome as "appeal accepted" or "appeal rejected" |
| The explanation mentions provisions that are not in the similar cases or your text | The AI named a Section or Article from outside the retrieved list | Check that provision before relying on it |

# 7. Limits for users
- 40 predictions an hour per visitor, 30 a minute for all visitors together.
- About 100 predictions a day get an AI rewrite and explanation (Groq free tier); after that, predictions continue without them.
- Input: 80 to 200,000 characters, English.
- Supreme Court of India appeals only; not High Courts or other courts.

# 8. Troubleshooting and FAQ
**The page says the Space is starting.**
It was asleep (after 48 hours without visitors) or restarting. It downloads its model files and loads them; wait a minute or two and reload.

**Why does the same case give a different answer from a description and from the judgment?**
They are different models with different information: the judgment includes the court's reasoning, the description does not.

**How do I run it on my own computer?**
Download the artifacts (`python -c "from huggingface_hub import snapshot_download; snapshot_download('abhishek-1-gglacc/exante-v2-artifacts', local_dir='artifacts')"`), install `requirements.txt`, then run `python gradio_app.py`.

# 9. Getting help
Open an issue in the GitHub repository (private; ask the owner, K Abhishek, for access).
