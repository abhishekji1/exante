# ExAnte v2 ledger (tier L)

Owner decisions (2026-12-21 intake): architecture = ExAnte v2 rework; deploy = update existing public Space
`abhishek-1-gglacc/exante` in place (key 1 account); private GitHub repo + CI approved; Kaggle GPU training on
`kabhishekk1` approved; live load test NOT approved (local load test only).

| ID | Task | Owner (role) | Depends | Status | Artifact | Evidence |
|---|---|---|---|---|---|---|
| T1 | Research: papers, datasets, models | research analyst (subagent) | - | complete | docs/pdf-source/BLUEPRINT.md section 5 | subagent brief 2026-12-21 |
| T2 | Data audit: PredEx, NyayaFacts, FIRAC-APPEALS, NyayaRAG | data auditor | T1 | complete | this file, Data audit | NyayaFacts train_multi contains all test+dev rows (verified) |
| T3 | Build prepared dataset (splits frozen, dedup, laws, case types) | data engineer | T2 | complete | training/build_data.py, prepared/ | prepared/audit.json: leak checks 0 text / 0 names |
| T4 | Kaggle training: chunked full-judgment model, facts model, baselines, index | ML engineer | T3 | complete | .omni/kaggle/output_v2/out; HF model repo abhishek-1-gglacc/exante-v2-artifacts rev 1e22f24 | kernel version 2 (after dedup fix): 69.1 min on 2x T4; PredEx 0.7828 (v1 0.7624, McNemar p=0.0049), clean 0.7816, FIRAC 0.7166, NyayaFacts 0.5949 |
| T5 | App rework: core service, dashboard, Predict, Lookup, About, Metrics & Status | app engineer | T3, T4 | complete | app/, gradio_app.py | serving vs training max diff 0.0004; all review findings fixed and re-tested over HTTP |
| T6 | Tests (offline) + local run + HTTP checks | builder | T5 | complete | tests/, docs/pdf-source/samples_local.md | 41 offline tests pass; 8/8 samples local; local load to 50 users 78.7 req/s p95 902 ms 0 errors |
| T7 | Independent review pass | reviewer (subagent) | T6 | complete | review findings in transcript; fixes in commits | 12 findings (2 critical: A3 duplicates, self-retrieval) all fixed; self-retrieval 0/40 after fingerprints |
| T8 | Deploy Space, GitHub repo, CI | deployer | T7 | partial | https://huggingface.co/spaces/abhishek-1-gglacc/exante; github.com/abhishekji1/exante (private) | Space RUNNING v2, 8/8 live samples pass, p50 3.1 s; CI run 50708680929 green; deploy-hf job waits for HF_TOKEN secret + HF_SPACE variable (secret store denied by host policy) |
| T9 | Docs: DOCUMENTATION.md/.docx + Documentations/ PDFs + Description pack | writer | T8 | complete | docs/, Documentations/, D:/Projects/Project Implementations/Description/ExAnte_Description | v2.0.0 built 2026-12-21; pages rendered and checked |
| T10 | README showcase: demo recording, hero GIF, README, repo metadata, live-check, release | showcase | T9 | complete | README.md, docs/media/, release v2.0.0 | demo 68.9 s recorded live 2026-12-21; GIF 0.7 MB; live-check + CI green; release has demo.mp4 + 5 PDFs |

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
