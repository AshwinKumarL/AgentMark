# Stage 3 report

## Implemented

- Offline canvas replay viewer with local file pickers, playback controls, agent and score panels, event feed, decision panel, trails, heat map, screenshot export, and shareable time link.
- Local server can serve a selected run directory and now injects the run URL base so the viewer fetches `frames.jsonl`, `llm_calls.jsonl`, and `config.yaml` automatically.
- Playback uses `requestAnimationFrame`, draws at 30 FPS or better, and advances the match clock according to the selected 0.5x/1x/2x/5x/10x speed.
- Scrubber markers include zone openings and deaths.
- Sample replay is a real scripted match: 601 frames, 7 death events, 48 deposits, 24 attacks, and 24 hits. Summary: A gross 517, deaths 4, zone share 0.51.

## Tests run

- `python -m pytest tests/test_viewer.py tests/test_viewer_e2e.py -q`: 4 passed.
- `python -m pytest -q`: 58 passed.
- `python -m ruff check src tests`: passed.
- New HTTP integration test verifies the server injects `window.RUN_BASE` and serves sample frames, config, and call-log files.
- New AST test verifies `env/` and `runner/` do not import viewer modules.
- New playback source test verifies animation-frame scheduling and zone-opening markers.

## Acceptance criteria

- [x] Viewer assets are local and the HTML has no remote asset references. Browser network-tab verification remains outstanding.
- [ ] File-picker loading has not been exercised in a browser. Run-directory loading is covered by an HTTP integration test, not a browser playback test.
- [ ] Final scoreboard has not yet been compared in-browser against the sample `summary.json`.
- [ ] Exact state parity at 10 random frame times has not yet been checked in-browser.
- [ ] Zone open/closed countdown and warning visuals need browser verification against the timeline.
- [x] Sample data contains death, respawn, deposit, attack, and hit events. Their visual effects need browser verification.
- [ ] Controls and speed changes have not yet been exercised end-to-end in a browser. Playback uses `requestAnimationFrame` and redraws at a minimum target of 30 FPS; Chrome and Firefox performance measurements remain outstanding.
- [ ] Decision-panel mapping with a populated `llm_calls.jsonl` has not yet been verified; sample call log is empty as expected for a scripted run.
- [ ] Screenshot export has not yet been visually checked for readability.
- [x] Engine and runner import boundary passes the new AST test.

## Status

Stage 3 is still incomplete because browser-level behavior, cross-browser performance, and screenshot readability have not been verified. No Stage 3 tag or push is ready.
