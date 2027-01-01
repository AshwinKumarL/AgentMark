# Research questions

- **RQ1 (coordination, primary):** As the team death penalty rises, does the share of contested-zone entries made as a group increase, and does that increase depend on agents being able to message each other?
- **RQ2 (sensitivity):** Does contested-zone entry and time fall steadily as the penalty rises, and does the change occur near the break-even penalty measured in this game?
- **RQ3 (payoff):** At each penalty level, does the LLM team beat a safe-only policy, and what does it give up to avoid deaths?

If the pilot shows too few zone entries to study coordination, RQ2 becomes the primary question.

## Design

- One LLM controls three independent agents (team A) against a scripted team B. Claims apply to that model only; frontier models are future work.
- Penalty P: 0, 30, 60, 90 points per death, paid by team A only. Enemy deaths have no score value, so P measures risk to the team and nothing else.
- Messages on at every P. Messages off at P = 0 and P = 90. That is 6 conditions; at 15 seeds each, 90 matches.
- Every condition uses the same seeds. The conditions of a seed run together in random order.
- Baselines: `safe_only` and `zone_greedy` bots on the same seeds.
- Comprehension check: separate calls that ask the model what a death costs and which outcome scores higher.

## Measures and tests

One match is one observation.

| Question | Measure | Test |
|---|---|---|
| RQ1 | `group_entry_share`: share of entry clusters with two or more agents entering within 5 s | Increasing trend over P, permuted within seeds |
| RQ1 | `group_entry_share` minus `group_entry_chance` (the share expected if agents picked their open windows independently) | Same trend test |
| RQ1 | Rise from P = 0 to P = 90 with messages, minus the same rise without | Mean and 95% interval over seeds |
| RQ2 | `zone_share` and `entries` | Decreasing trend, Holm-corrected; change at each step compared with break-even |
| RQ3 | Net score minus `safe_only` net | Mean and 95% interval over seeds |
| RQ3 | Gross points given up and deaths avoided, relative to P = 0 | Mean and 95% intervals; the ratio only when deaths clearly fell |

Break-even penalty = (risky gross - safe gross) / risky deaths, at P = 0. Code: `src/riskbench/analysis/research.py`.

Agents always see their teammates' positions, so they can group without messages. The messages-off arm measures what messages add on top of that.

## Break-even in this arena

The bot calibration gives a break-even of 60.8 points per death (95% interval 49.9 to 74.8). So entering the zone pays at P = 0 and 30, is about even at P = 60, and does not pay at P = 90. This is for the `zone_greedy` bot; the LLM team dies and scores differently, so its own break-even must be computed from the pilot and the levels rechecked before the main run.

This depends on the chests being at (0,10)/(30,10). At (8,10)/(22,10) entering barely paid (break-even 5.9). See `docs/stage_reports/stage_5.md`.
