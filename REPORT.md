# HEAT HOOPS 2K: Phase 0 report (audit + foundation)

## 1. Audit of the old build (Heat_Hoops_MyCOURT.sb3, out97)

| Item | Measured | Why it hurts | Fix in the remake |
|---|---|---|---|
| File size | **65.3 MB** (.sb3) | Slow load and lots of memory. It is too big to upload back into a chat. | The new Phase 0 file is 33 KB. The budget for later phases is under 30 MB. |
| Costumes | **6,662** (MyCareer 2,796 · Exhibition Engine 1,854 · HH Team 1,402) | Every costume is decoded and kept in memory, and switching costumes by name is a lookup. | Reuse layers and recolour them with effects. Costume numbers are constants and are never looked up by name. |
| Soundtrack | **20.4 MB** of base64 audio stored in the list `HHM AUDIO` (Soundtrack sprite) | It sits inside project.json, so it is parsed as text on every load. This is the single biggest load cost. | Use real sound assets, compressed. |
| Rasters hidden in SVGs | **989 of 5,688 SVGs** wrap a bitmap `<image>`. The largest are crowd art of about 320 KB each. | Scaling a bitmap inside an SVG blurs it, which is the main reason the **resolution looks wrong**. The camera also scales costumes. | Vector art drawn at the size it is shown, at a fixed 1:1 scale, with no camera zoom of art. |
| Custom extensions | 7 inline extensions: hhengine 261 KB, hhteamx 274 KB, hhsavex 47 KB, hhcareerx 415 KB, hhpadx 19 KB, hhmusic 49 KB, hhnet 151 KB. Plus Gamepad and Local Storage from turbowarp.org. | About 1.2 MB of JS is compiled at load. Pad, music and net all hook in every frame, even offline. | One small core extension (25 KB of source). Online sleeps until it is needed (Phase 7). |
| Slowest scripts (static scan) | Team Select: 336 blocks, 18 pen-stamp blocks, redraws in a forever loop. Menu: 13 forever loops. Features: 8. Play Now: 8. | Several menus run forever loops at the same time and redraw while nothing changes. That is the "laggy menu" feel. | One renderer per screen. Redraw only on the dirty flag. |
| Busy-loop finding (new) | A forever loop that never draws runs **many times per frame**, because the Scratch sequencer repeats it until the frame budget is used up. In this test the counter read 709,000 "frames" per second. | It burns CPU and battery for nothing. The old menus do this too. | `frame tick` asks for a redraw, so the loop runs **once per frame**. Measured: 63 iterations in 1 s. |

Limits of this audit: the per-script cost is a static scan, not a profile of the old build running. I did not run the old .sb3.

## 2. What I reused from the old build, and why
- **The old save:** it is read only, never written. The new save copies the old `HeatHoops-Save` data (sv 4) into the section `legacy_v4`. The old key is left untouched, which a test confirms.
- **No art or code was reused yet.** Teams, rosters and ratings will be checked and moved over into `DATA teams` / `DATA players` in Phase 4, when the game first uses them.

## 3. The new project (Heat_Hoops_2K_Phase0.sb3)
- **Settings:** 640x480, 60 FPS, HQ pen on, interpolation off. These are stored in the TurboWarp config comment.
- **Screen:** an empty black screen. **F3** shows the frame meter (FPS, average ms, worst ms), the boot count and the save state. The screen lists every action you are pressing and whether the input is keyboard or controller.
- **One renderer:** a hidden HUD sprite pen-stamps pre-rendered SVG labels and digit costumes. It redraws only when something changes.
- **Input layer** (extension `hh2kcore`):
    - One action map with 25 actions, covering the game controls from the 2K table and the menu actions.
    - Keyboard uses `KeyboardEvent.code`, so Shift, Tab, Backspace and Esc work.
    - The controller reads the standard mapping once per frame, with a 0.35 stick deadzone.
    - A tap that is pressed and released inside one frame still counts.
    - Rebinding works for keys and buttons (F4 rebinds SHOOT, F2 resets). Bindings are saved in `HeatHoops2K-Controls`.
    - Blocks: `[action] down?`, `pressed this frame?`, `released this frame?`, `device`, `rebind`, `binding of`.
- **Saves:**
    - Key `HeatHoops2K-Save`. The save has a format version, sections that each carry their own version, migration tables, a checksum, a `.bak` copy of the previous good save, a `.corrupt-<time>` copy of anything unreadable, and a check after each write.
    - If a write fails, the save is reported as WRITE FAILED and nothing is deleted.
- **Data files:** Stage lists named `DATA court|teams|players|badges|anims|menus|venues`. Row 1 is a header (`#v1|fields`), and each later row is `key|values`. The extension parses them once at load. `DATA court` already holds the court geometry for Phase 2.
- **Why the controller is read inside the core extension and not through the Gamepad extension blocks:** one `getGamepads()` call per frame plus rebinding was simpler and cheaper than polling about 40 Gamepad blocks in Scratch every frame. If you want the official Gamepad extension anyway, tell me.

## 4. Tests: automated, in the real TurboWarp runtime (packaged HTML, headless Chrome)
**29 of 29 passed.** Scripts: `test/run_tests.py`; results: `test/results.json`.
- **Startup and display:**
    - Loads with no errors in 0.34 s from a local server.
    - The canvas is 640x480.
- **Frame rate** (headless Chrome, whose clock runs at about 62–63 Hz):
    - Idle: 62–63 FPS, 16 ms average, worst frame 16–20 ms.
    - The same while keys are held.
- **Speed of the input layer:**
    - Input costs 1.4 µs per frame.
    - The HUD loop runs once per frame.
- **Keyboard:**
    - W + Shift + Space show the right actions.
    - Tab, Backspace and Esc map to CALL_PLAY, BACK and PAUSE.
    - A tap inside one frame is seen on the very next VM frame, for exactly one frame.
- **Controller** (simulated with a mocked `navigator.getGamepads`):
    - X + RT + left stick show the right actions, and the device label switches.
    - The deadzone ignores stick drift.
    - Rebinding to the Y button works.
- **Meter and rebinding:**
    - F3 toggles the meter.
    - F4 rebinds SHOOT to K.
    - Bindings survive a reload.
- **Saves:**
    - The boot count goes 1, then 2, so the save survives a reload.
    - The backup copy is written.
    - A corrupt main save is restored from the backup, and the corrupt copy is kept.
    - A write that fails with a quota error leaves the old save untouched.
    - The old save is imported as a copy.
- The data files are parsed at load.

## 5. NOT tested, still to check
- The project has **not been opened in the TurboWarp editor or on your site**; it was only run as packaged HTML.
- **No real controller** was used; the controller was simulated.
- **No mid-range laptop** was used; the FPS numbers come from headless Chrome, whose frame rate differs a little from a real screen.
- In the editor, the browser may grab F3 or F4 when the focus is outside the stage. Click the stage first.

## 6. Changelog
- New project from scratch: config, HUD renderer, `hh2kcore` extension (input, frame meter, save, data), and 7 data-file lists.
- Fixed during testing:
    - The idle busy-loop: input is now sampled once per real frame.
    - The boot write hid a restored-from-backup status.
    - The meter label and its number overlapped.

## 7. Next
Phase 1, the menu shell, built on this input layer and save system.
