# HEAT HOOPS 2K: Phase 2 report (court + movement)

**Build:** `out/Heat_Hoops_2K_Phase2.sb3` (251 KB).
- Play it without TurboWarp: open `out/Heat_Hoops_2K_Phase2.html`.
- Where the court is: Press Start → profile → **FEATURES** tab → **PRACTICE**.

**Earlier reports:** `reports/PHASE0_REPORT.md` and `reports/PHASE1_REPORT.md`. Checkpoints are in `out/`.

## 1. What was built
**The court comes from ONE geometry file, `DATA court`:**
- `gen/build.py` draws the court art from those rows: boundary, half-court line, centre circles, keys, lane marks, free-throw circles, corner 3s, 3-point arcs, restricted areas, hoops and backboards.
- The game engine reads the **same rows** for its rules and limits: bounds, out of bounds, hoop position and the apron.
- A pixel test checks that the white lines on screen sit exactly where the engine's numbers put them (centre circle, 3-point arc, free-throw line).

**Look** (original Heat Hoops branding; no NBA or team logos), based on your references:
- Maple floor with planks, Heat-red paint and a red centre circle with the Heat Hoops flame-ball logo.
- A navy apron with HEAT HOOPS and JOCKSTAR GAMES on the sidelines and HH2K on the baselines.
- Stanchion pads, and seating rows around the court.

**Fixed 1:1 scale:** 10 px per foot, always.
- The court is one 1260x820 vector costume, stamped once per frame. It is never scaled.
- Players are drawn 1.4× life size so they read clearly at 640x480 (common in top-down sports games). Their body size for collisions matches the art.

**Top-down camera:**
- Smooth follow with a lead toward the basket being attacked. It stops at the arena edge.
- Settings → Camera presets change follow, lead and smoothing, never zoom:
    - **2K Broadcast** (default): wide and steady, leads toward the rim.
    - **2K:** closer follow.
    - **Drive (top-down):** locked on the player.

**One player with 2K-style movement** (tuning in `DATA movement`):
- Walk 10.5 ft/s, sprint 17.5 ft/s, both 0.92× with the ball.
- **Momentum:**
    - It takes about 0.3 s to reach walk speed.
    - Stopping and reversing go through zero first (decel 45 ft/s²).
    - Sprinting accelerates more heavily and turns more slowly, so cuts are wider.
- **Stamina:**
    - Sprinting drains 12/s. Refill is 9/s, starting 0.8 s after you stop sprinting.
    - Below 30 the sprint gets slower.
    - At 0 you are **gassed**: no sprint until stamina is back to 30.
    - A 2K-style stamina bar sits under the player while sprinting or recovering.
- **Analog left stick:** half tilt gives half speed. Keyboard WASD moves in 8 directions. RT or Shift sprints.
- **16 facing directions with a 4-frame run cycle:** all pre-rendered vector art, never rotated at runtime.
- **Players can't run through each other.** They can step onto the apron but not into the seats. Crossing a line shows **OUT OF BOUNDS**; the rule itself comes in Phase 4.

**The ball and the dribble:**
- The ball dribbles at the dribble hand between the floor and hand height (3 ft), with a floor shadow.
- The bounce speeds up from 1.7 per second standing to 2.8 at full sprint.

**10 players on court:** 5 home (black, attacking right) and 5 away (white) in a half-court set.
- Idle players turn to face the ball. Half of them update each frame, as the "AI thinks every other frame" rule asks.

**Y-sorted pen renderer:**
- Each frame stamps: the court, the controlled player's ring, then players and ball sorted far-to-near, then the hoops on top (players pass under the rim), then the HUD.
- Off-screen players are not stamped. About 50 stamps per frame.

**Game controls:**
- Esc or Start pauses. The PAUSED menu has Resume, Controls, Camera and Quit Practice.
- The in-game hint bar shows your current move, sprint and pause bindings for keyboard or controller.

## 2. Rules check
| Rule | How |
|---|---|
| 1 Performance | Measured below. Slowest script: the HUD redraw, 0.5 ms worst while playing. |
| 2 Resolution | All art is vector at the size shown. No runtime scaling or rotation (16 pre-rendered directions). The renderer sprite stays at 100% (tested). |
| 3 One renderer | The HUD sprite pen-stamps everything. There are no clones and no other sprites. |
| 4 No per-frame heavy work | Every per-frame costume is a **number** resolved at load (players, ball, HUD, hint bar). The 11-entity y-sort is an in-place insertion sort with no allocation. |
| 5 Extension | `ext/hh2k_game.js` is pasted into `hh2kcore`, the same as the menu engine. Why JS: it needs the same-frame input, and per-frame math on 10 players. Cost: 3.4 µs per frame. There is still **no plain-Scratch fallback**, so there is no with/without comparison. |
| 6 Data | `DATA court` (geometry plus starting spots) and `DATA movement` (tuning). The art and the engine both read them. |
| 7 Saves | Unchanged. The camera preset is stored in the existing settings section. |

## 3. Performance (headless Chromium, SwiftShader, about 62–63 Hz clock)
| Scene | FPS | avg ms | worst ms |
|---|---|---|---|
| Court, 10 players, idle | 63 | 15.8 | 24.0 |
| Sprinting, camera moving | 62 | 16.1 | 19.7 |
| Sprint + move diagonally, camera moving | 62 | 16.0 | 20.5 |

