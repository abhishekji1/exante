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
