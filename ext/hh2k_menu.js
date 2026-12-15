  // ===================== MENU ENGINE (Phase 1) =====================
  // This file is pasted into hh2k_core.js by gen/build.py (at the //@@MENU@@ marker), so it shares the
  // input layer's state directly (down/hit arrays, bindings, device, save, DATA).
  //
  // ONE engine runs every screen. Screens come from "DATA menus", settings from "DATA options",
  // control names from "DATA controls". Adding a screen = adding a data row (plus its labels, which
  // gen/build.py pre-renders from the same rows).
  //
  // Output: a DRAW LIST (costume number, x, y). The HUD sprite pen-stamps it in one pass, and only when
  // something changed (dirty flag). Every costume key is resolved to a costume NUMBER once at load,
  // so nothing looks up a costume by name or parses a string while the menus run.
  //
  // Same-frame rule: frameStep() samples input -> menuUpdate() changes state and sets dirty ->
  // the HUD's "hud changed?" builds the draw list and the HUD stamps it, all inside ONE VM frame.

  let COS = {};                        // costume key -> { n: costume number, w: width in px, b: stamp brightness }
  let NCOS = 0;                        // HUD costume count (the warm-up stamps each one once)
  const missing = new Set();           // keys the engine asked for that the build did not render (tested: must stay empty)
  // Load time: every costume costs one SVG image decode when the project loads (~4-5 ms each), so the build shares
  // costumes where it can, and the engine maps the extra keys onto them here, once:
  //  - identical art (e.g. k:Enter / k:NumpadEnter, run frames 0 and 2): ONE costume named 'key1=key2=...@width';
  //  - colour variants (TINT, same table as gen/build.py): 'rowk:X' (black text) = 'row:X' (white) stamped with
  //    Scratch's brightness effect at -100 (every pixel's colour -> black, alpha untouched: pixel-exact).
  const TINT = { 'rowk:': ['row:', -100], 'valk:': ['val:', -100], 'rsk:': ['rs:', -100], 'prk:': ['pr:', -100] };
  function loadCostumes() {
    const t = runtime.targets.find(x => x.isOriginal && !x.isStage && x.sprite && x.sprite.name === 'HUD');
    if (!t) return;
    COS = {}; NCOS = t.sprite.costumes.length;
    t.sprite.costumes.forEach((c, i) => {
      const k = c.name.lastIndexOf('@'), w = k < 0 ? 0 : +c.name.slice(k + 1);
      for (const key of (k < 0 ? c.name : c.name.slice(0, k)).split('=')) COS[key] = { n: i + 1, w, b: 0 };
    });
    for (const a in TINT) {
      const [base, b] = TINT[a];
      for (const key of Object.keys(COS)) if (key.startsWith(base) && COS[key].b === 0) COS[a + key.slice(base.length)] = { n: COS[key].n, w: COS[key].w, b };
    }
  }

  // ---------- draw list ----------
  const MAXD = 4096;                   // >= the costume count: the warm-up stamps every costume once
  const DC = new Float64Array(MAXD), DX = new Float64Array(MAXD), DY = new Float64Array(MAXD), DD = new Float64Array(MAXD);   // DD: stamp direction (90 = as authored)
  const DB = new Float64Array(MAXD);   // DB: stamp brightness effect (0 = as authored; TINT aliases)
  let DN = 0, BG = 1, DT = false;      // DT: the list has a tinted stamp (the HUD then runs its effect-setting loop)
  function S(key, x, y) {
    const c = COS[key];
    if (!c) { missing.add(key); return 0; }
    if (DN < MAXD) { DC[DN] = c.n; DX[DN] = Math.round(x); DY[DN] = Math.round(y); DD[DN] = 90; DB[DN] = c.b; if (c.b) DT = true; DN++; }
    return c.w;
  }
  function W(key) { const c = COS[key]; return c ? c.w : 0; }

  // ---------- data ----------
  const SCREENS = {}, OPTS = {}, CTRL_LABEL = [];
  function buildScreens() {
    const f = DATA.menus;
    if (f) for (const id in f.rows) {
      const r = f.rows[id];
      const items = String(r.items || '').split(';').filter(Boolean).map(s => {
        if (s.indexOf('opt:') === 0) return { opt: s.slice(4), label: '' };
        const k = s.indexOf('>');
        return k < 0 ? { label: s, action: '' } : { label: s.slice(0, k), action: s.slice(k + 1) };
      });
      SCREENS[id] = { id, title: r.title || '', kind: r.kind || '', items, back: r.back || '' };
    }
    const o = DATA.options;
    if (o) for (const k in o.rows) {
      const r = o.rows[k];
      OPTS[k] = { key: k, label: r.label, values: String(r.values).split(';'), def: +r.default || 0 };
    }
    for (const id in SCREENS) for (const it of SCREENS[id].items) if (it.opt && OPTS[it.opt]) it.label = OPTS[it.opt].label;
    const c = DATA.controls;
    for (let i = 0; i < N; i++) CTRL_LABEL[i] = (c && c.rows[ACTIONS[i][0]]) ? c.rows[ACTIONS[i][0]].label : ACTIONS[i][0];
  }

  // ---------- settings (save section "settings", shared by every mode) ----------
  function optIndex(key) {
    const o = OPTS[key]; if (!o) return 0;
    const v = section('settings')[key];
    const n = (v === undefined || v === '') ? o.def : (v | 0);
    return Math.max(0, Math.min(o.values.length - 1, n));
  }
  function setOpt(key, i) {
    const o = OPTS[key]; if (!o) return;
    i = Math.max(0, Math.min(o.values.length - 1, i));
    if (i === optIndex(key)) return false;
    section('settings')[key] = i; writeSave(); dirty = true; return true;
  }
  const reducedMotion = () => optIndex('reduced_motion') === 1;
  function sfxVolume() { return Math.round(optIndex('vol_master') * optIndex('vol_sfx')); } // 0..10 x 0..10 -> 0..100

  // ---------- screen stack + per-screen memory ----------
  let stack = [];
  const mem = {};
  function memOf(id) { return mem[id] || (mem[id] = { focus: 0, scroll: 0, tab: 0, col: 0 }); }
  const top = () => stack[stack.length - 1];
  let sfxPending = 0;
  function sfx(n) { sfxPending = n; }
  function go(id, extra) {
    stack.push(Object.assign({ id }, extra || {})); dirty = true;
    if (SCREENS[id] && SCREENS[id].kind === 'game') gameStart();
  }
  function back() {
    const s = top(); if (!s) return;
    if (stack.length > 1) { stack.pop(); sfx(3); dirty = true; return; }
    const b = SCREENS[s.id] && SCREENS[s.id].back;
    if (b) { stack = [{ id: b }]; sfx(3); dirty = true; }
  }
  function toTitle() { stack = [{ id: 'title' }]; dirty = true; }
  function selectProfile(n) {
    const p = section('profiles');
    if (!p['p' + n]) p['p' + n] = Date.now();   // create: never overwrites an existing profile
    p.active = n; p['p' + n + '_last'] = Date.now();
    writeSave(); go('home');
  }
  function runAction(it) {
    const a = it.action || '';
    sfx(2);
    if (a.indexOf('go:') === 0) go(a.slice(3));
    else if (a.indexOf('soon:') === 0) go('soon', { label: it.label, phase: a.slice(5) });
    else if (a.indexOf('profile:') === 0) selectProfile(+a.slice(8));
    else if (a === 'resume') { stack.pop(); dirty = true; }
    else if (a === 'quit') toTitle();
    else if (a === 'leave') { while (stack.length > 1 && top().id !== 'home') stack.pop(); dirty = true; }
    else if (a === 'reset') { resetBindings(); saveControls(); dirty = true; }
    else if (a === 'rematch') { stack.pop(); go('match'); }            // end of game: same two teams again
  }

  // ---------- held-direction repeat: 300 ms, then every 90 ms ----------
  const repAt = new Float64Array(N);
  let T = 0;
  function rep(name) {
    const i = IDX[name];
    if (hit[i]) { repAt[i] = T + 300; return true; }
    if (down[i] && T >= repAt[i]) { repAt[i] = Math.max(repAt[i] + 90, T - 45); return true; }
    return false;
  }
  const pressed = name => !!hit[IDX[name]];

  // ---------- mouse ----------
  let HOT = [];                       // clickable rects built by the last render
  let pmx = NaN, pmy = NaN, pmd = false;
  // A click shorter than one frame never shows up as "mouse down" when the frame samples it,
  // so a press on the stage canvas is latched here (same idea as keyboard taps).
  let clickLatched = false;
  if (typeof document !== 'undefined') document.addEventListener('mousedown', e => { if (e.target && e.target.tagName === 'CANVAS') clickLatched = true; }, true);
  function mouseStep() {
    const m = runtime.ioDevices && runtime.ioDevices.mouse; if (!m) return;
    const mx = m.getScratchX(), my = m.getScratchY(), md = m.getIsDown();
    const moved = mx !== pmx || my !== pmy, click = (md && !pmd) || clickLatched;
    clickLatched = false;
    const first = isNaN(pmx);
    pmx = mx; pmy = my; pmd = md;
    if (first || (!moved && !click)) return;
    for (let i = HOT.length - 1; i >= 0; i--) {
      const h = HOT[i];
      if (mx < h.x0 || mx > h.x1 || my < h.y0 || my > h.y1) continue;
      if (click && h.c) { h.c(mx, my); return; }
      if (moved && h.h) { h.h(); return; }
      return;
    }
  }

  // ---------- 2K26 home + sub-menu layout (shared with gen/build.py hero_art / hub_art) ----------
  // Left text edges shared by the 2K26 screens (stage x): EDGE_A -296 (logo, tab row, Options title block),
  // EDGE_B -272 (hero, sub-menu title + list, Options column 1, bottom hint chips).
  // Costumes 'hero:<tab>' and 'hdet:<tab>:<n>' have their origin at the top-left of the text block; the pill inside
  // starts HERO_PILL / DET_PILL px below it, and the engine stamps the confirm chip centred at (PILL_CX, PILL_CY) in it.
  const EDGE_A = -296, EDGE_B = -272;
  const PILL_CX = 17, PILL_CY = 11, PILL_H = 24, CHIP_SLOT = 22;
  function pillChip(x, y) {             // confirm chip inside a pill (redraw only): compact 'pc:' chip, else the normal chip if it fits
    const k = chipKey('CONFIRM'), c = COS['pc:' + k] ? 'pc:' + k : k;
    if (W(c) <= CHIP_SLOT + 2) S(c, x + PILL_CX, y - PILL_CY);
  }
  const TAB_Y = 178, HERO_X = EDGE_B, HERO_Y = 55, HERO_PILL = 107;               // tab text centre 62 px from the top; hero at 185 px
  const HUB_X = EDGE_B, HUB_Y0 = 116, HUB_DY = 30, HUB_PX1 = -120;               // list rows 124 + 30n px from the top; panel x 31..200
  const DET_X = -140, DET_Y = 67, DET_PILL = 116, DET_W = 250;                    // detail title on list row 3 (184 px), straddling the panel edge
  const PROF_X = [-200, 0, 200], PROF_Y = -11;      // card centres: 180x280 cards centred between the title and the hints
  const LIST_VIS = 8, REMAP_VIS = 9;

  // ---------- focus slide (120 ms ease-out; instant with reduced motion) ----------
  const slides = {}; let animating = false;
  function slide(name, owner, x, y) {
    const t = now(); let s = slides[name];
    if (!s || s.owner !== owner || reducedMotion()) s = slides[name] = { owner, fx: x, fy: y, tx: x, ty: y, t0: -1e9 };
    else if (s.tx !== x || s.ty !== y) { const p = slidePos(s, t); s.fx = p[0]; s.fy = p[1]; s.tx = x; s.ty = y; s.t0 = t; }
    const p = slidePos(s, t); if (p[2] < 1) animating = true; return p;
  }
  function slidePos(s, t) {
    const k = Math.min(1, (t - s.t0) / 120), e = 1 - Math.pow(1 - k, 3);
    return [s.fx + (s.tx - s.fx) * e, s.fy + (s.ty - s.fy) * e, k];
  }

  // ---------- per-frame update ----------
  let splashT0 = 0, blinkOn = true, blinkT = 0, animDirty = false;
  let lastActFrame = -1, lastDrawFrame = -1, lastDrawDoneFrame = -1, actDrawnFrame = -1;   // actDrawnFrame: the frame the last input was drawn
  let swallow = false;                // after a rebind, ignore menu input until everything is released

  function menuUpdate() {
    T = now();
    if (animDirty) { animDirty = false; dirty = true; }
    const s = top(); if (!s) return;
    const scr = SCREENS[s.id] || { kind: s.id, items: [] };
    if (rebindTarget >= 0) return;                         // the rebind owns input
    if (swallow) { if (keyDown.size === 0 && !padAnyDown) swallow = false; else return; }
    const wasDirty = dirty; dirty = false;                 // anything below that sets dirty = this frame's input changed the screen
    mouseStep();
    switch (scr.kind) {
      case 'splash':
        if (anyHitNow || (!warm && !warmBg && T - splashT0 > 1800)) { stack = [{ id: 'title' }]; dirty = true; }   // 1.8 s after the warm-up (render)
        break;
      case 'title':
        if (!reducedMotion() && T - blinkT >= 530) { blinkT = T; blinkOn = !blinkOn; dirty = true; }
        if (reducedMotion() && !blinkOn) { blinkOn = true; dirty = true; }
        if (pressed('CONFIRM') || pressed('PAUSE')) { sfx(2); go('profiles'); }
        break;
      case 'profiles': {
        const m = memOf(s.id);
        if (rep('MENU_LEFT')) { m.focus = (m.focus + 2) % 3; sfx(1); dirty = true; }
        else if (rep('MENU_RIGHT')) { m.focus = (m.focus + 1) % 3; sfx(1); dirty = true; }
        else if (pressed('CONFIRM')) runAction(scr.items[m.focus]);
        else if (pressed('BACK')) back();
        else if (pressed('PAUSE')) { sfx(2); go('pause'); }
        break;
      }
      case 'tabs': {                                         // 2K26 home: top text tabs + hero; confirm opens the tab's sub-menu
        const m = memOf(s.id), tabs = scr.items;
        if (rep('TAB_LEFT') || rep('MENU_LEFT')) { m.tab = (m.tab - 1 + tabs.length) % tabs.length; sfx(1); dirty = true; break; }
        if (rep('TAB_RIGHT') || rep('MENU_RIGHT')) { m.tab = (m.tab + 1) % tabs.length; sfx(1); dirty = true; break; }
        if (pressed('CONFIRM')) { const t = SCREENS[tabs[m.tab].label]; if (t) { if (t.items.length === 1) runAction(t.items[0]); else { sfx(2); go(tabs[m.tab].label); } } }   // one-entry tab (SETTINGS) opens its screen directly
        else if (pressed('BACK')) back();
        else if (pressed('PAUSE')) { sfx(2); go('pause'); }
        break;
      }
      case 'hub': case 'grid': {                             // sub-menu: vertical list on the coloured panel (wraps like 2K)
        const m = memOf(s.id), n = scr.items.length;
        if (rep('MENU_UP')) { m.focus = (m.focus - 1 + n) % n; sfx(1); dirty = true; }
        else if (rep('MENU_DOWN')) { m.focus = (m.focus + 1) % n; sfx(1); dirty = true; }
        else if (pressed('CONFIRM')) runAction(scr.items[m.focus]);
        else if (pressed('BACK')) back();
        else if (pressed('PAUSE')) { sfx(2); go('pause'); }
        break;
      }
      case 'list': {
        const m = memOf(s.id), n = scr.items.length;
        if (rep('MENU_UP')) { if (m.focus > 0) { m.focus--; sfx(1); dirty = true; } }
        else if (rep('MENU_DOWN')) { if (m.focus < n - 1) { m.focus++; sfx(1); dirty = true; } }
        else if (rep('MENU_LEFT')) { const it = scr.items[m.focus]; if (it.opt && setOpt(it.opt, optIndex(it.opt) - 1)) sfx(1); }
        else if (rep('MENU_RIGHT')) { const it = scr.items[m.focus]; if (it.opt && setOpt(it.opt, optIndex(it.opt) + 1)) sfx(1); }
        else if (pressed('CONFIRM')) {
          const it = scr.items[m.focus];
          if (it.opt) { const o = OPTS[it.opt]; setOpt(it.opt, (optIndex(it.opt) + 1) % o.values.length); sfx(2); }
          else runAction(it);
        }
        else if (pressed('BACK')) back();
        else if (pressed('PAUSE')) { sfx(2); go('pause'); }
        keepVisible(m, n, LIST_VIS);
        break;
      }
      case 'remap': {
        const m = memOf(s.id), n = N + 1;
        if (rep('MENU_UP')) { if (m.focus > 0) { m.focus--; sfx(1); dirty = true; } }
        else if (rep('MENU_DOWN')) { if (m.focus < n - 1) { m.focus++; sfx(1); dirty = true; } }
        else if (rep('MENU_LEFT') || rep('MENU_RIGHT')) { m.col = m.col ? 0 : 1; sfx(1); dirty = true; }
        else if (pressed('CONFIRM')) {
          sfx(2);
          if (m.focus < N) startRebind(m.focus, m.col); else { resetBindings(); saveControls(); }
          dirty = true;
        }
        else if (pressed('BACK')) back();
        else if (pressed('PAUSE')) { sfx(2); go('pause'); }
        keepVisible(m, n, REMAP_VIS);
        break;
      }
      case 'game':
        gameUpdate();
        break;
      case 'soon':
        if (pressed('BACK') || pressed('CONFIRM')) back();
        else if (pressed('PAUSE')) { sfx(2); go('pause'); }
        break;
      case 'teamsel': case 'versus': case 'box': case 'subs': case 'endgame': case 'rosters':
        matchMenuUpdate(scr.kind, s, scr);                     // hh2k_match.js
        break;
      case 'cols':
        colsUpdate(s, scr);                                    // Options/Features screen (below)
        break;
      case 'pause': {
        const m = memOf(s.id), n = scr.items.length;
        if (rep('MENU_UP')) { m.focus = (m.focus - 1 + n) % n; sfx(1); dirty = true; }
        else if (rep('MENU_DOWN')) { m.focus = (m.focus + 1) % n; sfx(1); dirty = true; }
        else if (pressed('CONFIRM')) runAction(scr.items[m.focus]);
        else if (pressed('BACK') || pressed('PAUSE')) back();
        break;
      }
    }
    if (dirty) lastActFrame = frameId;
    dirty = dirty || wasDirty;
  }
  function keepVisible(m, n, vis) {
    const old = m.scroll;
    if (m.focus < m.scroll) m.scroll = m.focus;
    if (m.focus >= m.scroll + vis) m.scroll = m.focus - vis + 1;
    m.scroll = Math.max(0, Math.min(Math.max(0, n - vis), m.scroll));
    if (m.scroll !== old) dirty = true;
  }

  // ---------- rendering (builds the draw list; runs only when dirty) ----------
  function chipKey(a, dev) {
    const i = IDX[a]; if (i === undefined) return 'k:?';
    if ((dev === undefined ? device : dev) === 1) {
      const b = bindBtns[i][0];
      if (b !== undefined && COS['p:' + b]) return 'p:' + b;
      const ax = bindAxes[i][0];
      if (ax) return ax[0] < 2 ? 'p:ls' : 'p:rs';
      return 'p:-';
    }
    const k = bindKeys[i][0];
    return k === undefined ? 'k:-' : COS['k:' + k] ? 'k:' + k : 'k:?';
  }
  const HINTS = {
    profiles: [[['CONFIRM'], 'SELECT'], [['BACK'], 'BACK'], [['PAUSE'], 'OPTIONS']],
    tabs: [[['CONFIRM'], 'SELECT'], [['BACK'], 'BACK'], [['TAB_LEFT', 'TAB_RIGHT'], 'TABS'], [['PAUSE'], 'OPTIONS']],
    hub: [[['BACK'], 'BACK']],                             // ref 2: only Back, inside the coloured panel (the pill shows the confirm chip)
    list: [[['MENU_UP', 'MENU_DOWN'], 'MOVE'], [['MENU_LEFT', 'MENU_RIGHT'], 'CHANGE'], [['BACK'], 'BACK'], [['PAUSE'], 'OPTIONS']],
    remap: [[['CONFIRM'], 'REBIND'], [['MENU_LEFT', 'MENU_RIGHT'], 'COLUMN'], [['BACK'], 'BACK'], [['PAUSE'], 'OPTIONS']],
    soon: [[['BACK'], 'BACK'], [['PAUSE'], 'OPTIONS']],
    pause: [[['CONFIRM'], 'SELECT'], [['BACK'], 'RESUME']],
    game: [[['MOVE_UP', 'MOVE_LEFT', 'MOVE_DOWN', 'MOVE_RIGHT'], 'MOVE'], [['SPRINT'], 'SPRINT'], [['PAUSE'], 'PAUSE']],
  };
  // The hint bar only changes when the screen kind, the device or a binding changes, so its stamps are
  // cached as costume numbers (the game redraws every frame and must not redo name lookups).
  let hintSig = '', hintC = [], hintX = [], hintHot = [];
  const GAME_HINT = { game: 1, mo: 1, md: 1, mx: 1 };   // hint kinds shown over the court (practice, 5v5 offence/defence, CPU vs CPU)
  function drawHints(kind) {
    // Small chips bottom-left (refs 6/7), no full-width bar; on panel screens (BG 5) they sit in the panel's hint strip.
    const inPanel = BG === 5 && kind !== 'pause', hy = inPanel ? -214 : -222;
    const hx = inPanel ? -290 : (kind === 'tabs' || kind === 'hub' || kind === 'cols') ? EDGE_B : -304;   // 2K26 screens: on the shared EDGE_B
    if (rebindTarget >= 0) { S('hint:WAITING FOR INPUT  ·  5 S TO CANCEL', -292, hy); return; }
    const sig = kind + '|' + device + '|' + bindVer + '|' + inPanel;
    if (sig !== hintSig) {
      hintSig = sig; hintC = []; hintX = []; hintHot = [];
      let x = hx;
      for (const [acts, label] of HINTS[kind] || []) {
        const x0 = x, seen = {};
        for (const a of acts) {
          const k = chipKey(a); if (seen[k]) continue; seen[k] = 1;   // 4 x L-STICK -> one chip
          const w = W(k); if (COS[k]) { hintC.push(COS[k].n); hintX.push(x + w / 2); } else missing.add(k); x += w + 4;
        }
        x += 3; const hk = 'hint:' + label;
        if (COS[hk]) { hintC.push(COS[hk].n); hintX.push(x); } else missing.add(hk);
        x += W(hk);
        if (acts[0] === 'BACK') hintHot.push([x0, x]);
        x += 16;
      }
      // In play the chips sit over the court: a compact dark plate sized to the row (build.py hplate:<w>, 32 px
      // steps, origin at its left edge; the row is centred in it) keeps the grey labels legible without a full-width strip.
      if (GAME_HINT[kind] && hintC.length) {
        const need = (x - 16) - (-304) + 16, pw = Math.min(608, Math.max(64, 64 + Math.ceil((need - 64) / 32) * 32));
        const pk = 'hplate:' + pw, dx = Math.floor((pw - need) / 2);
        for (let i = 0; i < hintX.length; i++) hintX[i] += dx;
        for (const h of hintHot) { h[0] += dx; h[1] += dx; }
        if (COS[pk]) { hintC.unshift(COS[pk].n); hintX.unshift(-312); } else missing.add(pk);
      }
    }
    for (let i = 0; i < hintC.length; i++) if (DN < MAXD) { DC[DN] = hintC[i]; DX[DN] = Math.round(hintX[i]); DY[DN] = hy; DD[DN] = 90; DB[DN] = 0; DN++; }
    for (const [x0, x1] of hintHot) HOT.push({ x0, x1, y0: hy - 16, y1: hy + 16, c: () => back() });
  }
  // Warm-up: the renderer rasterizes an SVG the first time it is stamped (measured 10-16 ms for a new
  // screen's labels). So the very first redraw, under the splash, stamps every costume once; pen clear
  // then wipes them. After that no screen pays a first-use cost. The first stamp is tinted (TINT): the renderer
  // compiles a shader per effect combination on first use (measured +4-5 ms on the first list screen without this).
  let warm = true, warmMs = 0, drawWorstAll = 0, warmBg = 3;
  function render() {
    DN = 0; DT = false; HOT = []; animating = false;
    if (warm) {
      for (let n = 1; n <= NCOS; n++) if (DN < MAXD) { DC[DN] = n; DX[DN] = 0; DY[DN] = 0; DD[DN] = 90; DB[DN] = 0; DN++; }
      if (DN) { DB[0] = -100; DT = true; }
      BG = 2; lastDrawFrame = frameId; return;
    }
    // Backdrops are rasterized the first time the stage shows them too (the big 2K26 arena art cost one
    // 66-355 ms frame on the first Home visit). Show each backdrop for one frame under a black cover first.
    if (warmBg > 0) {
      const st = runtime.getTargetForStage(), nb = st ? st.getCostumes().length : 0;
      if (warmBg <= nb) { BG = warmBg++; S('blackout', 0, 0); animDirty = true; lastDrawFrame = frameId; return; }
      warmBg = 0;
      // The splash clock starts now, when the splash is first really on screen. Started at init, the warm-up
      // (one stamp-everything frame + one frame per backdrop, 1.4-1.8 s in headless) ate most or all of the
      // 1.8 s splash: measured 0-400 ms of splash art in 3 boots.
      splashT0 = now();
    }
    const s = top();
    if (s) {
      const scr = SCREENS[s.id] || { kind: s.id };
      if (scr.kind === 'pause' && stack.length > 1) { drawScreen(stack[stack.length - 2], true); drawPause(s, scr); }
      else drawScreen(s, false);
      drawHints(scr.kind === 'game' && matchMode ? matchHintKind() : scr.kind);
    }
    if (meterOn) drawMeter();
    if (animating) animDirty = true;
    lastDrawFrame = frameId;
  }
  function drawScreen(s, under) {
    const scr = SCREENS[s.id] || { kind: s.id, items: [] };
    const hot = under ? () => {} : h => HOT.push(h);
    switch (scr.kind) {
      case 'splash': BG = 2; break;
      case 'title': {
        BG = 3;
        if (blinkOn) {                                       // "PRESS [chip] TO START", the whole row centred on x = 0
          const ck = chipKey('CONFIRM'), w1 = W('ps:PRESS'), w2 = W(ck), w3 = W('ps:TO START'), g = 6;
          const x = -(w1 + g + w2 + g + w3) / 2;              // 'ps' labels are centre-anchored, chips too
          S('ps:PRESS', x + w1 / 2, -150); S(ck, x + w1 + g + w2 / 2, -150); S('ps:TO START', x + w1 + g + w2 + g + w3 / 2, -150);
        }
        S('ver:PHASE 4  ·  5V5 GAME', 300, -214);          // bottom-right, 20 px clear of both edges
        hot({ x0: -320, x1: 320, y0: -240, y1: 240, c: () => { sfx(2); go('profiles'); } });
        break;
      }
      case 'profiles': {
        BG = 6; S('ttl:' + scr.title, -300, 206);
        const m = memOf(s.id), p = section('profiles');
        for (let i = 0; i < 3; i++) {                        // card art: avatar in the upper half; text below it
          const x = PROF_X[i];
          S('prof:bg', x, PROF_Y);
          S('pn:' + scr.items[i].label, x, PROF_Y - 32);
          S('subm:' + (p['p' + (i + 1)] ? 'CONTINUE' : 'NEW PROFILE'), x, PROF_Y - 64);
          if (p.active === i + 1) S('subm:LAST USED', x, PROF_Y - 90);
          hot({ x0: x - 90, x1: x + 90, y0: PROF_Y - 140, y1: PROF_Y + 140, h: () => { if (m.focus !== i) { m.focus = i; sfx(1); dirty = true; } }, c: () => { m.focus = i; runAction(scr.items[i]); } });
        }
        const f = slide('focus', s.id, PROF_X[m.focus], PROF_Y); S('frame:profy', f[0], f[1]);
        break;
      }
      case 'tabs': {
        // refs 6/7: logo top-left; one row of text tabs between the Q / E chips (chip edges on EDGE_A and its mirror),
        // the selected tab heavier on a soft glow streak (drawn first, so it sits behind the text); hero below.
        BG = 8;
        const m = memOf(s.id), tabs = scr.items;
        S('wm', -320, 224);
        const lk = chipKey('TAB_LEFT'), rk = chipKey('TAB_RIGHT');
        let total = 0; for (const t of tabs) total += W('tabd:' + SCREENS[t.label].title);
        const x0 = EDGE_A + W(lk) + 10, x1 = -EDGE_A - W(rk) - 10, gap = Math.max(8, (x1 - x0 - total) / tabs.length);
        S(lk, EDGE_A + W(lk) / 2, TAB_Y); S(rk, -EDGE_A - W(rk) / 2, TAB_Y);
        const tab = SCREENS[tabs[m.tab].label];
        let ux = 0;
        for (let i = 0, x = x0 + gap / 2; i <= m.tab; i++) { const w = W('tabd:' + SCREENS[tabs[i].label].title); ux = x + w / 2; x += w + gap; }
        const u = slide('tabline', s.id, ux, TAB_Y - 9); S('ul:' + tab.title, u[0], u[1]);
        let x = x0 + gap / 2;
        tabs.forEach((t, i) => {
          const title = SCREENS[t.label].title, w = W('tabd:' + title);
          S((i === m.tab ? 'tab:' : 'tabd:') + title, x + w / 2, TAB_Y);
          hot({ x0: x - gap / 2, x1: x + w + gap / 2, y0: TAB_Y - 18, y1: TAB_Y + 18, c: () => { if (m.tab !== i) { m.tab = i; sfx(1); dirty = true; } } });
          x += w + gap;
        });
        const hw = S('hero:' + tab.id, HERO_X, HERO_Y);
        pillChip(HERO_X, HERO_Y - HERO_PILL);
        hot({ x0: HERO_X, x1: HERO_X + hw, y0: HERO_Y - HERO_PILL - PILL_H, y1: HERO_Y, c: () => { sfx(2); go(tab.id); } });
        break;
      }
      case 'hub': case 'grid': {
        const ti = SCREENS.home ? SCREENS.home.items.findIndex(t => t.label === s.id) : -1;
        BG = ti < 0 ? 8 : 9 + ti;                              // arena + this tab's coloured panel, baked in one backdrop
        // refs 2/3/5: panel + mode logo-text are in the backdrop; list at EDGE_B with a yellow marker sliding at the
        // panel's inner edge. The detail costume 'hdet:<tab>:<n>' carries the selected item's detail block, its
        // logo-text at the panel foot AND the whole list with item n selected (white, selected yellow; build.py
        // hub_art bakes the labels at (HUB_X, HUB_Y0 - i * HUB_DY)): one stamp, one costume per selection.
        const m = memOf(s.id), n = scr.items.length;
        const f = slide('focus', s.id, -281, HUB_Y0 - m.focus * HUB_DY); S('hbar', f[0], f[1]);
        for (let i = 0; i < n; i++) {
          const it = scr.items[i], y = HUB_Y0 - i * HUB_DY;
          hot({ x0: -320, x1: HUB_PX1, y0: y - HUB_DY / 2, y1: y + HUB_DY / 2, h: () => { if (m.focus !== i) { m.focus = i; sfx(1); dirty = true; } }, c: () => { m.focus = i; runAction(it); } });
        }
        S('hdet:' + s.id + ':' + m.focus, DET_X, DET_Y);
        pillChip(DET_X, DET_Y - DET_PILL);
        hot({ x0: HUB_PX1, x1: DET_X + DET_W, y0: DET_Y - DET_PILL - PILL_H, y1: DET_Y, c: () => runAction(scr.items[m.focus]) });
        break;
      }
      case 'list': {
        // ref 1: one static panel in the backdrop (BG 5); dark row slabs; the selected row is a sliding solid
        // yellow slab drawn under the text, and its text uses the black (rowk/valk) label variants.
        BG = 5; S('ttl:' + scr.title, -300, 206);
        S('hdr:list', 0, 167);                              // SETTING / VALUE column heads: one costume (build.py HDR)
        const m = memOf(s.id), n = scr.items.length;
        for (let r = 0; r < LIST_VIS && m.scroll + r < n; r++) S('rowbg', 0, 130 - r * 40);
        const f = slide('focus', s.id, 0, 130 - (m.focus - m.scroll) * 40); S('rowbg:f', f[0], f[1]);
        for (let r = 0; r < LIST_VIS && m.scroll + r < n; r++) {
          const i = m.scroll + r, it = scr.items[i], y = 130 - r * 40, foc = i === m.focus;
          S((foc ? 'rowk:' : 'row:') + it.label, -265, y);
          if (it.opt) {
            const o = OPTS[it.opt], v = optIndex(it.opt);
            S((foc ? 'valk:' : 'val:') + o.values[v], 170, y);
            if (foc) { if (v > 0) S('arrL', 80, y); if (v < o.values.length - 1) S('arrR', 260, y); }
          } else S(foc ? 'arrR' : 'arrRd', 260, y);
          hot({ x0: -280, x1: 280, y0: y - 18, y1: y + 18,
            h: () => { if (m.focus !== i) { m.focus = i; sfx(1); dirty = true; } },
            c: (mx) => { m.focus = i; dirty = true;
              if (it.opt) { if (setOpt(it.opt, optIndex(it.opt) + (mx < 170 && mx > 60 ? -1 : 1))) sfx(1); }
              else runAction(it); } });
        }
        if (m.scroll > 0) S('scr:up', 290, 150);
        if (m.scroll + LIST_VIS < n) S('scr:down', 290, 130 - LIST_VIS * 40 + 22);
        break;
      }
      case 'remap': {
        BG = 5; S('ttl:' + scr.title, -300, 206);
        const m = memOf(s.id), n = N + 1;
        S('hdr:remap', 0, 167);                             // ACTION / KEYBOARD / CONTROLLER heads: one costume (build.py HDR)
        for (let r = 0; r < REMAP_VIS && m.scroll + r < n; r++) S('rowbg:s', 0, 130 - r * 36);
        const fy = 130 - (m.focus - m.scroll) * 36;
        const f = slide('focus', s.id, 0, fy); S('rowbg:sf', f[0], f[1]);       // yellow slab slides under the text
        for (let r = 0; r < REMAP_VIS && m.scroll + r < n; r++) {
          const i = m.scroll + r, y = 130 - r * 36, foc = i === m.focus;
          if (i < N) {
            S((foc ? 'rsk:' : 'rs:') + CTRL_LABEL[i], -265, y);
            for (let c = 0; c < 2; c++) {
              const cx = c ? 220 : 90;
              if (rebindTarget === i && rebindDev === c) S(c ? 'cellmsg:PRESS A BUTTON' : 'cellmsg:PRESS A KEY', cx, y);
              else S(chipKey(ACTIONS[i][0], c), cx, y);
            }
          } else S((foc ? 'rsk:' : 'rs:') + 'RESET ALL TO DEFAULTS', -265, y);
          hot({ x0: -280, x1: 280, y0: y - 16, y1: y + 16,
            h: () => { if (m.focus !== i) { m.focus = i; sfx(1); dirty = true; } },
            c: (mx) => { m.focus = i; m.col = mx > 155 ? 1 : 0; sfx(2); dirty = true;
              if (i < N) startRebind(i, m.col); else { resetBindings(); saveControls(); } } });
        }
        if (m.scroll > 0) S('scr:up', 290, 150);
        if (m.scroll + REMAP_VIS < n) S('scr:down', 290, 130 - REMAP_VIS * 36 + 20);
        if (m.focus < N) S('cellframe', f[0] + (m.col ? 220 : 90), f[1]);
        break;
      }
      case 'game':
        gameDraw();
        break;
      case 'teamsel': case 'versus': case 'box': case 'subs': case 'endgame': case 'rosters':
        matchMenuDraw(scr.kind, s, scr, hot);                  // hh2k_match.js
        break;
      case 'cols':
        colsDraw(s, scr, hot);                                 // Options/Features screen (below)
        break;
      case 'soon':
        BG = 5;
        S('ttl:' + scr.title, -300, 206);
        S('panel:soon', 0, 10);
        S('big:' + s.label, 0, 62);
        S('mid:COMING SOON', 0, 12);
        S('subm:ARRIVES IN PHASE ' + s.phase, 0, -32);
        break;
    }
  }
  // refs 2/3: a translucent vertical panel on the left over the dimmed screen; items white, the selected one
  // yellow (ply: variants) with a yellow marker that slides beside it. Items are left-aligned via their widths.
  // Right of the panel, a detail block for the selected item (ref 2): yellow title, one white line (the row's idesc)
  // and a yellow pill ('Resume' / 'Enter X') - one pre-rendered costume per item ('pdet:<screen>:<n>', origin top-left)
  // on a dark band cast by the panel; the confirm chip is stamped into the pill's slot, as on the sub-menus.
  // The item list is baked into the detail costume (build.py pause_art: labels at (PL_X, PL_Y0 - i * PL_DY), item n
  // yellow), so a pause screen is one 'pdet' stamp per selection. The detail block starts PDET_OX px right of the
  // costume's left edge (the list sits left of it).
  const PX = -296, PDET_X = -84, PDET_Y = 84, PDET_PILL = 70, PDET_OX = 207;
  const PL_X = -288, PL_Y0 = 100, PL_DY = 38;
  function drawPause(s, scr) {
    const m = memOf(s.id);
    S('dim', 0, 0); S('pshade', -110, 0); S('panel:pause', -320, 0); S('ttl:' + scr.title, PX - 3, 170);
    scr.items.forEach((it, i) => {
      const y = PL_Y0 - i * PL_DY;
      HOT.push({ x0: -320, x1: -110, y0: y - 17, y1: y + 17, h: () => { if (m.focus !== i) { m.focus = i; sfx(1); dirty = true; } }, c: () => { m.focus = i; runAction(it); } });
    });
    const f = slide('focus', 'pause', PX, PL_Y0 - m.focus * PL_DY); S('pmark', f[0], f[1]);
    const dw = S('pdet:' + s.id + ':' + m.focus, PDET_X, PDET_Y) - PDET_OX;
    pillChip(PDET_X, PDET_Y - PDET_PILL);
    HOT.unshift({ x0: -320, x1: 320, y0: -240, y1: 240, c: () => back() });   // click outside the panel = back
    HOT.push({ x0: PDET_X, x1: PDET_X + dw, y0: PDET_Y - 98, y1: PDET_Y, c: () => runAction(scr.items[m.focus]) });   // detail block = confirm
  }
  // Frame meter (F3; off by default, tests read the numbers from __HH2K): a compact semi-transparent two-row box in
  // the top-right corner (232x30), clear of the logo, tabs and screen titles. Digits are stamped one by one (m0..m9).
  const MTR_X = 90, MTR_Y1 = 229, MTR_Y2 = 215;
  function drawNum(str, x, y) { str = String(str); for (let i = 0; i < str.length; i++) { const ch = str[i]; if (ch === '.') { S('m.', x + 2, y); x += 4; } else { S('m' + ch, x + 3, y); x += 6; } } return x; }
  function drawMeter() {
    S('mstrip', 200, 221);
    const ok = saveStatus === 'OK' || saveStatus === 'NEW' || saveStatus === 'RESTORED FROM BACKUP' || saveStatus === 'CORRUPT KEPT, NEW SAVE';
    let x = MTR_X, y = MTR_Y1;
    x += S('ml:FPS', x, y) - 3; x = drawNum(fps, x, y) + 8;
    x += S('ml:MS', x, y) - 3; x = drawNum(avgMs, x, y) + 8;
    x += S('ml:WORST', x, y) - 3; x = drawNum(worstMs, x, y) + 8;
    S(ok ? 'ml:SAVE OK' : 'ml:SAVE OFF', x, y);
    x = MTR_X; y = MTR_Y2;
    x += S('ml:DRAW MS', x, y) - 3; x = drawNum(shownDrawMs, x, y) + 8;
    x += S('ml:STAMPS', x, y) - 3; x = drawNum(shownStamps, x, y) + 8;
    x += S('ml:BOOTS', x, y) - 3; drawNum(+section('system').boots || 0, x, y);
  }

  // ---------- redraw timing (reported in the meter; refreshed with the fps window) ----------
  let drawT0 = 0, drawMsWorst = 0, shownDrawMs = 0, shownStamps = 0, lastStamps = 0;
  let fxB = 0;                          // brightness effect the HUD sprite has now (the tinted loop sets it only on change)
  function redrawBegin() { drawT0 = now(); fxB = 0; }
  function drawFx(i) { const b = DB[i - 1] || 0; if (b === fxB) return false; fxB = b; return true; }
  function redrawEnd() {
    const d = now() - drawT0;
    if (warm) { warm = false; warmMs = d; dirty = true; return; }   // next frame draws the real screen over a clean pen layer
    if (d > drawMsWorst) drawMsWorst = d; if (d > drawWorstAll) drawWorstAll = d;
    lastStamps = DN; lastDrawDoneFrame = frameId; if (lastActFrame === frameId) actDrawnFrame = frameId;
  }
  function meterWindow() { shownDrawMs = Math.round(drawMsWorst * 100) / 100; shownStamps = lastStamps; drawMsWorst = 0; }

  // ---- cols screen (Options/Features) ----
  // 2K26-style "Options / Features": three columns (head + items), white items, the selected one yellow.
  // Rows: DATA menus kind 'cols'; an item "#HEAD" starts a new column. The gear + title block, spotlights
  // and silhouette are static art in backdrop 7 ('cols'), so a redraw stamps only heads + items (~14 stamps).
  // Left/Right move between columns keeping the row (clamped); Up/Down move within a column (no wrap).
  const COLS_X = [EDGE_B, -110, 24], COLS_HY = 112, COLS_Y0 = 80, COLS_DY = 33, COLS_IN = 7;   // ref 4: heads at 48 / 210 / 344 px, items indented
  HINTS.cols = [[['MENU_UP', 'MENU_DOWN', 'MENU_LEFT', 'MENU_RIGHT'], 'MOVE'], [['CONFIRM'], 'SELECT'], [['BACK'], 'BACK']];
  function colsOf(scr) {                                       // parsed once per screen, then cached on it
    if (scr.cols) return scr.cols;
    const cols = [];
    for (const it of scr.items) {
      if (it.label[0] === '#') cols.push({ head: it.label.slice(1), items: [] });
      else if (cols.length) cols[cols.length - 1].items.push({ it, keyS: 'cols:s:' + it.label });
    }
    return (scr.cols = cols);
  }
  function colsUpdate(s, scr) {
    const m = memOf(s.id), cols = colsOf(scr), nc = cols.length; let dc = 0;
    if (m.col >= nc) m.col = 0;
    const n = cols[m.col].items.length;
    if (rep('MENU_UP')) { if (m.focus > 0) { m.focus--; sfx(1); dirty = true; } }
    else if (rep('MENU_DOWN')) { if (m.focus < n - 1) { m.focus++; sfx(1); dirty = true; } }
    else if (rep('MENU_LEFT') ? (dc = -1) : rep('MENU_RIGHT') ? (dc = 1) : 0) {
      const c = Math.max(0, Math.min(nc - 1, m.col + dc));
      if (c !== m.col) { m.col = c; m.focus = Math.min(m.focus, cols[c].items.length - 1); sfx(1); dirty = true; }
    }
    else if (pressed('CONFIRM')) runAction(cols[m.col].items[m.focus].it);
    else if (pressed('BACK')) back();
    else if (pressed('PAUSE')) { sfx(2); go('pause'); }
  }
  // The heads and every item are ONE costume per selected item ('cols:s:<item>', build.py bakes the labels at
  // COLS_X / COLS_HY / COLS_Y0 - i * COLS_DY, the selected one yellow): one stamp. Mouse targets span the column.
  function colsDraw(s, scr, hot) {
    BG = 7;
    const m = memOf(s.id), cols = colsOf(scr);
    const sel = cols[m.col] && cols[m.col].items[m.focus];
    if (sel) S(sel.keyS, 0, 0);
    cols.forEach((col, c) => {
      const x = COLS_X[c], x1 = c + 1 < cols.length ? COLS_X[c + 1] - 12 : x + COLS_IN + 160;
      col.items.forEach((e, i) => {
        const y = COLS_Y0 - i * COLS_DY;
        hot({ x0: x + COLS_IN - 4, x1, y0: y - 13, y1: y + 13,
          h: () => { if (m.col !== c || m.focus !== i) { m.col = c; m.focus = i; sfx(1); dirty = true; } },
          c: () => { m.col = c; m.focus = i; runAction(e.it); } });
      });
    });
  }
  // ---- end cols screen ----

  function menuInit() {
    loadCostumes(); buildScreens();
    stack = [{ id: 'splash' }]; splashT0 = now(); dirty = true;
  }
