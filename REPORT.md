# HEAT HOOPS 2K: Phase 1 report (menu shell)

Build: `out/Heat_Hoops_2K_Phase1.sb3` (176 KB). Play it without TurboWarp: `out/Heat_Hoops_2K_Phase1.html` (packaged, 2.1 MB).
The Phase 0 report is in `reports/PHASE0_REPORT.md`. The Phase 0 checkpoint is `out/Heat_Hoops_2K_Phase0.sb3`.

## 1. What was built
**Flow:**
- The Jockstar Games splash leads to the HEAT HOOPS 2K title with a blinking PRESS prompt. Then comes profile select, then Home.
- The splash moves on by itself after 1.8 s, or straight away on any key, button or click.

**Home:**
- Top tab bar: PLAY NOW · MyCAREER · MyTEAM · MyNBA · ONLINE · FEATURES · SETTINGS.
- The LB/RB (Q/E) button chips sit at both ends of the bar. A red underline slides to the active tab.
- Each tab shows one 2x2 hero tile plus up to 8 small tiles in a 4x3 grid.
- Left/right walks the tiles in order and wraps to the next row. Up/down picks the nearest tile above or below.

**Placeholder tiles:**
- Every placeholder opens a "Coming soon" screen that names the phase it arrives in, for example "ARRIVES IN PHASE 4".

**Settings** (SETTINGS tab, and the Options menu):
- **Controls:** remap for both keyboard and controller. All 25 actions are listed in two columns, KEYBOARD and CONTROLLER.
    - Select a cell, then press the new key or button.
    - The prompt cancels after 5 s with no input.
    - A RESET ALL TO DEFAULTS row is at the end.
- **Gameplay:** difficulty (Rookie → Hall of Fame), quarter length, shot meter on/off, and shot meter style.
- **Camera:** preset (2K Broadcast / 2K / Drive top-down).
- **Audio:** master, music, effects and commentary volume, in 10 steps each.
- **Accessibility:** reduced motion.

**Options menu:**
- Esc or Start opens it over any menu screen. It holds Resume, Gameplay, Controls, Audio and Quit to Title.
- B, Esc, Start, or a click outside the panel closes it.

**Controls:**
| Action | Keys and buttons |
|---|---|
| Select | A / Enter |
| Go back one level | B / Backspace |
| Switch tab | LB/RB / Q/E |
| Options | Start / Esc |
| Move | D-pad, left stick, arrows or WASD |

- Holding a direction repeats after 300 ms, then every 90 ms.
- Mouse: hover moves the focus, a click selects, and clicking the BACK hint goes back.

**Feel:**
- The focus frame slides in 120 ms. Reduced motion makes it jump instead and stops the blink.
- There is one sound each for move, select and back.
- Input is never blocked by an animation.

**Memory:**
- Every screen remembers its last tile, its scroll position and the Home tab, while the game is running.
- Profile and settings are saved to the shared save, so they survive a reload.

**Hint bar:**
- It shows only the buttons that work on the current screen.
- It swaps between key chips (ENTER, BKSP, Q, E…) and controller chips (Ⓐ Ⓑ LB RB MENU…) on the same frame the device changes.
- It always shows your *current* bindings, so it updates after a remap.

**Profiles:**
- 3 slots: PROFILE 1–3. A slot shows NEW PROFILE or CONTINUE, and the last one used is marked.
- They are stored in the save section `profiles`. Selecting a slot never overwrites an existing profile.

## 2. How it is built (the hard rules)
**Rule 3, one renderer:**
- The hidden HUD sprite is the only thing that draws. It stamps a draw list in one warp pass, only when something changed.
- A static screen costs nothing: no stamps and no list work.
- Static art (splash, title, shell frame) lives in 4 stage backdrops.

**Rule 6, data-driven:**
- Every screen is a row in `DATA menus`: id | title | kind | items | back.
- Every setting is a row in `DATA options`, and every action name is a row in `DATA controls`.
- `gen/build.py` renders every label from those same rows. Adding a mode means adding rows.
- A test checks that every label the engine asks for exists.

**Rules 2 and 4, sharp art and no per-frame string work:**
- All 374 costumes are vector SVGs drawn at the size they are shown.
- Text is measured at build time with the real Scratch font (Noto Sans, taken from the TurboWarp renderer, OFL licence). Tile labels shrink to fit their tile.
- Costume names are `key@width`. The engine maps every key to a costume **number** once at load. Nothing looks up a costume by name or parses a string while you navigate.

**Rule 5, the extension:**
- The menu engine is JS (`ext/hh2k_menu.js`). The build pastes it into the existing `hh2kcore` extension, so there is still one extension.
- Why JS and not blocks: it has to read the same-frame input state, and a block version would need list searches every frame to walk the menu table.
- Measured cost: 1.3 µs per frame for the menu update, and 11 µs to build the 53-stamp draw list.
- **No plain-Scratch fallback was built**, so there is no measured with-vs-without comparison. I'm flagging this as required by Rule 5.

**Warm-up:**
- The renderer rasterizes an SVG the first time it is stamped. I measured 10–16 ms for a new screen's labels, which is a dropped frame.
- The first redraw, under the splash, now stamps every costume once and clears it in the same frame.
- Cost: one 243 ms frame at boot (headless SwiftShader). After that, the worst redraw on any screen is about 2 ms.

**What I reused from the old build:** nothing. The 65 MB `.sb3` is over the Drive connector's 10 MB download limit, and Phase 1 didn't need it. Teams and rosters still move over in Phase 4.

