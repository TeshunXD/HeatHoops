# HEAT HOOPS 2K: Phase 3 report (shooting + dribble moves)

**Build:** `out/Heat_Hoops_2K_Phase3.sb3` (353 KB, 759 costumes).
- Play it without TurboWarp: open `out/Heat_Hoops_2K_Phase3.html`.
- Where: Press Start → profile → **FEATURES** → **PRACTICE**. Shooting works anywhere on that court.
- As you asked, there is **no separate free-throw practice mode**. Free throws are a real shot: stand still at the right-hand free-throw line and hold SHOOT.

**Earlier reports:** `reports/PHASE0_REPORT.md`, `reports/PHASE1_REPORT.md`, `reports/PHASE2_REPORT.md`.

## 1. What was built
**2K shot meter**
- Hold **SHOOT** (Space / X), let go at the top.
- The meter fills over the shot's time. The green window sits near the top (86 %).
- Window size = shot type × player rating × coverage × fatigue. With the meter set to OFF the window is 20 % bigger (2K's meter-off bonus).
- Release grades: **EXCELLENT** (green, always goes in), **GOOD**, **SLIGHTLY EARLY/LATE**, **VERY EARLY/LATE**. Holding too long releases on its own, late.
- Two meter styles from Settings → Gameplay: **Vertical** (beside the player) and **Arc** (under the player). **ARROW** still draws the vertical meter (see known issues).
- A quick tap (under 120 ms) is a **pump fake**.

**Every shot type** (chosen by where you are, your speed and the move stick, like 2K):
| Shot | How |
|---|---|
| Jumper | standing still |
| Pull-up | SHOOT while moving |
| Step-back | stick away from the rim beyond 16 ft, or SHOOT right after a step-back dribble |
| Fadeaway | stick away from the rim inside 16 ft |
| Layup | driving at the rim inside about 9 ft |
| Euro step | driving layup with the stick to the side |
| Reverse layup | driving under or along the baseline |
| Floater | driving, 9.5–14 ft out |
| Driving dunk | **SPRINT** + drive + SHOOT inside 9.5 ft |
| Standing dunk | under the rim, slow, SPRINT + SHOOT |
| Alley-oop | **LOB** (V / Y) while driving throws it off the glass; SHOOT as you reach the rim |
| Free throw | standing still behind the FT line; its own slower meter, never contested |

- A quick tap of SHOOT on a layup is auto-timed and graded GOOD. Hold it and the meter times it instead.
- Shots are worth 2 or 3 from the **`DATA court` 3-point geometry**: 23.75 ft arc, 22 ft corners. The line itself counts as 2.
- The 3-point rule is tested against the same rows the court art is drawn from.

**Coverage** comes from the nearest defender, with less weight if he's behind you:
- Wide Open over 10 ft, Open 6–10, Lightly Contested 4–6, Heavily Contested 2.5–4, Smothered under 2.5.
- It shrinks the green window and lowers the make chance.

**Shot feedback** (2K popup plus the Hoop Nation style result you showed me):
- Above the shooter: shot type, timing grade and coverage, each colour-coded.
- At the rim: **2PTS MADE! / 3PTS MADE! / FT GOOD / DUNK! / ALLEY-OOP!**, or **MISS / AIRBALL / RIM OUT / FT MISSED**.
- Top-left practice stats: **FG made/attempted, 3PT, FT**.

**The ball**
- It flies in an arc: height is shown by a lift and 7 pre-rendered ball sizes, never runtime scaling.
- Makes drop through the net. Misses bounce off the rim. Airballs land short when early and long when late.
- A loose ball bounces and rolls. Run into it to pick it up (the rebound).

**Free throw:**
- Stand still behind the FT line inside the circle. A "FREE THROW SPOT · HOLD SHOOT" banner shows.
- `startFreeThrow()` is ready for Phase 4 fouls to send you to the line.

**Right-stick dribble moves** (arrows on the keyboard), relative to the way the player faces:
| Flick | Move |
|---|---|
| side, away from the ball hand | **Crossover** (ball changes hands) |
| side, toward the ball hand, standing | **Between the legs** |
| side, toward the ball hand, moving | **In-and-out** |
| forward | **Hesitation** |
| forward while sprinting | **Spin move** |
| back, standing | **Step-back** (flows into a step-back jumper) |
| back, moving | **Behind the back** |

- Moves chain into combos. Each move in a chain is a little quicker.
- A better handle rating makes moves quicker. Each move costs a little stamina.
- The ball visibly switches hands, and the move name shows under the player.
- SHOOT pressed during a move is buffered and fires as the move ends.

**New poses:** shooting (both hands up) and dunking (arm to the rim). Players jump, with a separate floor shadow.

**Your logo:** the title screen now uses the Heat Hoops logo you sent:
- Purple and navy field, the red/blue split badge with the white cat and ball, a heavy italic cyan **HH** with a white **2K**, "HEAT HOOPS" spaced out, and a **STANDARD EDITION** pill.
- It is redrawn as vector. The **cat silhouette is my approximation** from your image; send the original art if you want it exact.
- It is not on the court: changing the centre circle would move the Phase 2 pixel-checked lines, so I left the court as is.

**Data (rule 6):**
- New **`DATA shots`** holds every shot's meter time, green window, base make % and rating, plus `cfg_*` rows for grades and coverage.
- New **`DATA moves`** holds each move's length, burst and stamina cost.
- **`DATA players` is now v2** with ratings (close, mid, three, layup, dunk, ft, handle, speed). For now it has one practice player rated 75; real rosters come in Phase 4.

## 2. Rules check
| Rule | How |
|---|---|
| 1 Performance | Game update including shooting: **2.9 µs** per frame (1000-call benchmark). Redraw worst while shooting: **3.0 ms**. |
| 2 Resolution | All new art is vector at shown size: meters, labels, poses, 7 ball sizes. No scaling or rotation at runtime. |
| 3 One renderer | Still the one HUD sprite pen-stamping a draw list. |
| 4 No per-frame heavy work | Every new costume is a number resolved at load. No per-frame allocation in the normal loop. |
| 5 Extension | `ext/hh2k_shoot.js` is pasted into the core at `//@@SHOOT@@` and shares the game state. Same reason as Phase 2; there is still no plain-Scratch fallback. |
| 6 Data | `DATA shots`, `DATA moves`, `DATA players` v2. The 3PT/FT rules read `DATA court`. |
| 7 Saves | Unchanged. The meter options were already in settings. |

## 3. Performance (headless Chromium, SwiftShader)
| Scene | FPS | avg ms | worst ms |
|---|---|---|---|
| Sprint + dribble move + meter filling + camera | 62 | 16.2 | 23.3 |
| Ball in flight + feedback popups | 62 | 16.2 | 19.5 |
| Court sprint + camera (Phase 2 test) | passes | | |

- The slowest script is still the HUD redraw: 3.0 ms worst, about 60 stamps.
- Load time is unchanged (the warm-up under the splash takes about 0.5 s).

## 4. Tests: automated, in the real TurboWarp runtime (packaged HTML, headless Chromium)
**Phase 3: 42 of 42 pass** (`test/run_phase3.py`, results in `test/results_phase3.json`). They cover:
- **Data:** the data files load.
- **3PT rule:** arc, corner and line.
- **Coverage:** by distance, and a defender behind you counts less.
- **Shot selection:** all 12 shot types.
- **Meter:** an EXCELLENT release always goes in; VERY EARLY; late = GOOD/SLIGHTLY; both meter styles draw; a contested shot gets a smaller window; pump fake.
- **Points:** a 3 counts in 3PT; a free throw counts in FT and not in FG; tap layups are auto-timed.
- **Driving shots:** driving dunk, self alley-oop, and the miss → loose ball → rebound pickup.
- **Dribble moves:** all 7 moves, plus hand switching and combos.
- **Step-back shot:** a step-back dribble into a step-back jumper.
- **General:** no missing art, costs, FPS, and no page errors.

The moves and shots are driven by real key presses. Release timing is polled inside the page so it lands on the right frame.

**Earlier suites:**
- Phase 1: 74 of 74. Phase 2: 47 of 47.
- **Phase 0: 28 of 29.** "60 FPS while keys held" failed with one 46–100 ms frame on every run today.
    - I checked the **unchanged Phase 2 build in this same container, and it fails the same way** (54 and 100 ms).
    - So it's this machine being slower right now, not Phase 3. I'm still listing it rather than hiding it.
    - Phase 2's sprint FPS check also failed once (40 ms frame) and passed on rerun.

**Screenshots** (640x480, I looked at all of them):
- `test/shots/p3_01_title_logo.png`: new logo
- `p3_02_excellent_feedback.png`, `p3_03_meter_vertical.png`, `p3_04_meter_arc.png`
- `p3_05_ft_spot.png`, `p3_06_layup.png`, `p3_07_dunk.png`, `p3_08_move_combo.png`

## 5. NOT tested: please check these yourself
- **Feel:** nobody has played it.
    - Meter speed, green size, layup/dunk ranges and move bursts are all rows in `DATA shots` and `DATA moves`. Tell me what's off and I'll retune.
    - Hoop Nation was used as feel reference only (result popups, quick arcade release). Nothing from it was copied.
- **No real controller.** The right stick is mapped through the action layer, but only keyboard presses were tested this phase.
- **No real laptop or phone.** FPS numbers come from headless Chrome.

## 6. Known issues and limits
- Defenders still stand still. They count for coverage but don't contest, block or steal yet (Phase 4).
- The ball always goes to the right basket. The left hoop is decorative until games have sides (Phase 4).
- The **ARROW** meter style draws the vertical meter. Say if you want a distinct arrow meter, or I'll remove the option.
- The cat in the logo is an approximation. The logo isn't on the court floor.
- There's no shot clock, score or game flow: this is practice (Phase 4).
- Sounds reuse the 3 menu blips. No swish or rim sounds yet.

## 7. Changelog
- **New:** `ext/hh2k_shoot.js`, plus the data files `DATA shots` and `DATA moves`, and `DATA players` v2.
- **New art:** 2 meter styles (fill steps, green-window sizes, result flashes); shot, timing, coverage, result and move labels; 7 ball sizes; shooting and dunk poses (64 frames); jump shadow; stats HUD digits; FT banner; new title logo.
- **Game engine:** jump height, hand switching, ball flight/net/rim/loose states, scripted move and shot movement.
- **Tests:** new `test/run_phase3.py`. All suites now point at the Phase 3 build.

## 8. Phase checklist
| Item | Status |
|---|---|
| Shot meter, every shot type, layups, dunks | ✅ |
| Free throws (no separate mode, as you asked) | ✅ |
| Right-stick dribble moves | ✅ |
| Shot feedback: timing and coverage | ✅ |
| Free-shoot practice | ✅ in the existing PRACTICE court |
| 60 FPS on the busiest screen | ✅ headless only: 62 FPS, worst 23 ms |
| Earlier suites still pass | ⚠️ Phase 0 FPS-held flake (also fails on the old build here) |

## 9. Next
Phase 4 (teams, AI, full games) is waiting for your go-ahead. It needs the old build's teams and rosters: please share an export (a list or text file is fine).
