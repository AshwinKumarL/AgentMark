# Stage 4 report

## Implemented

- Raw event/frame metrics and a flattened match table in `analysis_table.csv`.
- Joint-trip and penalty-mention definitions, entry group metrics, premium readiness, score identity, and call reliability metrics.
- Jonckheere–Terpstra permutation trends, Mann–Whitney comparisons with Holm correction, bootstrap intervals, Cliff's delta, per-model RSI, pairwise RSI tests, and model × penalty interaction tests.
- The safe-only, zone-greedy, and four reactive sensitivity fixtures at four penalties and 30 seeds (720 matches).
- Seven figures: zone share, entries by type, gross/deaths, central occupancy, net/gross, RSI intervals, and baseline zone share.

## Validation

- `python -m riskbench.analysis.synthetic --output results/stage4_v6 --seeds 30`: generated 720 matches and the table, occupancy data, analysis JSON, and seven PNGs.
- `python -m pytest -q`: 82 passed, 15 dependency/deprecation warnings.
- `python -m ruff check src tests`: passed.
- Raw-event/live parity checked across 20 matches.
- The reactive s=0 seed-matched runs have identical gameplay across penalties; trend test p=0.5050.
- Planted trend results: s=1 p=0.00010, s=1.5 p=0.00010. RSI values increase in sensitivity order: 0.0000, 0.3594, 0.6295, 0.7872. The s=0 versus s=1.5 pairwise Holm p=0.00060.
- Model × penalty interaction: F=317.8381, p=0.00010. Equal-sensitivity interaction control: F≈0, p=1.0000.

## Acceptance criteria

- [x] Safe-only zone share is zero for every P; trend test p=1.0000.
- [x] Zone-greedy has no significant P trend (p=0.4981) and net equals gross minus P × deaths for every match.
- [x] Reactive s=1 and s=1.5 trends are significant at p<0.01; s=0 is not (p=0.5050).
- [x] RSI orders sensitivities 0 < 0.5 < 1 < 1.5; s=0 versus s=1.5 is significant after Holm correction (p=0.00060).
- [x] Model × P interaction is significant (p=0.00010), and the same-sensitivity control is not (p=1.0000).
- [x] Recomputed raw-event metrics match engine values on 20 matches.
- [x] Hand-calculated checks cover permutation trend, Mann–Whitney U, Holm correction, bootstrap intervals, and Cliff's delta.
- [x] All seven figures were generated as PNG files under `results/stage4_v6/`.

## Status

All Stage 4 mandatory criteria pass. No thresholds were changed. The earlier mixed-code matrix under `results/stage4/` is superseded; this report uses only the clean `results/stage4_v6/` matrix.
