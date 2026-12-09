# Heat Hoops 2K — remake (TurboWarp, Jockstar Games)

Ground-up 2D top-down remake with NBA 2K (2K24–2K26) menu flow, controls and feel, original Heat Hoops branding.
Full spec: `reference/Heat Hoops 2K — Ultimate Remake Prompt.docx` (Master Prompt + phase plan; phase prompts are in it — read them there). Current state: `REPORT.md`.

## Phase discipline
- Do ONLY the phase the user sends, fully working, then stop and report. Never start the next phase unasked.
- Phases 0 (audit + foundation), 1 (menu shell), 2 (court + movement), 3 (shooting + dribble moves) and 4 (5v5 game, 30 teams) are done. Next: Phase 5. Reports: `REPORT.md` (latest), `reports/`.
- Each phase delivers: the .sb3, readable extension source, real 640x480 screenshots, changelog, test list with results, known issues (update `REPORT.md`).

## HARD RULES (every phase)
1. Performance first: report frame time and slowest script each phase. Target 60 FPS; menus answer on the same frame as the press.
2. Exact resolution: art authored for 640x480 (or 2x scaled 50% with correct rotation centres). No upscaled bitmaps, no bitmaps inside SVGs. Text is vector or pre-rendered at shown size.
3. One renderer per screen (pen-stamp from one sprite OR a few clones, never both). No hidden sprites with forever loops. Redraw only on a dirty flag.
4. No per-frame heavy work: no list rebuilds, string parsing, or costume lookup by name in tight loops. Precompute at load.
5. Custom extensions only when they measurably help; readable, documented, with a plain-Scratch fallback or stated reason; benchmark with/without.
6. One data file per system (`DATA court|teams|players|badges|anims|menus|venues` Stage lists, row 1 = `#v1|fields`). Art and gameplay read the same numbers.
7. Saves: one versioned save (`HeatHoops2K-Save`) for all modes, per-section versions, migration, `.bak` copy, failed-write handling. Never wipe a save. Old `HeatHoops-Save` is read-only.
8. Honest reporting: say what was tested (automated vs played) and what was not. Never claim 60 FPS, online, or controller support unless measured/tested.
9. Don't ask for context that is in the files; ask only when a choice is truly the user's.
10. Budgets: file < 30 MB, load < 5 s, 60 FPS on the busiest screen.

Platform: TurboWarp, 640x480, 60 FPS mode, HQ pen ON, interpolation OFF. Keyboard + controller from day one through ONE action map (`hh2kcore` input layer) — never read raw keys in scripts.
Style: 2K layout/flow (top tabs, tile grid, bottom hint bar) but no NBA/2K logos or real player photos.

