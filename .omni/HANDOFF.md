# ExAnte v2 handoff (resume from here)

Updated 2026-12-21 02:35 (session resumed after a usage-limit stop).

- State: LEDGER.md is the source of truth for task status.
- T4 remote ids: Kaggle dataset `kabhishekk1/exante-v2-prepared` (private, flattened copy of prepared/ with
  v1/ files as `v1__*.csv` and code/exante_model.py at the top level), kernel `kabhishekk1/exante-v2-training`
  (script, GPU T4 x2, internet on). Kernel folder: .omni/kaggle/kernel/.
- Check: `kaggle kernels status kabhishekk1/exante-v2-training`
- Fetch: `kaggle kernels output kabhishekk1/exante-v2-training -p .omni/kaggle/output`; that gives out/ (models, index, eval/metrics.json).
- Next after T4: assemble Space artifacts from the output, finish T5 (app), T6 tests, T7 review, T8 deploy to
  abhishek-1-gglacc/exante (public, in place), T9 docs.

## Deploy plan (after T4)
1. Fetch kernel output to .omni/kaggle/output; check metrics.json (A1, A2) and pin scikit-learn in requirements.txt to
   metrics.json env.sklearn (the joblib pickles must load).
2. Local run with ARTIFACTS_DIR=.omni/kaggle/output/out, HTTP checks, independent review (T7).
3. Upload out/ to the Space as artifacts/ (one-off, large files), then deploy code with scripts/deploy_space.py
   (card deploy/hf/README.md, app_file gradio_app.py). Keep v1 final/ in the Space (the trainer reads it).
4. Set GitHub secret HF_TOKEN + var HF_SPACE=abhishek-1-gglacc/exante, push, confirm deploy job green.
- Local test port: 7877 (7861 belongs to another project's session; do not stop PID 25860).
