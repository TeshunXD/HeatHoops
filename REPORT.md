# HEAT HOOPS 2K: Phase 4 report (5v5 game, 30 teams)

**Build:** `out/Heat_Hoops_2K_Phase4.sb3` (about 1.0 MB, 1143 costumes).
- Play it without TurboWarp: open `out/Heat_Hoops_2K_Phase4.html`.
- Where: Press Start → profile → **PLAY NOW** tab → **PLAY NOW** (you vs CPU) or **CPU VS CPU**. **FEATURES → ROSTERS** shows every team.

**Earlier reports:** `reports/PHASE0_REPORT.md` … `reports/PHASE3_REPORT.md`.

## 1. What was built
**League: 30 original teams, 300 players** (`gen/teams.py` → `DATA teams` v2, `DATA players` v3).
- Teams 0–9 come from the old MyCOURT build's rosters (names, colours, ratings).
- **Northgate Wolves are now their own team.** The old file's Northgate roster was a copy of Wickmere's. Northgate now has its own players, colours (green/silver), wolf emblem and arena.
- Teams 10–29 are new and original. No NBA names, logos or players.
- **Logos:** each team has its own hand-built vector emblem on a badge (flame, wave, anvil, sun, wolf …). Each logo is drawn at every size it is shown (120 px versus/select, 64 px end screen/rosters, 22 px score bug), not scaled.

**Menus and screens**
- **Team select** (left/right = team, Q/E = side).
- **Versus** screen with both logos, arena, quarter length and difficulty.
- **Pause menu** (resume, substitutions, box score, controls, quit).
- **Substitutions**, **Box score** (both teams), **End of game** (final, top performers, box score, rematch, quit).
- **Rosters** viewer.

**Gameplay**
- **5v5 with teammates.** You control one player. Control follows your passes; on defense, PASS switches to the defender nearest the ball.
- **Passing:**
  - Chest pass (PASS), bounce pass (BOUNCE) and lob (LOB).
  - **Icon pass** (ICON PASS shows a button over each teammate, then press that button).
  - Interceptions depend on the lane, the ratings and the pass type.
  - Alley-oops happen when a lob reaches a cutter near the rim.
- **Defense:** reach for steals (SHOOT, with a reach-in foul risk), jump to contest or block (LOB), switch (PASS).
- **NBA rules:**
  - 24-second shot clock (reset to 14 on a defensive foul).
  - 8-second and backcourt violations; out of bounds.
  - Offensive and defensive 3 seconds.
  - Shooting fouls, and-ones, reach-ins, charges.
  - Team-foul bonus (5th foul in a quarter, 4th in OT); foul-out at 6.
  - Free throws.
  - Quarters, halftime, overtime (5:00, jump ball). The clock stops after made baskets in the last 2:00 of Q4/OT.
- **AI:**
  - On offense, players fill five spots (four behind the 3-point line).
  - They cut, set screens and run pick-and-rolls (CALL PLAY gives you one).
  - They move the ball: swing passes, drive-and-kick, catch-and-shoot when open.
  - Shot choice weighs expected points against the shot clock.
  - On defense, man-to-man with help on drives, and they leave the lane before 3 seconds.
- **Fatigue and substitutions:**
  - Energy drains with minutes and sprinting, and comes back at breaks.
  - Auto subs can be set ON/OFF in Settings → Gameplay.
  - Your manual subs go in at the next dead ball and stay as you set them.
- **Score bug** (team tags, logos, score, quarter, game clock, shot clock, possession, bonus), plus banners for whistles and events.
- **Box score** and a game record in the save (`records` section; nothing else in the save is touched).

## 2. Performance (rule 1, rule 10)
| Measure | Result |
|---|---|
| Frame time in a game (headless meter) | 62 FPS, 16.1 ms average |
| Match logic per frame | **0.019 ms** (1000-frame benchmark) |
| Slowest script | the HUD redraw (stamping about 95 costumes): 1–6 ms in headless software rendering |
| Full CPU game simulated (20 min) | about 0.4–0.5 s of CPU |
| File size | about 1.0 MB (budget 30 MB) |
| Load time (Phase 0 test, headless) | **4.3–6.7 s, around the 5 s budget.** Phase 3 measured 3.9–4.3 s the same way. |

**How load time was cut.** The first full Phase 4 build took **56 s** to load. The browser decodes every costume on load, so cost grows with costume count.
- Players are no longer pre-drawn in 16 facings. Each pose is one costume, and the renderer turns it while stamping (new draw-list direction).
- Names are stamped letter by letter from about 30 glyph costumes instead of 300 name costumes.
- Text is converted to vector paths at build time (`gen/vtext.py`), so no font is embedded per costume.
- Result: 2333 costumes → 1143.

## 3. Tests
All automated, in headless Chromium on the packaged HTML. **I have not played it by hand.**

| Suite | Result |
|---|---|
| Phase 0 (`run_tests.py`) | 27/29: **load time** (6.73 s vs 5 s) and **"60 FPS while keys held"** (headless, known flaky) fail |
| Phase 1 (`run_phase1.py`) | 74/74 |
| Phase 2 (`run_phase2.py`) | 47/47 |
| Phase 3 (`run_phase3.py`) | 42/42 |
| **Phase 4 (`run_phase4.py`)** | **62/62** |

Phase 4 covers:
- Data: 30 unique teams, Northgate its own team, 300 players, rules.
- Menus: PLAY NOW, team select, versus, tip-off.
- Passing: chest, bounce (hits the floor), lob (arc over 9 ft), icon pass.
- Defense: switch, steal rate, reach fouls, interceptions in and out of the lane.
- Rules: shot clock, out of bounds, 8 seconds, shooting foul with 2 FTs, bonus, foul-out and the forced sub.
- Subs and fatigue: energy drain, pause → subs, a queued sub entering at a dead ball.
- Box score: totals match the score.
- Periods: quarter break, a tie going to OT, final → end screen, save record, rematch.
- A **full CPU vs CPU game**. Example: 41–33, FG 28/64, 3P 9/17, FT 9/11, 9 TO, 97 passes.
- The rosters screen, no missing costumes and no page errors.

Screenshots: `test/shots/p4_*.png`.

## 4. Changelog
- New `ext/hh2k_match.js` (the whole 5v5 game), `gen/teams.py` (league and logos), `gen/vtext.py` (text to paths).
- New Stage lists: `DATA teams` v2, `DATA players` v3, `DATA rules`.
- New menu screens: teamsel, teamsel_cpu, versus, match, mpause, subs, box, endgame, rosters.
- New setting: **Auto subs**.
- PLAY NOW tab: PLAY NOW, CPU VS CPU, TEAM SELECT and GAME OPTIONS work. BLACKTOP is still "coming soon".
- The draw list has a per-item direction. Player and practice-player art are now one costume per pose.
- Phase 1 and Phase 3 tests were updated for the new PLAY tab and `players` v3.

## 5. Known issues
- **Load time is around the 5 s budget** (4.3–6.7 s headless, Phase 0 test failed at 6.73 s). It needs a real-browser measurement. If it is still over, the next cut is merging team label costumes (city, name and arrow: 90 costumes).
- **Assists are low** in CPU games (about 2–4 a team per 20 minutes; real NBA play is higher). Ball movement works, but most scores come off the dribble.
- **Fouls are high** (about 15 a team per 20 minutes, mostly reach-ins by the CPU).
- FPS figures are headless software rendering only. **No real-browser, real-GPU or controller play test** was done in this phase.
- BLACKTOP, online and season modes are not built (later phases).
