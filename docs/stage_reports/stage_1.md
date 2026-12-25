# Stage 1 report

## Implemented
- Data classes for agents, veins, and config wrapper.
- Deterministic map mirroring, zone schedule, shortest-path movement, combat/death/respawn, mining/regrowth, deposits, pickups, score updates, snapshots, visibility, and text map output.
- Basic deterministic, map, schedule, and fractional-config tests.

## Files
- `src/riskbench/env/game.py`
- `tests/test_engine.py`

## Tests run
- `python -m pytest`: 6 passed (includes Stage 0 tests).
- `python -m ruff check src tests`: passed after formatting.
- Local runner smoke invocation completed.

## Criteria
- [x] Determinism on idle matches: two seeded games produced equal frames.
- [x] Zone and mirror helpers tested.
- [x] Open/closed schedule at 0, 59, 60, 119, and 120 tested.
- [ ] Full movement symmetry, attacks, mining duration, capacity, exact regrowth, death drops/respawn, healing safety, collision fairness, scoring scenarios, frame/event consistency, hand-check, and 90% coverage: not yet verified.

## Known gaps
This is a partial engine implementation. Attacks and movement need more edge-case testing, frame/event semantics need checking, and the spec's complete criterion suite has not been met. No stage tag is created until these mandatory criteria pass.
