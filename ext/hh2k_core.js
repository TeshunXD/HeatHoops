// HEAT HOOPS 2K - Core extension (Phase 0 foundation + Phase 1 menu engine)
// Jockstar Games. Readable source. Unsandboxed TurboWarp extension.
//
// WHY THIS EXTENSION EXISTS (Rule 5)
//  1. Input: one action layer for keyboard + controller. Scratch's "key pressed" cannot see
//     Shift/Tab/Backspace reliably, cannot detect a press+release inside one frame, and has no
//     rebinding. Reading navigator.getGamepads() once per frame here replaces ~40 Gamepad-extension
//     blocks polled every frame in Scratch.  Fallback: Scratch "key pressed" blocks for WASD/arrows/
//     space/enter still work if this extension fails to load (see HUD sprite comment).
//  2. Saves: versioned save with backup copy, checksum, migration and failed-write handling needs
//     try/catch around localStorage, which Scratch blocks cannot do. No plain-Scratch fallback
//     exists for that; without this extension the game runs with saves off and says so.
//  3. Frame meter: performance.now() frame timing (Scratch's timer is 1-frame coarse).
//  4. Data files: parsed ONCE at load into maps, so game code never parses strings per frame.
//  5. Menu engine (Phase 1, ext/hh2k_menu.js, pasted in at build time): one data-driven state machine for
//     every screen (back stack, remembered focus, key repeat, mouse hit-tests). It outputs a draw list of
//     costume numbers; the HUD sprite still does all drawing with pen stamps. Reason it is JS, not blocks:
//     it must read the same-frame input state above, and a Scratch version would need list searches per
//     frame to walk the menu table. Measured cost: see REPORT.md (menu update + draw list, us per frame).
// Per-frame cost: one tick() call = 1 getGamepads() + a few array ops (benchmark in TESTS.md).
(function (Scratch) {
  'use strict';
  if (!Scratch.extensions.unsandboxed) throw new Error('HH2K Core must run unsandboxed');
  const vm = Scratch.vm;
  const runtime = vm.runtime;

  // ---------------- ACTION MAP (one input map for the whole game) ----------------
  // Each action: id, keyboard codes (KeyboardEvent.code), pad buttons (standard mapping), pad axis dirs.
  // Standard pad: 0 A,1 B,2 X,3 Y,4 LB,5 RB,6 LT,7 RT,8 Back,9 Start,10 LS,11 RS,12 Up,13 Down,14 Left,15 Right
  // Axes: 'L-' = left stick negative X etc. Format: [axisIndex, sign]
  const ACTIONS = [
    // id            keys                          buttons   axes
    ['MOVE_UP',      ['KeyW'],                     [],       [[1, -1]]],
    ['MOVE_DOWN',    ['KeyS'],                     [],       [[1, 1]]],
    ['MOVE_LEFT',    ['KeyA'],                     [],       [[0, -1]]],
    ['MOVE_RIGHT',   ['KeyD'],                     [],       [[0, 1]]],
    ['SPRINT',       ['ShiftLeft', 'ShiftRight'],  [7],      []],
    ['SHOOT',        ['Space'],                    [2],      []],
    ['PASS',         ['KeyE'],                     [0],      []],
    ['LOB',          ['KeyV'],                     [3],      []],
    ['BOUNCE',       ['KeyF'],                     [1],      []],
    ['DRIB_UP',      ['ArrowUp'],                  [],       [[3, -1]]],
    ['DRIB_DOWN',    ['ArrowDown'],                [],       [[3, 1]]],
    ['DRIB_LEFT',    ['ArrowLeft'],                [],       [[2, -1]]],
    ['DRIB_RIGHT',   ['ArrowRight'],               [],       [[2, 1]]],
    ['POST_UP',      ['KeyC'],                     [6],      []],
    ['CALL_PLAY',    ['KeyQ', 'Tab'],              [4],      []],
    ['ICON_PASS',    ['Digit1','Digit2','Digit3','Digit4','Digit5'], [5], []],
    ['PAUSE',        ['Escape'],                   [9],      []],
    // Menu actions (same physical keys, read by menu code only)
    ['MENU_UP',      ['ArrowUp', 'KeyW'],          [12],     [[1, -1]]],
    ['MENU_DOWN',    ['ArrowDown', 'KeyS'],        [13],     [[1, 1]]],
    ['MENU_LEFT',    ['ArrowLeft', 'KeyA'],        [14],     [[0, -1]]],
    ['MENU_RIGHT',   ['ArrowRight', 'KeyD'],       [15],     [[0, 1]]],
    ['CONFIRM',      ['Enter', 'NumpadEnter'],     [0],      []],
    ['BACK',         ['Backspace'],                [1],      []],
    ['TAB_LEFT',     ['KeyQ'],                     [4],      []],
    ['TAB_RIGHT',    ['KeyE'],                     [5],      []],
  ];
  const N = ACTIONS.length;
  const IDX = {}; ACTIONS.forEach((a, i) => { IDX[a[0]] = i; });
  const DEADZONE = 0.35;
  const CONTROLS_KEY = 'HeatHoops2K-Controls';

  let bindKeys, bindBtns, bindAxes;
  function resetBindings() {
    bindKeys = ACTIONS.map(a => a[1].slice());
    bindBtns = ACTIONS.map(a => a[2].slice());
    bindAxes = ACTIONS.map(a => a[3].map(x => x.slice()));
  }
  resetBindings();

  // keyboard state (filled by listeners, latched by tick)
  const keyDown = new Set();
  const keyHitSinceTick = new Set(); // catches press+release inside one frame
  const down = new Uint8Array(N), prev = new Uint8Array(N), hit = new Uint8Array(N), rel = new Uint8Array(N);
  let held = []; let heldSig = '';
  let device = 0; // 0 keyboard, 1 controller
  let padName = '';
  let prevButtons = [];
  let rebindTarget = -1; let rebindArmed = false; let rebindDev = -1; let rebindT0 = 0; // dev: -1 any, 0 key, 1 pad
  let frameId = 0; let anyHitNow = false; let padAnyDown = false;
  let meterOn = false; let dirty = true;   // frame meter: off for players, F3 toggles it (fps is measured either way)
  let lastKeyHit = '';

  const BLOCK_KEYS = new Set(['Space','Tab','Backspace','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','F3','F4','F2']);
  function isTyping(e) {
    const t = e.target; if (!t || !t.tagName) return false;
    return t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable;
  }
  function onKeyDown(e) {
    if (isTyping(e)) return;
    if (BLOCK_KEYS.has(e.code)) e.preventDefault();
    if (!keyDown.has(e.code)) keyHitSinceTick.add(e.code);
    keyDown.add(e.code);
  }
  function onKeyUp(e) { keyDown.delete(e.code); }
  function onBlur() { keyDown.clear(); }
  if (typeof document !== 'undefined') {
    document.addEventListener('keydown', onKeyDown, true);
    document.addEventListener('keyup', onKeyUp, true);
    window.addEventListener('blur', onBlur);
  }

  function readPads() {
    if (typeof navigator === 'undefined' || !navigator.getGamepads) return null;
    const pads = navigator.getGamepads();
    for (let i = 0; i < pads.length; i++) if (pads[i] && pads[i].connected) return pads[i];
    return null;
  }

  // ---------------- FRAME METER ----------------
  let lastT = 0, fps = 0, avgMs = 0, worstMs = 0, frames = 0, winStart = 0, winSum = 0, winWorst = 0;
  const now = () => (typeof performance !== 'undefined' ? performance.now() : Date.now());

  function frameStep() {
    const t = now(); frameId++;
    if (lastT) {
      const dt = t - lastT; frames++; winSum += dt; if (dt > winWorst) winWorst = dt;
      if (t - winStart >= 500) {
        const nf = Math.round(frames * 1000 / (t - winStart));
        const na = Math.round(winSum / frames * 10) / 10, nw = Math.round(winWorst * 10) / 10;
        if (nf !== fps || na !== avgMs || nw !== worstMs) { fps = nf; avgMs = na; worstMs = nw; if (meterOn) dirty = true; }
        frames = 0; winSum = 0; winWorst = 0; winStart = t; meterWindow();
      }
    } else winStart = t;
    lastT = t;

    // F-keys handled by the layer itself (debug keys, not rebindable)
    if (keyHitSinceTick.has('F3')) { meterOn = !meterOn; dirty = true; }
    if (keyHitSinceTick.has('F4')) startRebind(IDX.SHOOT, -1);
    if (keyHitSinceTick.has('F2')) { resetBindings(); saveControls(); rebindTarget = -1; dirty = true; }

    const pad = readPads();
    const nm = pad ? pad.id : '';
    if (nm !== padName) { padName = nm; dirty = true; }
    const btns = pad ? pad.buttons.map(b => (b.pressed || b.value > 0.5) ? 1 : 0) : [];
    const axes = pad ? pad.axes : [];
    lastAxes = axes;

    // rebind mode: next NEW key or button becomes the binding for the target action
    if (rebindTarget >= 0) {
      if (!rebindArmed) { rebindArmed = true; }
      else if (t - rebindT0 > 5000) { finishRebind(); }               // nothing pressed for 5 s: cancel, keep old binding
      else {
        let k = null; keyHitSinceTick.forEach(c => { if (!k && !/^F[234]$/.test(c)) k = c; });
        let b = -1; for (let i = 0; i < btns.length; i++) if (btns[i] && !prevButtons[i]) { b = i; break; }
        if (k && rebindDev !== 1) { bindKeys[rebindTarget] = [k]; finishRebind(); }
        else if (b >= 0 && rebindDev !== 0) { bindBtns[rebindTarget] = [b]; finishRebind(); }
      }
    }

    let anyKey = keyDown.size > 0 || keyHitSinceTick.size > 0;
    anyHitNow = false; keyHitSinceTick.forEach(c => { if (!/^F\d+$/.test(c)) anyHitNow = true; });
    for (let i = 0; i < btns.length; i++) if (btns[i] && !prevButtons[i]) anyHitNow = true;
    padAnyDown = btns.some(x => x);
    let anyPad = btns.some(x => x) || axes.some(v => Math.abs(v) > DEADZONE);
    if (anyPad && device !== 1) { device = 1; dirty = true; }
    else if (anyKey && !anyPad && device !== 0) { device = 0; dirty = true; }

    for (let i = 0; i < N; i++) {
      let d = 0;
      const ks = bindKeys[i];
      for (let j = 0; j < ks.length; j++) if (keyDown.has(ks[j]) || keyHitSinceTick.has(ks[j])) { d = 1; break; }
      if (!d) { const bs = bindBtns[i]; for (let j = 0; j < bs.length; j++) if (btns[bs[j]]) { d = 1; break; } }
      if (!d) { const as = bindAxes[i]; for (let j = 0; j < as.length; j++) { const v = axes[as[j][0]] || 0; if (v * as[j][1] > DEADZONE) { d = 1; break; } } }
      prev[i] = down[i]; down[i] = d; hit[i] = d && !prev[i] ? 1 : 0; rel[i] = !d && prev[i] ? 1 : 0;
    }
    // A press+release inside one frame still counts as a hit this frame
    keyHitSinceTick.forEach(c => { for (let i = 0; i < N; i++) if (bindKeys[i].indexOf(c) >= 0) hit[i] = 1; lastKeyHit = c; });
    keyHitSinceTick.clear();
    prevButtons = btns;

    const h = []; for (let i = 0; i < N; i++) if (down[i] || hit[i]) h.push(i);
    const sig = h.join(',');
    if (sig !== heldSig) { held = h; heldSig = sig; }
    if (ready) menuUpdate();
  }
  // The Scratch sequencer re-runs yielding loops many times per frame when nothing requested a redraw.
  // tick() asks for a redraw so the HUD loop runs ONCE per frame instead of spinning (measured: see TESTS.md).
  let sampledThisFrame = false;
  runtime.on('BEFORE_EXECUTE', () => { sampledThisFrame = false; });
  let loops = 0;
  function tick() {
    loops++;
    if (!sampledThisFrame) { sampledThisFrame = true; frameStep(); }
    runtime.requestRedraw();
  }
  function startRebind(i, dev) { rebindTarget = i; rebindDev = dev; rebindArmed = false; rebindT0 = now(); dirty = true; }
  function finishRebind() { rebindTarget = -1; rebindArmed = false; rebindDev = -1; saveControls(); swallow = true; dirty = true; }

  // ---------------- SAVE SYSTEM (versioned, shared by all modes) ----------------
  const SAVE_KEY = 'HeatHoops2K-Save';
  const BAK_KEY = SAVE_KEY + '.bak';
  const LEGACY_KEY = 'extensions.turbowarp.org/local-storage:HeatHoops-Save'; // old build (sv 4)
  const FORMAT_VERSION = 1;
  // Top-level migrations: MIGRATE[v] turns a version-v save into v+1. Add entries, never edit old ones.
  const MIGRATE = { /* 1: s => { ...; s.version = 2; return s; } */ };
  // Per-section migrations: SECTION_MIGRATE[name][v] -> v+1
  const SECTION_MIGRATE = { system: {}, settings: {} };
  let save = null; let saveStatus = 'NOT LOADED'; let pendingWrite = false;

  function store() { try { return globalThis.localStorage || null; } catch (e) { return null; } }
  function checksum(str) { let h = 2166136261 >>> 0; for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; } return h.toString(16); }
  function wrap(obj) { const body = JSON.stringify(obj); return JSON.stringify({ hh2k: 1, sum: checksum(body), body }); }
  function unwrap(text) {
    if (!text) return null;
    try { const o = JSON.parse(text); if (!o || o.hh2k !== 1 || checksum(o.body) !== o.sum) return null;
      const s = JSON.parse(o.body); return (s && typeof s.version === 'number' && s.sections) ? s : null; } catch (e) { return null; }
  }
  function fresh() { return { format: 'HH2K', version: FORMAT_VERSION, created: Date.now(), sections: { system: { v: 1, data: { boots: 0 } } } }; }
  function migrate(s) {
    while (s.version < FORMAT_VERSION) { const f = MIGRATE[s.version]; if (!f) throw new Error('no migration from ' + s.version); s = f(s); }
    for (const name in s.sections) {
      const sec = s.sections[name], table = SECTION_MIGRATE[name] || {};
      while (table[sec.v]) { sec.data = table[sec.v](sec.data); sec.v++; }
    }
    return s;
  }
  function loadSave() {
    const st = store();
    if (!st) { save = fresh(); saveStatus = 'NO STORAGE'; return; }
    let main = null, bak = null, raw = null;
    try { raw = st.getItem(SAVE_KEY); main = unwrap(raw); bak = unwrap(st.getItem(BAK_KEY)); } catch (e) {}
    if (main) { save = migrate(main); saveStatus = 'OK'; }
    else if (bak) { save = migrate(bak); saveStatus = 'RESTORED FROM BACKUP'; if (raw) keepCorrupt(st, raw); }
    else { if (raw) keepCorrupt(st, raw); save = fresh(); saveStatus = raw ? 'CORRUPT KEPT, NEW SAVE' : 'NEW'; }
    importLegacy(st);
  }
  function keepCorrupt(st, raw) { try { st.setItem(SAVE_KEY + '.corrupt-' + Date.now(), raw); } catch (e) {} }
  // Old Heat Hoops save is COPIED (read-only) into section legacy_v4. The old key is never written or removed.
  function importLegacy(st) {
    if (save.sections.legacy_v4) return;
    try { const t = st.getItem(LEGACY_KEY); if (!t) return; const o = JSON.parse(t);
      if (o && o.data && typeof o.data === 'object') save.sections.legacy_v4 = { v: 1, data: o.data, imported: Date.now() };
    } catch (e) {}
  }
  function writeSave() {
    const st = store(); if (!st || !save) { saveStatus = 'NO STORAGE'; return false; }
    save.written = Date.now();
    let text; try { text = wrap(save); } catch (e) { saveStatus = 'WRITE FAILED'; pendingWrite = true; return false; }
    try {
      const cur = st.getItem(SAVE_KEY);
      if (cur && unwrap(cur)) st.setItem(BAK_KEY, cur); // previous good copy becomes the backup
      st.setItem(SAVE_KEY, text);
      if (st.getItem(SAVE_KEY) !== text) throw new Error('verify failed');
      saveStatus = 'OK'; pendingWrite = false; return true;
    } catch (e) { saveStatus = 'WRITE FAILED'; pendingWrite = true; return false; } // nothing deleted; retried next save
  }
  function section(name) { if (!save) loadSave(); if (!save.sections[name]) save.sections[name] = { v: 1, data: {} }; return save.sections[name].data; }

  let bindVer = 0;   // bumped on every binding change (hint bar cache key)
  function saveControls() {
    bindVer++;
    const st = store(); if (!st) return;
    try { st.setItem(CONTROLS_KEY, JSON.stringify({ v: 1, keys: bindKeys, btns: bindBtns })); } catch (e) {}
  }
  function loadControls() {
    const st = store(); if (!st) return;
    try { const o = JSON.parse(st.getItem(CONTROLS_KEY) || 'null');
      if (o && o.v === 1 && o.keys && o.keys.length === N && o.btns.length === N) { bindKeys = o.keys; bindBtns = o.btns; } } catch (e) {}
  }

  // ---------------- DATA FILES (one per system, parsed once) ----------------
  // Stage lists named "DATA <file>". Row 1 = header "#v<version>|field|field...". Rows = "key|value|value".
  const DATA = {};
  function loadData() {
    const stage = runtime.getTargetForStage(); if (!stage) return;
    for (const id in stage.variables) {
      const v = stage.variables[id]; if (v.type !== 'list' || v.name.indexOf('DATA ') !== 0) continue;
      const file = v.name.slice(5); const rows = v.value; const head = String(rows[0] || '').split('|');
      const map = {}; const fields = head.slice(1);
      for (let r = 1; r < rows.length; r++) { const p = String(rows[r]).split('|'); const o = {}; fields.forEach((f, i) => { o[f] = p[i + 1]; }); map[p[0]] = o; }
      DATA[file] = { version: head[0], fields, rows: map, count: rows.length - 1 };
    }
  }

  let ready = false;
  function init() {
    if (ready) return; ready = true;
    loadControls(); loadData(); loadSave(); menuInit();
    const sys = section('system'); sys.boots = (+sys.boots || 0) + 1; const loadStatus = saveStatus; if (writeSave()) saveStatus = loadStatus;
    dirty = true;
  }

//@@MENU@@
//@@GAME@@
//@@SHOOT@@
//@@MATCH@@

  class HH2KCore {
    getInfo() {
      const acts = ACTIONS.map(a => a[0]);
      return {
        id: 'hh2kcore', name: 'HH2K Core', color1: '#d8202a',
        blocks: [
          { opcode: 'init', blockType: 'command', text: 'init core' },
          { opcode: 'tick', blockType: 'command', text: 'frame tick' },
          { opcode: 'isDown', blockType: 'Boolean', text: '[A] down?', arguments: { A: { type: 'string', menu: 'acts', defaultValue: 'SHOOT' } } },
          { opcode: 'isHit', blockType: 'Boolean', text: '[A] pressed this frame?', arguments: { A: { type: 'string', menu: 'acts', defaultValue: 'CONFIRM' } } },
          { opcode: 'isReleased', blockType: 'Boolean', text: '[A] released this frame?', arguments: { A: { type: 'string', menu: 'acts', defaultValue: 'SHOOT' } } },
          { opcode: 'heldCount', blockType: 'reporter', text: 'held action count' },
          { opcode: 'heldIndex', blockType: 'reporter', text: 'held action # [I]', arguments: { I: { type: 'number', defaultValue: 1 } } },
          { opcode: 'device', blockType: 'reporter', text: 'device (0 keys, 1 pad)' },
          { opcode: 'hudDirty', blockType: 'Boolean', text: 'hud changed?' },
          { opcode: 'meterOn', blockType: 'Boolean', text: 'meter on?' },
          { opcode: 'rebinding', blockType: 'Boolean', text: 'rebinding?' },
          { opcode: 'fps', blockType: 'reporter', text: 'fps' },
          { opcode: 'avgMs', blockType: 'reporter', text: 'frame ms' },
          { opcode: 'worstMs', blockType: 'reporter', text: 'worst frame ms' },
          { opcode: 'rebind', blockType: 'command', text: 'rebind [A] to next input', arguments: { A: { type: 'string', menu: 'acts', defaultValue: 'SHOOT' } } },
          { opcode: 'resetControls', blockType: 'command', text: 'reset controls' },
          { opcode: 'binding', blockType: 'reporter', text: 'binding of [A]', arguments: { A: { type: 'string', menu: 'acts', defaultValue: 'SHOOT' } } },
          { opcode: 'saveGet', blockType: 'reporter', text: 'save [S] . [K]', arguments: { S: { type: 'string', defaultValue: 'system' }, K: { type: 'string', defaultValue: 'boots' } } },
          { opcode: 'saveSet', blockType: 'command', text: 'save [S] . [K] = [V]', arguments: { S: { type: 'string', defaultValue: 'system' }, K: { type: 'string', defaultValue: 'x' }, V: { type: 'string', defaultValue: '0' } } },
          { opcode: 'saveWrite', blockType: 'command', text: 'write save' },
          { opcode: 'saveStatus', blockType: 'reporter', text: 'save status' },
          { opcode: 'saveOk', blockType: 'Boolean', text: 'save ok?' },
          { opcode: 'legacyFound', blockType: 'Boolean', text: 'old Heat Hoops save found?' },
          { opcode: 'data', blockType: 'reporter', text: 'data [F] [K] [P]', arguments: { F: { type: 'string', defaultValue: 'court' }, K: { type: 'string', defaultValue: 'length_ft' }, P: { type: 'string', defaultValue: 'value' } } },
          { opcode: 'drawCount', blockType: 'reporter', text: 'draw count' },
          { opcode: 'drawC', blockType: 'reporter', text: 'draw costume # [I]', arguments: { I: { type: 'number', defaultValue: 1 } } },
          { opcode: 'drawX', blockType: 'reporter', text: 'draw x # [I]', arguments: { I: { type: 'number', defaultValue: 1 } } },
          { opcode: 'drawY', blockType: 'reporter', text: 'draw y # [I]', arguments: { I: { type: 'number', defaultValue: 1 } } },
          { opcode: 'drawD', blockType: 'reporter', text: 'draw direction # [I]', arguments: { I: { type: 'number', defaultValue: 1 } } },
          { opcode: 'drawTinted', blockType: 'Boolean', text: 'draw list tinted?' },
          { opcode: 'drawFx', blockType: 'Boolean', text: 'brightness changes at # [I]?', arguments: { I: { type: 'number', defaultValue: 1 } } },
          { opcode: 'drawB', blockType: 'reporter', text: 'draw brightness' },
          { opcode: 'backdrop', blockType: 'reporter', text: 'backdrop #' },
          { opcode: 'sfx', blockType: 'reporter', text: 'take sound #' },
          { opcode: 'sfxVol', blockType: 'reporter', text: 'sound volume' },
          { opcode: 'redrawBegin', blockType: 'command', text: 'redraw begin' },
          { opcode: 'redrawEnd', blockType: 'command', text: 'redraw end' },
          { opcode: 'warming', blockType: 'Boolean', text: 'warm-up redraw?' },
          { opcode: 'dataCount', blockType: 'reporter', text: 'data [F] rows', arguments: { F: { type: 'string', defaultValue: 'teams' } } },
        ],
        menus: { acts: { acceptReporters: true, items: acts } },
      };
    }
    init() { init(); }
    tick() { tick(); }
    isDown({ A }) { const i = IDX[A]; return i >= 0 && !!down[i]; }
    isHit({ A }) { const i = IDX[A]; return i >= 0 && !!hit[i]; }
    isReleased({ A }) { const i = IDX[A]; return i >= 0 && !!rel[i]; }
    heldCount() { return held.length; }
    heldIndex({ I }) { const v = held[(I | 0) - 1]; return v === undefined ? 0 : v + 1; }
    device() { return device; }
    hudDirty() { const d = dirty; dirty = false; if (d) render(); return d; }
    drawCount() { return DN; }
    drawC({ I }) { return DC[(I | 0) - 1] || 1; }
    drawX({ I }) { return DX[(I | 0) - 1] || 0; }
    drawY({ I }) { return DY[(I | 0) - 1] || 0; }
    drawD({ I }) { return DD[(I | 0) - 1] || 90; }
    drawTinted() { return DT; }
    drawFx({ I }) { return drawFx(I | 0); }
    drawB() { return fxB; }
    backdrop() { return BG; }
    sfx() { const n = sfxPending; sfxPending = 0; return n; }
    sfxVol() { return sfxVolume(); }
    redrawBegin() { redrawBegin(); }
    redrawEnd() { redrawEnd(); }
    warming() { return warm; }
    meterOn() { return meterOn; }
    rebinding() { return rebindTarget >= 0; }
    fps() { return fps; } avgMs() { return avgMs; } worstMs() { return worstMs; }
    rebind({ A }) { const i = IDX[A]; if (i >= 0) startRebind(i, -1); }
    resetControls() { resetBindings(); saveControls(); dirty = true; }
    binding({ A }) { const i = IDX[A]; if (i === undefined) return ''; return bindKeys[i].join('/') + ' | ' + bindBtns[i].map(b => 'B' + b).join('/'); }
    saveGet({ S, K }) { const v = section(String(S))[String(K)]; return v === undefined ? '' : v; }
    saveSet({ S, K, V }) { section(String(S))[String(K)] = V; }
    saveWrite() { writeSave(); }
    saveStatus() { return saveStatus; }
    saveOk() { return saveStatus === 'OK' || saveStatus === 'NEW' || saveStatus === 'RESTORED FROM BACKUP' || saveStatus === 'CORRUPT KEPT, NEW SAVE'; }
    legacyFound() { return !!(save && save.sections.legacy_v4); }
    data({ F, K, P }) { const f = DATA[String(F)]; if (!f) return ''; const r = f.rows[String(K)]; if (!r) return ''; const v = r[String(P)]; return v === undefined ? '' : v; }
    dataCount({ F }) { const f = DATA[String(F)]; return f ? f.count : 0; }
  }
  // test hook (read-only handle for automated tests)
  globalThis.__HH2K = { ACTIONS, IDX, get save() { return save; }, writeSave, loadSave, tick, get status() { return saveStatus; }, get fps() { return fps; }, get avgMs() { return avgMs; }, get worstMs() { return worstMs; }, get device() { return device; }, get meterOn() { return meterOn; }, frameStep, get loops() { return loops; }, binding: i => bindKeys[i].concat(bindBtns[i].map(b => 'B' + b)), get held() { return held; }, DATA,
    menu: { get stack() { return stack.map(e => e.id); }, get top() { return top(); }, mem, get frameId() { return frameId; },
      get lastActFrame() { return lastActFrame; }, get lastDrawFrame() { return lastDrawFrame; }, get lastDrawDoneFrame() { return lastDrawDoneFrame; }, get actDrawnFrame() { return actDrawnFrame; },
      get missing() { return Array.from(missing); }, get warmMs() { return warmMs; }, get warmingUp() { return warm || warmBg > 0; }, get drawWorstAll() { return drawWorstAll; }, resetDrawWorst: () => { drawWorstAll = 0; }, get drawCount() { return DN; }, get backdrop() { return BG; }, get rebinding() { return rebindTarget; },
      draw: () => Array.from({ length: DN }, (_, i) => [DC[i], DX[i], DY[i], DD[i], DB[i]]), costumeKey: n => Object.keys(COS).find(k => COS[k].n === n),
      optIndex, SCREENS, hudSize: () => runtime.targets.find(t => t.sprite && t.sprite.name === 'HUD').size,
      game: { P, ball, CT, MV, get user() { return P[user]; }, get stamina() { return stamina; }, get gassed() { return gassed; }, get sprinting() { return sprinting; },
        get oob() { return oob; }, get cam() { return [camX, camY]; }, lockCam: (x, y) => { camLock = x === null ? null : [x, y]; if (camLock) { camX = x; camY = y; } }, get cost() { return gameCost; }, costBench: () => { const t0 = now(); for (let i = 0; i < 1000; i++) gameUpdate(); return (now() - t0); },
        get drawn() { return lastDrawnPlayers; }, setStamina: v => { stamina = v; }, place: (x, y) => { const u = P[user]; u.x = x; u.y = y; u.vx = 0; u.vy = 0; },
        // Phase 3 shooting hooks
        get stats() { return Object.assign({}, stats); }, get lastShot() { return lastShot; }, get ballState() { return ballState; }, get act() { return act && { kind: act.kind, type: act.type, mv: act.mv, t: act.t, target: act.target, meter: act.meter, released: act.released }; },
        get handSide() { return handSide; }, get lastMove() { return lastMove; }, get combo() { return comboCount; }, setSeed: v => { seed = v >>> 0; }, SH, SCF, MOV, RT,
        pickShot: (ix, iy, mag) => pickShot(P[user], ix, iy, mag), isThree, coverage: (x, y) => coverage(x, y), giveBall: () => { ballState = 'held'; ballOwner = user; act = null; },
        moveOther: (i, x, y) => { P[i].x = x; P[i].y = y; }, face: a => { P[user].face = a; }, setVel: (vx, vy) => { P[user].vx = vx; P[user].vy = vy; },
        startFreeThrow: () => startFreeThrow(), get fb() { return { type: fbT > 0 ? fbType : 0, timing: fbT > 0 ? fbTiming : 0, cov: fbT > 0 ? fbCov : 0, res: resT > 0 ? resC : 0, move: mvnT > 0 ? mvnC : 0 }; } }, get hot() { return HOT.length; }, menuUpdateCost: () => { const t0 = now(); for (let i = 0; i < 1000; i++) menuUpdate(); return (now() - t0); },
      match: MATCH_HOOKS,
      renderCost: () => { const t0 = now(); for (let i = 0; i < 200; i++) render(); return (now() - t0) / 200; } } };
  Scratch.extensions.register(new HH2KCore());
})(Scratch);
