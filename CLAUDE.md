# Heat Hoops 2K — remake (TurboWarp, Jockstar Games)

Ground-up 2D top-down remake with NBA 2K (2K24–2K26) menu flow, controls and feel, original Heat Hoops branding.
Full spec: `reference/Heat Hoops 2K — Ultimate Remake Prompt.docx` (Master Prompt + phase plan). Current state: `REPORT.md`.

## Phase discipline
- Do ONLY the phase the user sends, fully working, then stop and report. Never start the next phase unasked.
- Phase 0 (audit + foundation) is done. Next: Phase 1 (menu shell).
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
(Not in git: too large. Download it from the user's Drive folder if needed.)

## Layout
- `gen/build.py` — generates the .sb3 from scratch (source of truth; never hand-edit the .sb3).
- `ext/hh2k_core.js` — core extension: input layer, frame meter, save system, data files. Embedded by build.py.
- `test/pack.js` — packages an .sb3 to HTML with `@turbowarp/packager`.
- `test/run_tests.py` — builds, packages to `test/index.html`, then runs Playwright tests in Chromium; writes `test/results.json` + screenshots.
- `out/` — build output.

## Workflow
Setup (once): `npm i` (installs @turbowarp/packager) and `pip install playwright`.
Browser: the tests use `/opt/pw-browsers/chromium` if present, else `/usr/bin/google-chrome`, or `$CHROME_PATH`. Run `playwright install chromium` only if none exists.

Build + test:
```
python3 gen/build.py out/Heat_Hoops_2K_Phase0.sb3   # build only
python3 test/run_tests.py                            # build + package + test (use --no-build to reuse test/index.html)
```
Phase 0 baseline: 29/29 pass. Every phase must keep earlier tests passing and add its own.