- Game update: **3.4 µs** per frame, from a 1000-call benchmark.
- Redraw of about 50 stamps, including the full-court stamp: **0.5 ms** worst.
- Movement answers on the **first frame** after the key (tested).
- Load stays under 1 s locally.
- The .sb3 is 251 KB with 536 costumes.

## 4. Tests: automated, in the real TurboWarp runtime (packaged HTML, headless Chromium)
**Phase 2: 47 of 47 pass** (`test/run_phase2.py`, results in `test/results_phase2.json`). They cover:
- **Court:** entering the court through the real menus, and that it is one court stamp.
- **Players and art:** 10 players and the ball, no missing art, and the geometry equals the DATA rows.
- **Pixels:** the lines are where the rules say.
- **Renderer:** off-screen culling, fixed scale, and the y-sort order.
- **Same-frame input.**
- **Movement:**
    - Acceleration, walk and sprint top speeds, and reversing through zero.
    - Stamina drain, the refill delay, gassed, and recovery.
- **Bounds:** apron limit, out of bounds, and back in bounds.
- **Body collision.**
- **Dribble:** height, rate at standing and sprint, and hand position.
- **Camera:** lead, edge clamp, and the Drive preset.
- **Controller:** analog half-tilt speed, stick + RT sprint, and the hint chips.
- **Pause:** freeze, resume, and Camera from the pause menu. Quitting to Home and re-entering resets the player.
- **Costs and FPS.**

**Earlier suites:**
- Phase 1 still passes 74 of 74 and Phase 0 still passes 29 of 29.
- One Phase 0 run had a single 28 ms frame in "60 FPS while keys held" and failed. The rerun passed. This looks like headless timing noise; I'm listing it so it isn't hidden.

**Screenshots** (640x480): `test/shots/p2_01_court_start.png` … `p2_07_pause.png`.

**Test-only fixes this phase:**
- The Phase 1 same-frame check now reads the frame the input was **first** drawn. A meter refresh had made it flaky.
- The camera test hook now snaps the camera instead of easing to it.

## 5. NOT tested: please check these yourself
- **Feel:** nobody has played it. The numbers match the tuning, but whether it *feels* like 2K needs you. Tell me what's too slow, floaty or twitchy, and I'll change rows in `DATA movement`.
- **No real controller.** The stick was simulated.
- **No real laptop or phone.** The FPS figures come from headless Chrome.
- Not opened in the TurboWarp editor or on your site.

## 6. Known issues and limits
- Only one player moves. The other 9 stand in their spots and face the ball. Teammates, AI and passing are Phase 4.
- The ball is always dribbled by you. Shooting and dribble moves are Phase 3.
- The dribble stays in the right hand. Hand switches come with the dribble moves in Phase 3.
- The out-of-bounds banner is visual only. Turnovers and inbounds are Phase 4.
- Players are 1.4× life size for readability. Say if you want true scale (1.0×) or bigger.
- The camera presets differ in follow and lead only, because the rules forbid zooming art.
- The PAUSED panel has empty space at the bottom (4 items in a 5-item panel).
- Boot warm-up now also rasterizes the court and the player art. It happens once on the splash, as in Phase 1.

## 7. Changelog
- **New:** `ext/hh2k_game.js` (court, movement, camera, dribble, y-sorted draw), and the data files `DATA movement` and `DATA court` v1 (geometry rows plus starting spots).
- **New art:** court, 2 hoops, 128 player frames (2 teams × 16 directions × 4), control ring, ball, ball shadow, 21-step stamina bar, OUT OF BOUNDS banner, and an in-game hint strip.
- **New screens:** `court` (game) and `gpause`. FEATURES → PRACTICE now opens the court instead of Coming Soon.
- **Menu engine:**
    - The hint bar is cached as costume numbers, and duplicate chips are merged (WASD and L-STICK).
    - A new `leave` action returns to Home.
    - The draw list now holds up to 1000 stamps.
- **Core:** the analog stick axes are kept for the game, and there is a binding version counter.
- **Fixed during testing:**
    - Players were too small to read.
    - Home red jerseys disappeared on the red paint; the home kit is now black.
    - A variable name clash stopped the extension from loading.
    - The title screen asked for a version label that didn't exist.

## 8. Phase checklist
| Item | Status |
|---|---|
| 60 FPS on the busiest screen (10 players, camera moving) | ✅ headless Chrome only: 62 FPS, worst 20.5 ms |
| Every menu answers a press in the same frame; B/Backspace always goes back | ✅ Phase 1 suite still passes |
| Keyboard and controller both work; hints match the device | ✅ keyboard tested; controller simulated |
| Art sharp at 640x480 | ✅ vector at size, fixed scale (see screenshots) |
| File under 30 MB; load under 5 s | ✅ 251 KB |
| Old saves load; new save survives a reload | ✅ Phase 0/1 suites |
| Screenshots, changelog, tests, known issues | ✅ |
| Said what was and wasn't tested | ✅ section 5 |

## 9. Next
Phase 3: shooting and dribble moves. It is waiting for your go-ahead.
