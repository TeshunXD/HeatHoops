  // ===================== COURT + MOVEMENT (Phase 2) =====================
  // Pasted into hh2k_core.js by gen/build.py at the //@@GAME@@ marker (after the menu engine), so it shares
  // the input layer, DATA files, draw list (S) and dirty flag.
  //
  // ONE GEOMETRY FILE: every court number comes from "DATA court". gen/build.py draws the court art from
  // the same rows, so the lines you see are the lines the rules use (a test checks pixels against them).
  // Movement tuning comes from "DATA movement". World units are FEET, origin = centre court,
  // +x toward the right basket, +y toward the top of the screen. Screen px = feet * px_per_ft - camera.
  // Fixed 1:1 scale: art is never scaled; the camera only moves.
  //
  // Renderer: the same pen draw list as the menus. Each frame in play: 1 court stamp, the controlled
  // player's ring, then players + ball sorted by y (far to near), then both hoops (players pass under
  // the rim), then the HUD. Off-screen players are not stamped.

  const CT = {}, MV = {};
  const SPOTS = [];                              // [team, x, y] from DATA court "spot_*" rows
  function dnum(file, key, def) {
    const f = DATA[file], r = f && f.rows[key];
    const v = r ? parseFloat(r.value) : NaN;
    return isNaN(v) ? def : v;
  }
  function loadGameData() {
    const c = DATA.court;
    if (c) for (const k in c.rows) {
      const v = String(c.rows[k].value);
      if (k.indexOf('spot_') === 0) { const p = v.split(','); SPOTS.push([k[5] === 'h' ? 0 : 1, +p[0], +p[1]]); }
      else CT[k] = parseFloat(v);
    }
    const m = DATA.movement;
    if (m) for (const k in m.rows) MV[k] = parseFloat(m.rows[k].value);
    CT.halfL = CT.length_ft / 2; CT.halfW = CT.width_ft / 2;
    CT.hoopX = CT.halfL - CT.hoop_from_baseline_ft;          // right rim centre x (left is -hoopX)
  }

  // ---------- state (allocated once per game, never per frame) ----------
  const NP = 10;
  const P = [];                                  // players: {x,y,vx,vy,face,phase,team,k,frame}
  for (let i = 0; i < NP; i++) P.push({ x: 0, y: 0, z: 0, vx: 0, vy: 0, face: 0, phase: 0, team: 0, k: 0, frame: 0,
    pid: 0, st: 100, en: 100, ai: null, think: 0, tx: 0, ty: 0, paintT: 0, cool: 0 });   // pid..cool: 5v5 game (hh2k_match.js)
  let user = 0, ballOwner = 0;
  const ball = { x: 0, y: 0, z: 0, phase: 0, vx: 0, vy: 0, vz: 0 };
  let stamina = 100, gassed = false, sinceSprint = 99, sprinting = false, oob = false;
  let camX = 0, camY = 0, camLock = null, gameFrame = 0, gameLastT = 0;
  let gameCost = 0;                              // us spent in the last gameUpdate (shown to tests)
  const order = new Int32Array(NP + 1);          // y-sort scratch (index NP = ball)
  let lastAxes = [];

  function gameStart() {
    loadGameDataOnce();
    const s = top();
    if (s && (s.id === 'match')) { matchStart(); return; }       // PLAY NOW 5v5 (hh2k_match.js)
    matchMode = false; cpuOnly = false;
    let h = 0, a = 0;
    SPOTS.forEach(([team, x, y]) => {
      const i = team === 0 ? h++ : 5 + a++;
      if (i >= NP) return;
      const p = P[i]; p.x = x; p.y = y; p.vx = 0; p.vy = 0; p.team = team; p.phase = 0; p.frame = 0;
      p.face = team === 0 ? 0 : Math.PI;           // home attacks the right basket, defence faces them
      p.k = dirIndex(p.face);
    });
    user = 0; ballOwner = 0; stamina = 100; gassed = false; sinceSprint = 99; sprinting = false; oob = false;
    ball.phase = 0; camLock = null; gameLastT = 0; shootReset();
    const t = camTarget(); camX = t[0]; camY = t[1];
    dirty = true;
  }
  let gameDataLoaded = false;
  // Costume NUMBERS for everything drawn per frame, resolved once (rule 4: no name lookups while playing).
  const PLC = [];                                 // PLC[team][frame] -> costume number
  const STC = [];                                 // stamina bar 0..20
  const GC = {};
  function loadGameDataOnce() {
    if (gameDataLoaded) return; gameDataLoaded = true; loadGameData();
    const n = k => { const c = COS[k]; if (!c) missing.add(k); return c ? c.n : 1; };
    for (let t = 0; t < 2; t++) { PLC[t] = []; for (let f = 0; f < 6; f++) PLC[t][f] = n('pl:' + t + ':' + f); }
    for (let i = 0; i <= 20; i++) STC[i] = n('stam:' + i);
    for (const k of ['court', 'ring', 'ballsh', 'ball', 'hoop:R', 'hoop:L', 'banner:OUT OF BOUNDS', 'gl:PRACTICE  ·  FREE ROAM']) GC[k] = n(k);
    shootCostumes(n);
  }
  function SN(c, x, y, d) { if (DN < MAXD) { DC[DN] = c; DX[DN] = Math.round(x); DY[DN] = Math.round(y); DD[DN] = d === undefined ? 90 : d; DB[DN] = 0; DN++; } }
  const KDIR = Array.from({ length: 16 }, (_, k) => 180 - k * 22.5);   // facing k -> stamp direction (art is authored unrotated)

  // 16 facing directions, pre-rendered (rule 2: no runtime rotation of art)
  function dirIndex(a) { return ((Math.round(a / (Math.PI / 8)) % 16) + 16) % 16; }

  // ---------- input -> desired move vector (keyboard digital, left stick analog) ----------
  function moveInput() {
    const ax = lastAxes[0] || 0, ay = lastAxes[1] || 0, h = Math.hypot(ax, ay);
    const dz = MV.stick_deadzone;
    if (h > dz && bindAxes[IDX.MOVE_RIGHT].length) {
      const mag = Math.min(1, (h - dz) / (1 - dz));
      return [ax / h, -ay / h, mag];
    }
    const ix = down[IDX.MOVE_RIGHT] - down[IDX.MOVE_LEFT], iy = down[IDX.MOVE_UP] - down[IDX.MOVE_DOWN];
    if (!ix && !iy) return [0, 0, 0];
    const n = Math.hypot(ix, iy); return [ix / n, iy / n, 1];
  }

  // ---------- one frame of play ----------
  function gameUpdate() {
    const t0 = now();
    const t = T; let dt = gameLastT ? (t - gameLastT) / 1000 : 1 / 60; gameLastT = t;
    dt = Math.min(dt, 1 / 30);                      // a long hitch never teleports a player
    gameFrame++;
    if (matchMode) { matchUpdate(dt); gameCost = (now() - t0) * 1000; return; }
    if (pressed('PAUSE')) { sfx(2); go('gpause'); gameLastT = 0; return; }

    const u = P[user];
    const [ix, iy, mag] = moveInput();
    const hasBall = ballOwner === user && ballState === 'held';
    shootInput(u, ix, iy, mag);
    const wantSprint = !!down[IDX.SPRINT] && mag > 0.5;
    const canSprint = !gassed && stamina > 0;
    let speed = MV.walk_fts * mag;
    sprinting = wantSprint && canSprint;
    if (sprinting) {
      const f = stamina >= MV.tired_below ? 1 : 0.4 + 0.6 * stamina / MV.tired_below;   // tired = slower sprint
      speed = MV.walk_fts + (MV.sprint_fts - MV.walk_fts) * f;
    }
    if (hasBall) speed *= MV.ball_mult;

    // momentum: velocity chases the desired velocity at a limited rate; reversing has to pass through 0
    const dvx = ix * speed - u.vx, dvy = iy * speed - u.vy, dl = Math.hypot(dvx, dvy);
    const cur = Math.hypot(u.vx, u.vy);
    const braking = mag === 0 || (u.vx * ix + u.vy * iy) < 0 || speed < cur;
    const rate = (braking ? MV.decel : sprinting ? MV.sprint_accel : MV.accel) * dt;
    const scripted = actStep(u, dt);                // shot / dunk / dribble move own the velocity this frame
    if (!scripted) { if (dl > rate) { u.vx += dvx / dl * rate; u.vy += dvy / dl * rate; } else { u.vx += dvx; u.vy += dvy; } }
    u.x += u.vx * dt; u.y += u.vy * dt;

    // bodies: the user slides around other players (they hold their spot)
    const rr = MV.player_radius * 2;
    for (let i = 0; i < NP; i++) {
      if (i === user) continue;
      const o = P[i], dx = u.x - o.x, dy = u.y - o.y, d = Math.hypot(dx, dy);
      if (d < rr && d > 1e-6) {
        const nx = dx / d, ny = dy / d; u.x = o.x + nx * rr; u.y = o.y + ny * rr;
        const vn = u.vx * nx + u.vy * ny; if (vn < 0) { u.vx -= vn * nx; u.vy -= vn * ny; }
      }
    }
    // arena limits: players can step onto the apron but not into the seats
    const lx = CT.halfL + CT.apron_ft - MV.player_radius, ly = CT.halfW + CT.apron_ft - MV.player_radius;
    if (u.x > lx) { u.x = lx; u.vx = Math.min(0, u.vx); } if (u.x < -lx) { u.x = -lx; u.vx = Math.max(0, u.vx); }
    if (u.y > ly) { u.y = ly; u.vy = Math.min(0, u.vy); } if (u.y < -ly) { u.y = -ly; u.vy = Math.max(0, u.vy); }
    oob = Math.abs(u.x) > CT.halfL || Math.abs(u.y) > CT.halfW;   // centre of the player past a boundary line

    // facing turns toward the movement at a limited rate (slower when sprinting = wider cuts)
    const sp = Math.hypot(u.vx, u.vy);
    if (!scripted || (act && act.kind === 'move' && act.mv !== 'spin' && act.mv !== 'stepback' && act.mv !== 'btb')) {
      const want = sp > 0.6 ? Math.atan2(u.vy, u.vx) : mag > 0 ? Math.atan2(iy, ix) : u.face;
      if (!scripted || act.mv !== 'crossover' && act.mv !== 'inout') u.face = turnToward(u.face, want, (sprinting ? MV.sprint_turn_dps : MV.turn_dps) * Math.PI / 180 * dt);
    }
    u.k = dirIndex(u.face);
    u.phase += sp * dt / MV.stride_ft;
    if (!act || act.kind === 'move') u.frame = sp > 0.6 ? (Math.floor(u.phase) % 4) : 0;

    // stamina
    if (sprinting && sp > MV.walk_fts * 0.9) { stamina -= MV.stamina_drain * dt; sinceSprint = 0; }
    else { sinceSprint += dt; if (sinceSprint > MV.stamina_regen_delay) stamina += MV.stamina_regen * dt; }
    if (stamina <= 0) { stamina = 0; gassed = true; }
    if (stamina > 100) stamina = 100;
    if (gassed && stamina >= MV.gassed_recover) gassed = false;

    // dribble: faster bounce at speed; ball sits at the dribble hand (front-right of the facing)
    if (ballState !== 'held') ballStep(dt);
    else if (act && (act.kind === 'shot' || act.kind === 'pump' || act.kind === 'dunk')) {   // ball in the hands, above the head
      const o = P[ballOwner], fx = Math.cos(o.face), fy = Math.sin(o.face);
      ball.x = o.x + fx * 0.6; ball.y = o.y + fy * 0.6; ball.z = (act.kind === 'dunk' ? 6 : 7) + o.z;
    } else {
    const o = P[ballOwner];
    const hz = MV.dribble_hz_idle + (MV.dribble_hz_sprint - MV.dribble_hz_idle) * Math.min(1, Math.hypot(o.vx, o.vy) / MV.sprint_fts);
    ball.phase += hz * dt;
    ball.z = MV.dribble_height * Math.abs(Math.cos(Math.PI * ball.phase));
    const fx = Math.cos(o.face), fy = Math.sin(o.face);
    ball.x = o.x + fx * MV.hand_forward_ft + fy * MV.hand_side_ft * handSide;
    ball.y = o.y + fy * MV.hand_forward_ft - fx * MV.hand_side_ft * handSide;
    if (act && act.kind === 'move' && (act.mv === 'crossover' || act.mv === 'btb' || act.mv === 'btl') ) {   // ball travels across the body
      const s = Math.min(1, act.t / act.dur), c = Math.cos(Math.PI * Math.min(1, s / 0.45)), from = act.hFrom;
      const side = from * c; ball.x = o.x + fx * (act.mv === 'crossover' ? 1.0 : -0.5) + fy * MV.hand_side_ft * side; ball.y = o.y + fy * (act.mv === 'crossover' ? 1.0 : -0.5) - fx * MV.hand_side_ft * side;
      ball.z = Math.min(ball.z, 1.2);
    }
    }
    shootTimers(dt);

    // idle AI: half the players think each frame (staggered) and square up to the ball
    for (let i = gameFrame & 1; i < NP; i += 2) {
      if (i === user) continue;
      const p = P[i];
      p.face = turnToward(p.face, Math.atan2(ball.y - p.y, ball.x - p.x), 6 * dt * 2);
      p.k = dirIndex(p.face);
    }

    // camera: smooth follow, fixed scale, slight lead toward the basket being attacked
    const ct = camTarget(), k = 1 - Math.exp(-CAM[camPreset()].k * dt);
    camX += (ct[0] - camX) * k; camY += (ct[1] - camY) * k;
    clampCam();
    dirty = true;
    gameCost = (now() - t0) * 1000;
  }
  function turnToward(a, b, maxStep) {
    let d = b - a; while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI;
    return a + Math.max(-maxStep, Math.min(maxStep, d));
  }
  // camera presets (Settings > Camera). No preset zooms: they change lead, follow and smoothing only.
  const CAM = [
    { k: 4.0, lead: 70, yf: 0.55, vlead: 0.20 },   // 2K BROADCAST: wide, steady, leads toward the rim
    { k: 6.0, lead: 50, yf: 0.80, vlead: 0.25 },   // 2K: closer follow
    { k: 10.0, lead: 0, yf: 1.00, vlead: 0.10 },   // DRIVE (TOP-DOWN): tight on the player
  ];
  function camPreset() { const i = optIndex('camera'); return i >= 0 && i < CAM.length ? i : 0; }
  function camTarget() {
    if (camLock) return camLock;
    const c = CAM[camPreset()], u = P[user], ppf = CT.px_per_ft;
    const toward = Math.sign(CT.hoopX - u.x) || 1;                  // attacking the right basket
    return [u.x * ppf + toward * c.lead + u.vx * ppf * c.vlead, u.y * ppf * c.yf];
  }
  function clampCam() {
    const ppf = CT.px_per_ft, m = CT.arena_margin_ft;
    const mx = (CT.halfL + m) * ppf - 320, my = (CT.halfW + m) * ppf - 240;
    camX = Math.max(-mx, Math.min(mx, camX)); camY = Math.max(-my, Math.min(my, camY));
  }

  // ---------- draw (only the draw list; the HUD sprite stamps it) ----------
  function gameDraw() {
    BG = 1;
    if (matchMode) { matchDraw(); return; }
    const ppf = CT.px_per_ft, cx = Math.round(camX), cy = Math.round(camY);
    SN(GC.court, -cx, -cy);
    const u = P[user];
    SN(GC.ring, u.x * ppf - cx, u.y * ppf - cy);
    // y-sort players + ball (far = higher y = drawn first). Insertion sort on 11 indices, no allocation.
    for (let i = 0; i <= NP; i++) order[i] = i;
    for (let i = 1; i <= NP; i++) {
      const v = order[i], yv = v === NP ? ball.y : P[v].y; let j = i - 1;
      while (j >= 0 && (order[j] === NP ? ball.y : P[order[j]].y) < yv) { order[j + 1] = order[j]; j--; }
      order[j + 1] = v;
    }
    let drawn = 0;
    for (let n = 0; n <= NP; n++) {
      const i = order[n];
      if (i === NP) {
        const bx = ball.x * ppf - cx, by = ball.y * ppf - cy;
        SN(GC.ballsh, bx, by); SN(BALLC[Math.min(7, Math.floor(ball.z / 2.2))], bx, by + ball.z * ppf * 0.5);
        continue;
      }
      const p = P[i], sx = p.x * ppf - cx, sy = p.y * ppf - cy;
      if (sx < -340 || sx > 340 || sy < -260 || sy > 260) continue;   // off screen: not stamped
      if (p.z > 0.05 || p.frame >= 4) { SN(GC.plsh, sx, sy); SN(PLC[p.team][p.frame], sx, sy + p.z * ppf * 0.5, KDIR[p.k]); }
      else SN(PLC[p.team][p.frame], sx, sy, KDIR[p.k]);
      drawn++;
    }
    lastDrawnPlayers = drawn;
    SN(GC['hoop:R'], CT.hoopX * ppf - cx, -cy); SN(GC['hoop:L'], -CT.hoopX * ppf - cx, -cy);
    if (stamina < 100 || sprinting) SN(STC[Math.round(stamina / 5)], u.x * ppf - cx, u.y * ppf - cy - 32);
    if (oob) SN(GC['banner:OUT OF BOUNDS'], 0, 150);
    drawShootHud(cx, cy);                         // hints: compact plate bottom-left (drawHints), no full-width strip
  }
  let lastDrawnPlayers = 0;