## 3. Performance (measured in headless Chromium, SwiftShader, about 62–63 Hz clock)
| Screen | FPS | avg ms | worst ms |
|---|---|---|---|
| Title | 62 | 16 | 16.2 |
| Profiles | 63 | 16 | 16.3 |
| Home | 63 | 16 | 16.2 |
| Coming soon | 62 | 16 | 16.2 |
| Options overlay | 63 | 16 | 17.3 |
| Settings list | 63 | 16 | 16.1 |
| Controls remap | 63 | 16 | 16.9 |

- **Slowest script:** the HUD redraw (stamping). Worst case across every screen in the test run: 2.1 ms. The F3 meter shows it live as DRAW MS, next to STAMPS.
- **Same-frame response, measured:**
    - The engine gets each key on the first VM frame after the key event. In this test, tap → changed → drawn all happened in the same frame, for example 206/206/206.
    - Checked for Press Start, profile pick, and Backspace back to Home.
- **Load:** 0.39 s from a local server, which includes the one-time warm-up.
- **Size:** 176 KB `.sb3`, 374 costumes, 3 sounds.

## 4. Tests: automated, in the real TurboWarp runtime (packaged HTML, headless Chromium)
- **Phase 1: 74 of 74 pass** (`test/run_phase1.py`, results in `test/results_phase1.json`). They cover:
    - **Flow:** splash → title → profiles → Home.
    - **Navigation:** grid moves and wraps, tab wrap, and hold-to-repeat (9 moves in 1 s; about 8 expected, within ±1).
    - **Back and memory:** Coming soon and back, remembered tile and tab.
    - **Options menu:** opened and closed with Esc, Backspace and Start/B.
    - **Settings:** they change and save, and survive a reload. The volume steps and the reduced-motion jump were also checked.
    - **Remap:**
        - A key rebind and a pad rebind (simulated controller).
        - The bound key does not also act in the menu.
        - The 5 s cancel, scrolling to the reset row, and reset.
    - **Backspace always goes back:** every level down to the title, and it stays on the title at the root.
    - **Controller only:** A, B, RB/LB, the d-pad, the left stick and Start, and the hint bar swapping devices both ways.
    - **Mouse:** hover, click, and the BACK hint.
    - **Costs:** per-frame cost, redraw worst case, and FPS on all 7 screen types.
    - **Health:** no missing labels and no page errors.
- **Phase 0: still 29 of 29 pass** (`test/run_tests.py`).
- **Screenshots** (real, 640x480): `test/shots/01_splash.png` … `15_profiles_after_reload.png`.

## 5. NOT tested: please check these yourself
- **Not opened in the TurboWarp editor** or on your Cloudflare Pages site. It was only run as packaged HTML.
- **No real controller.** The pad was simulated with a mocked `navigator.getGamepads` using the standard mapping. Real pads with a non-standard mapping may number their buttons differently.
- **No real laptop or phone.** The FPS numbers come from headless Chrome, whose clock differs a little from a real screen.
- **Sound was not heard.** The tests check that the engine asks for the move, select and back sounds, not that they play. Browsers also block audio until the first click or key, so the very first sound may be silent.

## 6. Known issues and limits
- Profile names are fixed (PROFILE 1–3). There is no text entry yet.
- Difficulty, quarter length, shot meter, camera, and the music and commentary volumes are saved, but nothing uses them yet (Phases 2–4, 9). Only the effects and master volume act now.
- **Remapping:**
    - One keyboard key and one controller button per action.
    - Sticks can't be remapped.
    - No conflict warning: for example, binding SHOOT to E also leaves E as PASS.
- B / Backspace on the title screen does nothing, because the title is the root and there is no level above it.
- The F3 frame meter is on by default, as in Phase 0. It is a dev aid; say if you want it off by default.
- The sounds are short synthesized placeholder tones.
- Boot has one 243 ms frame (the warm-up) on the splash.
- In the editor, the browser may grab F3 or F4 if the stage isn't focused (same as Phase 0).

## 7. Changelog
- New: the menu engine (`ext/hh2k_menu.js`) and data files `DATA menus` v2, `DATA options` and `DATA controls`.
- New art: 4 backdrops, 374 vector costumes (labels, key and button chips, tiles, frames, panels), and 3 sounds.
- New core features in `hh2kcore`:
    - Rebinding for a chosen device, with a 5 s timeout.
    - Detection of any key or button pressed this frame.
    - Draw-list, backdrop and sound blocks, redraw timing, and the warm-up.
- The HUD script is now one generic stamp loop. The Phase 0 debug screen was removed; F3, F4 and F2 still work.
- Build output is now `out/Heat_Hoops_2K_Phase1.sb3`.
- **Fixed during testing:**
    - Tab labels overlapped, because text width was estimated. Text is now measured with the real font.
    - Long tile labels overflowed. They now shrink to fit.
    - Quick mouse clicks (down and up inside one frame) were missed. They are now latched.
    - A first-visit redraw stall of 10–16 ms. Fixed by the warm-up.
    - The last Options row overflowed its panel, and "LAST USED" overlapped the avatar on the profile tiles.

## 8. Phase checklist (from the Master Prompt)
| Item | Status |
|---|---|
| 60 FPS on the busiest screen | ✅ measured in headless Chrome only (62–63 FPS on every screen) |
| Every menu answers a press in the same frame; B/Backspace always goes back | ✅ tested (automated) |
| Keyboard and controller both work; hint bar matches the device | ✅ keyboard tested; controller simulated only |
| Art sharp at 640x480 | ✅ all vector at shown size (see screenshots) |
| File under 30 MB; loads under 5 s | ✅ 176 KB, 0.39 s local |
| Old saves still load; a new save survives a reload | ✅ Phase 0 tests plus the profile and settings reload tests |
| Screenshots, changelog, tests, known issues | ✅ this file and `test/shots/` |
| Said what was and wasn't tested | ✅ section 5 |

## 9. Next
Phase 2: the court and movement. It is waiting for your go-ahead.
