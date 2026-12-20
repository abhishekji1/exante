# ExAnte v2 ledger (tier L)

Owner decisions (2026-12-21 intake): architecture = ExAnte v2 rework; deploy = update existing public Space
`abhishek-1-gglacc/exante` in place (key 1 account); private GitHub repo + CI approved; Kaggle GPU training on
`kabhishekk1` approved; live load test NOT approved (local load test only).

| ID | Task | Owner (role) | Depends | Status | Artifact | Evidence |
|---|---|---|---|---|---|---|
| T1 | Research: papers, datasets, models | research analyst (subagent) | - | complete | docs/pdf-source/BLUEPRINT.md section 5 | subagent brief 2026-12-21 |
| T2 | Data audit: PredEx, NyayaFacts, FIRAC-APPEALS, NyayaRAG | data auditor | T1 | complete | this file, Data audit | NyayaFacts train_multi contains all test+dev rows (verified) |
| T3 | Build prepared dataset (splits frozen, dedup, laws, case types) | data engineer | T2 | complete | training/build_data.py, prepared/ | prepared/audit.json: leak checks 0 text / 0 names |
| T4 | Kaggle training: chunked full-judgment model, facts model, baselines, index | ML engineer | T3 | running | training/train_kaggle.py; .omni/kaggle/ | local smoke run ALL DONE in 14.9 min (smoke.log, 00:55); dataset kabhishekk1/exante-v2-prepared; kernel kabhishekk1/exante-v2-training |
| T5 | App rework: core service, dashboard, Predict, Lookup, About, Metrics & Status | app engineer | T3 (mock), T4 | review | app/, gradio_app.py | runs on smoke artifacts; HTTP predict (judgment + description), search, status checked 2026-12-21 02:50; fixed explanation contradicting the headline and Articles > 395 |
| T6 | Tests (offline) + local run + HTTP checks | builder | T5 | running | tests/ | 35 offline tests pass; re-run HTTP checks on the real artifacts after T4 |
| T7 | Independent review pass | reviewer (subagent) | T6 | pending | | |
| T8 | Deploy Space, GitHub repo, CI | deployer | T7 | running | github.com/abhishekji1/exante (private) | CI run 50680607453 green (test job); deploy job off until HF_SPACE var is set after the artifacts upload |
| T9 | Docs: DOCUMENTATION.md/.docx + Documentations/ PDFs | writer | T8 | pending | | |

## Data audit (verified 2026-12-21)
- PredEx (`L-NLProc/PredEx`, Apache-2.0): 12,178 train + 3,044 test rows; deployed v1 split = 10,791 / 1,199 / 2,795 after dedup
  (case IDs PX00000..PX14784; test = PredEx test rows). Input = judgment without the final decision, but still contains reasoning.
- NyayaFacts (`L-NLProc/TathyaNyaya-and-FactLegalLlama-NyayaFacts-Datasets`, Apache-2.0, ungated): facts + reasoning split.
  **train_multi.csv contains all 2,389 test and 1,199 dev rows with identical text** -> never train on it as released.
  12,387 of 14,420 PredEx case names match NyayaFacts -> gold facts for PredEx cases.
- FIRAC-APPEALS (`mborcin/firac-appeals`, CC-BY-4.0, ungated, v1.0.1): supreme_court 36,453 train (1950-03 to 2024-06) /
  1,441 test (2024-07 to 2026-05). LLM (Qwen) facts ~255 words; silver labels agree with source disposal field ~95%.
  Test is 75% allowed vs 58% in train (temporal shift). 4,304 FIRAC train titles match PredEx (837 PredEx-test, 361 dev) -> removed.
  Its judgment_text includes the decision -> not used as model input.
- IL-TUR (ILDC) and NyayaAnumana: gated (owner must click "agree" on the HF page). Not needed for v2.
- NyayaRAG (56k SC full texts to 2024): downloaded and inspected, not used (FIRAC covers the same period with cleaner metadata).