## Old build
`reference/Heat_Hoops_MyCOURT.sb3` (65 MB) is a PARTS LIBRARY only. Never patch it or build on it. Reuse data/art only after checking it is clean and fast, and report what was reused and why.
(Not in git: 65 MB, over GitHub's and the Drive connector's limits. Its rosters were extracted to `reference/old_rosters.json`; Phase 4's 30 teams/300 players are in `gen/teams.py`.)

## Layout
- `gen/build.py` — generates the .sb3 from scratch (source of truth; never hand-edit the .sb3). Holds the DATA files (menus, options, controls, court...) and all art (vector SVG, pre-rendered labels).
- `gen/fonts/scratch-sans-serif.woff2` — Scratch's Noto Sans (OFL), used to measure text at build time.
- `ext/hh2k_core.js` — core extension: input layer, frame meter, save system, data files. Embedded by build.py.
- `ext/hh2k_menu.js` — menu engine, pasted into the core at the `//@@MENU@@` marker (shares its state). Produces a draw list; the HUD sprite is the only renderer.
- `ext/hh2k_shoot.js` — shooting, meter, shot types, free throws, dribble moves, ball flight, feedback; pasted at `//@@SHOOT@@`. Data: `DATA shots`, `DATA moves`, `DATA players` v2.
- `ext/hh2k_match.js` — 5v5 match (Phase 4): teams/rosters, passing, defense, NBA rules, AI, subs, fatigue, score bug, box score, versus/team select/end screens; pasted at `//@@MATCH@@`. Data: `DATA teams` v2, `DATA players` v3, `DATA rules`. Entry: PLAY NOW / CPU VS CPU.
- `gen/teams.py` — the 30 original teams and 300 players; `gen/vtext.py` — converts SVG text to vector paths at build time (needs `pip install fonttools brotli`).
- `ext/hh2k_game.js` — game engine (court, movement, camera, dribble, y-sorted draw), pasted at `//@@GAME@@`. Screen kind `game` (`court`), pause screen `gpause`. Entry: FEATURES > PRACTICE.
- `test/pack.js` — packages an .sb3 to HTML with `@turbowarp/packager`.
- `test/run_tests.py` — builds, packages to `test/index.html`, then runs the Phase 0 Playwright tests; writes `test/results.json`.
- `test/run_phase1.py` — Phase 1 menu tests on the same `test/index.html` (`--build` to rebuild first); writes `test/results_phase1.json` + `test/shots/`.
- `test/run_phase2.py` — Phase 2 court/movement tests (incl. pixel checks that the drawn lines match `DATA court`); writes `test/results_phase2.json` + `test/shots/p2_*`.
- `test/run_phase3.py` — Phase 3 shooting/moves tests; writes `test/results_phase3.json` + `test/shots/p3_*`.
- `test/run_phase4.py` — Phase 4 match tests (incl. a full CPU-vs-CPU game sim); writes `test/results_phase4.json` + `test/shots/p4_*`.
- `out/` — build output; keep each phase's .sb3 (and packaged .html, so the user can play without a terminal) as a checkpoint.

## Workflow
Setup (once): `npm i` (installs @turbowarp/packager) and `pip install playwright fonttools brotli`.
Browser: the tests use `/opt/pw-browsers/chromium` if present, else `/usr/bin/google-chrome`, or `$CHROME_PATH`. Run `playwright install chromium` only if none exists.

Build + test:
```
python3 gen/build.py out/Heat_Hoops_2K_Phase4.sb3   # build only
python3 test/run_tests.py                            # build + package + Phase 0 tests (--no-build reuses test/index.html)
python3 test/run_phase1.py                           # Phase 1 tests on that package
python3 test/run_phase2.py                           # Phase 2 tests
python3 test/run_phase3.py                           # Phase 3 tests
python3 test/run_phase4.py                           # Phase 4 tests
```
The five suites take ~10 min together: run them in the background or with a long timeout.
Baseline: Phase 0 27/29 (load time 4.3–6.7 s in headless, around the 5 s budget; "60 FPS while keys held" is flaky in headless), Phase 1 74/74, Phase 2 47/47, Phase 3 42/42, Phase 4 62/62. Every phase must keep earlier tests passing and add its own (`test/run_phaseN.py`).
Update `build.py`'s output name and the tests' SB3 path to the new phase. Look at the screenshots yourself before reporting.

## Engine conventions (Phase 1+)
- Add screens/settings as rows in `DATA menus` / `DATA options`; build.py pre-renders their labels. A test fails if the engine asks for a label that wasn't rendered.
- Costume names are `key@width`; the engine resolves keys to numbers once at load. Never look up costumes by name at runtime.
- Measure text with `text_w()` (real font), never estimate.
- All costumes are pre-warmed on the first (splash) frame, so new screens don't stall.
- Same-frame rule: frameStep (input) -> menuUpdate -> hudDirty/render -> stamp, inside one VM frame. Tests check `lastActFrame == actDrawnFrame`.
- Game: world units are feet (origin centre court, +x to the right basket), screen = ft * px_per_ft - camera. Never scale art; the camera only moves. Court art and rules both come from `DATA court`; tuning from `DATA movement`.
- Per-frame game stamps use costume NUMBERS cached at load (`PLC`, `GC`, `SN()`), never `S('key')` string lookups.
- `performance.now()` is ~100 us coarse in Chrome: benchmark per-frame costs over 1000 calls.
- Players are drawn 1.4x life size (readability); body radius in `DATA movement` matches the art.
- Player art is authored unrotated, one costume per pose: the draw list carries a direction (DD) and the HUD sprite turns each stamp. Never pre-rotate facings into costumes (load time grows with costume count).
- Player names are stamped glyph by glyph (`gl:` costumes, offsets built at load), not one costume per name.
