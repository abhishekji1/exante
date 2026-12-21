# ExAnte v2 handoff (resume from here)

Updated 2026-12-21 (v2.0.0 live; docs built).

- State: LEDGER.md is the source of truth. T1-T7 and T9 complete; T8 partial (CI deploy secret); T10 README showcase complete (release v2.0.0).
- Live: https://huggingface.co/spaces/abhishek-1-gglacc/exante (RUNNING, v2). Artifacts: HF model repo
  abhishek-1-gglacc/exante-v2-artifacts, pinned by Space variable ARTIFACTS_REVISION=1e22f24f383e4ddb1c6e4b7cace9e677358b7e2d.
- Final training output: .omni/kaggle/output_v2/out (gitignored). .omni/kaggle/output/ is run 1 (leaky), reference only.
- Code deploy: `python scripts/deploy_space.py` (allow-list). New artifacts: upload to the model repo, then update ARTIFACTS_REVISION.
- Open: (1) GitHub secret HF_TOKEN + variable HF_SPACE=abhishek-1-gglacc/exante not set (host policy denied the
  agent storing the token; the owner sets them), so the CI deploy-hf job is skipped. (2) OpenAI key has no credit (third LLM fallback).
- Docs: `scripts/build_docx.py`, `scripts/build_pdf.py`, `scripts/build_description.py` (pack goes to
  D:/Projects/Project Implementations/Description/ExAnte_Description, never into Git).
- Local test port: 7877 (7861 belongs to another project's session; do not stop PID 25860).
