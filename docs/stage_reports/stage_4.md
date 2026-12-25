# Stage 4 report

## Implemented
- Initial raw JSONL match metrics and match table builder.
- Permutation trend statistic, Holm adjustment, bootstrap intervals, Cliff's delta.
- Basic zone-share and entry plots.

## Tests run
- `python -m pytest -q`: 16 passed.
- `python -m ruff check src tests`: passed.

## Criteria
- [ ] Full safe/greedy/reactive synthetic validation, model RSI and interaction, raw-event parity, all hand-check examples, and complete figure set are not implemented.
- [x] Basic statistic outputs and plot file generation smoke tested.

## Status
Stage 4 is a partial foundation, not complete or tagged. Current metrics contain provisional fields that require exact spec implementation and validation.
