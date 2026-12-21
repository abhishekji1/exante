---
doc: Project Failure Report
order: 0
title: ExAnte
subtitle: What is not finished in the v2 run, why, and how to finish it
version: 2.0.0
date: 2026-12-21
author: K Abhishek
status: partial
---

# 1. Summary
ExAnte v2 is built, retrained, deployed and verified on the live Space. Two items are not finished:

| Item | State | Owner action needed |
|---|---|---|
| CI deploy job (GitHub Actions redeploys the Space on each push to main) | not enabled | approve storing the HF write token as the GitHub secret HF_TOKEN |
| OpenAI fallback for the AI text | no credit on the account | add credit, or add another provider |

> [!LAYMAN]
> The shop is open and serving. Two back-office jobs are waiting for the owner's signature: letting the delivery robot (CI) restock the shop by itself, and topping up the spare AI helper's account.

# 2. What was requested
Improve and re-host ExAnte after reviewing papers and better alternatives, with the metrics in the last tab, end to end including CI/CD.

# 3. Phase that is incomplete: CI/CD deploy
- **What happened:** storing the Space owner's Hugging Face token as the GitHub repository secret `HF_TOKEN` was refused by the Claude Code permission check during the run (it copies a full-access credential to a third party).
- **Effect:** CI runs the 41 offline tests on every push (green, run 50708680929); the `deploy-hf` job is skipped because the `HF_SPACE` variable and `HF_TOKEN` secret are not set. Deployments so far were made from the owner's PC with `scripts/deploy_space.py`.
- **Fix attempts:** none, by design: a refused permission is not worked around.
- **To finish (recommended: a fine-grained token):**
  1. Create a fine-grained token at https://huggingface.co/settings/tokens with write access to the Space abhishek-1-gglacc/exante only.
  2. `gh secret set HF_TOKEN -R abhishekji1/exante` and paste it when asked.
  3. `gh variable set HF_SPACE -R abhishekji1/exante --body abhishek-1-gglacc/exante`
  4. Push any commit to main and check that the `deploy-hf` job turns green.

# 4. OpenAI fallback has no credit
- **Error:** HTTP 429 `insufficient_quota` / `credit_balance_exhausted` from https://api.openai.com/v1/chat/completions (checked 2026-12-21 with LLM_2_OpenAI_API_KEY).
- **Effect:** when both Groq models reach their free daily limit (100 requests each), predictions still work, but without the rewrite and the explanation.
- **To finish:** add credit at https://platform.openai.com/settings/organization/billing/, or add a third key `LLM_3_<Name>_API_KEY` as a Space secret (the router picks it up by name).

# 5. What is usable now
Everything else: the live Space (v2.0.0), both models, search, dashboard, Metrics & Status, the artifacts repo, the private GitHub repo with green tests, and this documentation.

# 6. Resources created
| Resource | State | Cost | Tear-down |
|---|---|---|---|
| HF model repo abhishek-1-gglacc/exante-v2-artifacts (public) | in use by the Space | free | `hf repos delete abhishek-1-gglacc/exante-v2-artifacts` |
| HF Space variables ARTIFACTS_REPO, ARTIFACTS_REVISION; secrets LLM_1_Groq_API_KEY, LLM_2_OpenAI_API_KEY | set | free | Space Settings |
| Kaggle dataset kabhishekk1/exante-v2-prepared and notebook exante-v2-training (private) | complete | free | Kaggle web pages |
| GitHub repo abhishekji1/exante (private) | active | free | `gh repo delete abhishekji1/exante` |

No money was spent.

# 7. How to resume
Ask for `RESUME` in the project folder `ExAnte/exante`: the state is in `LEDGER.md` and `.omni/HANDOFF.md`.

# 8. Lessons
- Ask at intake whether a deploy token may be stored in GitHub, and suggest a fine-grained token then.
- Check provider credit (a one-token call) at intake, not only that the key exists.
- Check the Space's storage cap before planning to keep large artifacts in the Space.

# 9. Resolution
Not resolved yet.
