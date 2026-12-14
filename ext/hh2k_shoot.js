  // ===================== SHOOTING + DRIBBLE MOVES (Phase 3) =====================
  // Pasted into hh2k_core.js at //@@SHOOT@@ (after the game engine; shares its state).
  //
  // Data: "DATA shots" (every shot type: meter time, green window, base make %, plus cfg_* rows for the
  // timing grades and coverage), "DATA moves" (every dribble move), ratings from "DATA players" (prac1).
  // Court numbers (rim, 3-point line, FT line) come from "DATA court" through CT, the same rows the art uses.
  //
  // 2K model: hold SHOOT -> the meter fills over meter_ms; the green window sits at cfg_target of the fill
  // and its half-width (ms) = green_ms x rating x coverage x fatigue (x meter-off bonus). Release in the
  // window = EXCELLENT (always goes in), else Good / Slightly / Very Early-Late lower the make %.
  // Coverage = the nearest defender, weighted by whether he is between the shooter and the rim.

  const SH = {}, SCF = {}, MOV = {}, RT = {};
  function loadShootData() {
    const s = DATA.shots;
    if (s) for (const k in s.rows) {
      const r = s.rows[k];
      if (k.indexOf('cfg_') === 0) SCF[k.slice(4)] = parseFloat(r.meter_ms);
      else SH[k] = { key: k, meter_ms: +r.meter_ms, green_ms: +r.green_ms, base: +r.base, label: r.label, rating: r.rating };
    }
    const m = DATA.moves;
    if (m) for (const k in m.rows) { const r = m.rows[k]; MOV[k] = { key: k, ms: +r.ms, burst: +r.burst, stamina: +r.stamina, label: r.label }; }
    const p = DATA.players, row = p && p.rows.prac1;
    for (const k of ['close', 'mid', 'three', 'layup', 'dunk', 'ft', 'handle']) RT[k] = row ? +row[k] : 75;
  }

  // seeded RNG (tests can fix the seed; play uses the clock)
  let seed = (Date.now() >>> 0) || 1;
  function rng() { seed = (seed + 0x6D2B79F5) >>> 0; let t = seed; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }

  // ---------- state ----------
  let ballState = 'held', shotQueued = false;            // held | flight | net | loose
  let act = null;                    // current scripted action of the user (shot / move / dunk / pump / land)
  let handSide = 1;                  // +1 right hand, -1 left hand
  const fl = { sx: 0, sy: 0, sz: 0, ex: 0, ey: 0, ez: 0, apex: 0, t: 0, T: 1, res: null, oop: false };
  const stats = { fga: 0, fgm: 0, tpa: 0, tpm: 0, fta: 0, ftm: 0 };
  let fbT = 0, fbType = 0, fbTiming = 0, fbCov = 0;      // feedback above the shooter (costume numbers)
  let resT = 0, resC = 0;                                  // result text at the rim
  let mvnT = 0, mvnC = 0;                                  // move name under the player
  let lastShot = null, lastMove = null, comboCount = 0, lastMoveEnd = -1e9, lastStepbackEnd = -1e9;
  let meterVis = false, meterRes = -1, meterResT = 0;

  function shootReset() {
    ballState = 'held'; shotQueued = false; act = null; handSide = 1; fbT = 0; resT = 0; mvnT = 0; comboCount = 0; meterVis = false; meterRes = -1;
    for (const k in stats) stats[k] = 0;
    for (let i = 0; i < NP; i++) { P[i].z = 0; P[i].ai = null; }
  }

  // ---------- geometry (from DATA court) ----------
  // The rim being attacked: the right one in practice; in a game it follows the team with the ball and the half.
  const rimX = () => CT.hoopX * atkDir();
  function distRim(x, y) { return Math.hypot(rimX() - x, y); }
  // 3-point rule: past the corner line in the corners, past the arc elsewhere. On the line = 2.
  function isThree(x, y) {
    const xr = x * atkDir();                                          // attack frame: the rim is always at +hoopX
    const junction = CT.hoopX - Math.sqrt(CT.three_arc_ft * CT.three_arc_ft - CT.three_corner_ft * CT.three_corner_ft);
    if (xr >= junction) return Math.abs(y) > CT.three_corner_ft;
    return Math.hypot(CT.hoopX - xr, y) > CT.three_arc_ft;
  }
  function ftSpot(u) {     // standing still behind the FT line, inside the FT circle
    const ftx = CT.halfL - CT.ft_line_from_baseline_ft;
    const xr = u.x * atkDir();
    return xr <= ftx && xr >= ftx - 3 && Math.abs(u.y) <= CT.ft_circle_radius_ft * 0.7 && Math.hypot(u.vx, u.vy) < 1;
  }
  function coverage(x, y, team) {
    if (team === undefined) team = P[user].team;
    const dx = rimX() - x, dy = -y, d = Math.hypot(dx, dy) || 1, ux = dx / d, uy = dy / d;
    let best = 99;
    for (let i = 0; i < NP; i++) {
      if (P[i].team === team) continue;
      const ox = P[i].x - x, oy = P[i].y - y, od = Math.hypot(ox, oy);
      const front = (ox * ux + oy * uy) / (od || 1);          // 1 = straight between shooter and rim
      let eff = od * (front > 0.2 ? 1 : 1.6 - 0.6 * front);    // a defender behind you contests less
      if (matchMode && i === user && !cpuOnly && down[IDX.POST_UP]) eff *= 0.8;   // intense D: tighter contest
      if (eff < best) best = eff;
    }
    return best >= SCF.cov_wide ? 0 : best >= SCF.cov_open ? 1 : best >= SCF.cov_light ? 2 : best >= SCF.cov_heavy ? 3 : 4;
  }
  const COVP = () => [SCF.covp_0, SCF.covp_1, SCF.covp_2, SCF.covp_3, SCF.covp_4];
  const COVW = () => [SCF.covw_0, SCF.covw_1, SCF.covw_2, SCF.covw_3, SCF.covw_4];
  function rf(r) { return 0.6 + 0.8 * (r - 25) / 74; }
  // Shooting fatigue: sprint stamina in practice; the player's game energy in a 5v5 game.
  function fatigue(si) {
    if (matchMode && si !== undefined) { const e = P[si].en; return e >= 70 ? 1 : 0.8 + 0.2 * e / 70; }
    return stamina >= 60 ? 1 : 0.75 + 0.25 * stamina / 60;
  }
  // A rating of player slot si: the practice row (prac1) in practice, the real player in a game.
  function rat(si, k) { return matchMode ? LG.players[P[si].pid][k] : RT[k]; }

  // ---------- shot selection (what SHOOT means right now) ----------
  function pickShot(u, ix, iy, mag) {
    const d = distRim(u.x, u.y), dx = (rimX() - u.x) / (d || 1), dy = -u.y / (d || 1);
    const sp = Math.hypot(u.vx, u.vy), toward = (u.vx * dx + u.vy * dy);
    const side = mag > 0 ? (ix * -dy + iy * dx) : 0;          // stick across the drive line
    const away = mag > 0 ? (ix * dx + iy * dy) : 0;
    if (matchMode ? MT.state === 'ft' : ftSpot(u)) return 'ft';     // in a game only an awarded free throw is one
    if (d < 14 && sp > 5 && toward > 0.6 * sp) {
      if (down[IDX.SPRINT] && d < 9.5 && sp > 8 && rat(user, 'dunk') >= 50) return 'dunk';
      if (d > 9.5) return 'floater';
      if (Math.abs(side) > 0.6) return 'euro';
      if (Math.abs(u.y) > 2 && (rimX() - u.x) * atkDir() < 3) return 'reverse';
      return 'layup';
    }
    if (d < 6 && down[IDX.SPRINT] && sp < 4 && rat(user, 'dunk') >= 50) return 'standdunk';
    if (d < 6) return 'layup';
    if ((act && act.kind === 'move' && act.mv === 'stepback') || T - lastStepbackEnd < 300) return 'stepback';
    if (away < -0.5) return d < 16 ? 'fade' : 'stepback';
    if (sp > 4) return 'pullup';
    return 'jumper';
  }

  // ---------- starting actions ----------
  function startShot(u, ix, iy, mag) {
    const type = pickShot(u, ix, iy, mag), S = SH[type];
    const d = distRim(u.x, u.y), dx = (rimX() - u.x) / (d || 1), dy = -u.y / (d || 1);
    if (type === 'dunk' || type === 'standdunk') { startDunk(u, type, dx, dy); return; }
    const a = { kind: 'shot', type, t: 0, held: true, rel: -1, meter: S.meter_ms, target: S.meter_ms * SCF.target,
      sx: u.x, sy: u.y, ex: u.x, ey: u.y, side: 0, dx, dy, v0x: u.vx, v0y: u.vy, released: false, landT: 0 };
    const layup = type === 'layup' || type === 'euro' || type === 'reverse' || type === 'floater';
    if (layup) {
      const px = -dy, py = dx;
      const s = Math.sign((ix * px + iy * py) || 1);
      if (type === 'layup') { a.ex = rimX() - dx * 2.2; a.ey = -dy * 2.2; }
      if (type === 'euro') { a.ex = rimX() - dx * 2.4 - px * s * 1.2; a.ey = -dy * 2.4 - py * s * 1.2; a.side = s; }
      if (type === 'reverse') { a.ex = rimX() + dx * 1.4; a.ey = dy * 1.4; }
      if (type === 'floater') { a.ex = u.x + dx * 3; a.ey = u.y + dy * 3; }
    } else if (type === 'stepback') { a.ex = u.x - dx * 3; a.ey = u.y - dy * 3; }
    else if (type === 'fade') { a.ex = u.x - dx * 1.6; a.ey = u.y - dy * 1.6; }
    else if (type === 'pullup') { a.ex = u.x + u.vx * 0.18; a.ey = u.y + u.vy * 0.18; }
    act = a; meterVis = optIndex('shot_meter') === 0; meterRes = -1;
    fbT = 0; showType(type);
    if (matchMode && type !== 'ft') matchShotStart(user);          // defenders close out
    if (!down[IDX.SHOOT]) a.held = false;              // tap shorter than a frame = pump fake
  }
  function startDunk(u, type, dx, dy) {
    act = { kind: 'dunk', type, t: 0, sx: u.x, sy: u.y, ex: rimX() - dx * 1.1, ey: -dy * 1.1, leap: type === 'dunk' ? 420 : 300, done: false, oop: false };
    fbT = 0; showType(type);
    if (matchMode) matchShotStart(user);
  }
  function startMove(u, key, flx, fly, side) {
    const M = MOV[key]; if (!M) return;
    const hf = 1.25 - 0.5 * (rat(user, 'handle') - 25) / 74;                 // better handle = quicker, tighter
    const chainF = Math.max(0.75, Math.pow(0.92, comboCount));
    const f = [Math.cos(u.face), Math.sin(u.face)], L = [-f[1], f[0]];
    act = { kind: 'move', mv: key, t: 0, dur: M.ms * hf * chainF, burst: M.burst * rf(rat(user, 'handle')) / 1.14, side, f, L,
      sp: Math.hypot(u.vx, u.vy), hFrom: handSide, hTo: handSide, face0: u.face };
    if (key === 'crossover' || key === 'btl' || key === 'btb') act.hTo = -handSide;
    stamina = Math.max(0, stamina - M.stamina);
    lastMove = key; mvnT = 700; mvnC = GC['mvn:' + key] || 0; sfx(1);
  }

  // ---------- per-frame: input -> actions ----------
  function shootInput(u, ix, iy, mag) {
    const hasBall = ballOwner === user && ballState === 'held';
    // shot / dunk / pump fake
    // SHOOT pressed during a dribble move is buffered and fires as soon as the move lets go (2K input buffer)
    if (hasBall && pressed('SHOOT')) shotQueued = true;
    if (!hasBall) shotQueued = false;
    if (hasBall && shotQueued && (!act || (act.kind === 'move' && act.t > act.dur * 0.5))) {
      const tapOnly = !down[IDX.SHOOT];
      shotQueued = false; comboCount = 0; startShot(u, ix, iy, mag); if (tapOnly && act && act.kind === 'shot') act.held = false; return;
    }
    // alley-oop catch: SHOOT while the self-lob is in the air near the rim
    if (ballState === 'flight' && fl.oop && pressed('SHOOT') && !act) {
      const k = fl.t / fl.T, d = Math.hypot(u.x - fl.ex, u.y - fl.ey);
      if (k > 0.5 && d < 7) {
        const dx = (rimX() - u.x) / (distRim(u.x, u.y) || 1), dy = -u.y / (distRim(u.x, u.y) || 1);
        startDunk(u, 'oop', dx, dy); act.oop = true; act.timing = Math.abs(k - 0.85);
        ballState = 'held'; ballOwner = user; fl.oop = false; return;
      }
    }
    // self alley-oop: LOB while driving at the rim from 8-26 ft (practice; in a game LOB is a lob pass)
    if (!matchMode && hasBall && !act && pressed('LOB')) {
      const d = distRim(u.x, u.y), dx = (rimX() - u.x) / (d || 1), dy = -u.y / (d || 1);
      if (d > 8 && d < 26 && (u.vx * dx + u.vy * dy) > 6) {
        launch(ball.x, ball.y, 8, rimX() - dx * 1.0, -dy * 1.0, 11, 15, 0.95, { kind: 'oopmiss' });
        fl.oop = true; showType('oop'); return;
      }
    }
    // dribble moves (right stick / arrows), relative to the way the player faces
    const dh = hit[IDX.DRIB_UP] || hit[IDX.DRIB_DOWN] || hit[IDX.DRIB_LEFT] || hit[IDX.DRIB_RIGHT];
    if (hasBall && dh && (!act || (act.kind === 'move' && act.t > act.dur * 0.55))) {
      const flx = ((hit[IDX.DRIB_RIGHT] || down[IDX.DRIB_RIGHT]) ? 1 : 0) - ((hit[IDX.DRIB_LEFT] || down[IDX.DRIB_LEFT]) ? 1 : 0);
      const fly = ((hit[IDX.DRIB_UP] || down[IDX.DRIB_UP]) ? 1 : 0) - ((hit[IDX.DRIB_DOWN] || down[IDX.DRIB_DOWN]) ? 1 : 0);
      if (!flx && !fly) return;
      const fx = Math.cos(u.face), fy = Math.sin(u.face);
      const fwd = flx * fx + fly * fy, sd = flx * -fy + fly * fx;           // sd > 0 = to the player's left
      const moving = Math.hypot(u.vx, u.vy) > 3;
      const chained = act && act.kind === 'move';
      comboCount = chained || T - lastMoveEnd < 250 ? comboCount + 1 : 0;
      let key;
      if (Math.abs(fwd) >= Math.abs(sd)) key = fwd > 0 ? (moving && down[IDX.SPRINT] ? 'spin' : 'hesi') : (moving ? 'btb' : 'stepback');
      else {
        const towardBallHand = (sd > 0 ? -1 : 1) === handSide;           // left flick while the ball is in the left hand, etc.
        key = towardBallHand ? (moving ? 'inout' : 'btl') : 'crossover';
      }
      startMove(u, key, flx, fly, sd > 0 ? 1 : -1);
    }
  }

  // ---------- per-frame: the scripted part of the user's movement ----------
  // Returns true when the action owns the player's velocity this frame.
  function actStep(u, dt) {
    if (!act) { u.z = Math.max(0, u.z - 12 * dt); return false; }
    act.t += dt * 1000;
    if (act.kind === 'move') return moveStep(u, dt);
    if (act.kind === 'shot') return shotStep(u, dt);
    if (act.kind === 'dunk') return dunkStep(u, dt);
    if (act.kind === 'jump' || act.kind === 'reach') {          // 5v5 defense: block jump (LOB) / steal reach (SHOOT)
      const L = act.kind === 'jump' ? 520 : 260;
      u.vx *= 0.85; u.vy *= 0.85;
      u.z = act.kind === 'jump' ? 3.0 * Math.sin(Math.PI * Math.min(1, act.t / L)) : 0; u.frame = act.kind === 'jump' ? 4 : 5;
      if (act.t >= L) { act = null; u.z = 0; u.frame = 0; }
      return false;
    }
    if (act.kind === 'pump') {
      u.vx *= 0.8; u.vy *= 0.8; u.z = 0.4 * Math.sin(Math.PI * Math.min(1, act.t / 260)); u.frame = 4;
      if (act.t >= 260) { act = null; u.z = 0; }
      return true;
    }
    return false;
  }
  function prof(s) { return s < 0.25 ? s / 0.25 : s < 0.7 ? 1 : Math.max(0, (1 - s) / 0.3); }
  function moveStep(u, dt) {
    const a = act, s = Math.min(1, a.t / a.dur), p = prof(s), f = a.f, L = a.L, B = a.burst;
    let vx = 0, vy = 0;
    const keep = a.sp * 0.6;
    switch (a.mv) {
      case 'crossover': vx = f[0] * keep + L[0] * a.side * B * p; vy = f[1] * keep + L[1] * a.side * B * p; break;
      case 'inout': { const w = Math.sin(2 * Math.PI * s) * B * 0.5; vx = f[0] * keep + L[0] * a.side * w; vy = f[1] * keep + L[1] * a.side * w; break; }
      case 'btl': vx = 0; vy = 0; break;
      case 'btb': vx = f[0] * a.sp * 0.7 + L[0] * -a.side * B * p * 0.6; vy = f[1] * a.sp * 0.7 + L[1] * -a.side * B * p * 0.6; break;
      case 'hesi': { const sp = s < 0.5 ? a.sp * 0.25 : Math.max(a.sp, MV.walk_fts) * 1.2 * (0.6 + 0.4 * p) + B * 0; vx = f[0] * sp; vy = f[1] * sp; break; }
      case 'spin': { vx = f[0] * B * 0.8 * (0.4 + 0.6 * p); vy = f[1] * B * 0.8 * (0.4 + 0.6 * p); u.face = a.face0 + a.side * 2 * Math.PI * s; break; }
      case 'stepback': vx = -f[0] * B * p; vy = -f[1] * B * p; break;
    }
    u.vx = vx; u.vy = vy;
    if (s >= 0.45 && handSide !== a.hTo) handSide = a.hTo;
    if (s >= 1) {
      if (a.mv === 'stepback') lastStepbackEnd = T;
      if (a.mv === 'spin') u.face = a.face0;
      act = null; lastMoveEnd = T;
    }
    return true;
  }
  function shotStep(u, dt) {
    const a = act, S = SH[a.type];
    // release: let go of SHOOT, or the meter runs out (auto "very late")
    if (!a.released) {
      if (a.held && !down[IDX.SHOOT]) { a.held = false; }
      if (!a.held || a.t >= a.meter * 1.12) {
        if (a.t < SCF.pumpfake_ms && isLayupType(a.type)) a.auto = true;          // tap layup: auto-timed, graded GOOD
        if (a.auto && a.t < a.target) { /* wait for the release point */ }
        else if (a.t < SCF.pumpfake_ms && a.type !== 'ft' && !isLayupType(a.type)) {   // pump fake / shot hesi
          act = { kind: 'pump', t: 0 }; fbT = 0; showType('pump'); meterVis = false; return true;
        } else release(u, a);
      }
    }
    // body: face the rim, follow the shot path, jump
    const want = Math.atan2(-u.y, rimX() - u.x);
    u.face = turnToward(u.face, want, 14 * dt);
    const k = Math.min(1, a.t / a.meter), e = k * k * (3 - 2 * k);
    const nx = a.sx + (a.ex - a.sx) * e, ny = a.sy + (a.ey - a.sy) * e;
    if (a.type === 'euro') { const lat = Math.sin(Math.PI * k) * 2.2 * a.side; u.vx = (nx + -a.dy * lat - u.x) / dt; u.vy = (ny + a.dx * lat - u.y) / dt; }
    else { u.vx = (nx - u.x) / dt; u.vy = (ny - u.y) / dt; }
    const lay = isLayupType(a.type), ft = a.type === 'ft';
    const air = lay ? 520 : 600, jump = ft ? 0.4 : lay ? 2.6 : a.type === 'fade' ? 2.0 : 1.7;
    const t0 = a.target - air / 2;
    u.z = jump * Math.sin(Math.PI * Math.max(0, Math.min(1, (a.t - t0) / air)));
    u.frame = a.t > t0 ? 4 : 0;
    if (a.released && a.t > Math.max(a.relT + 220, t0 + air)) { act = null; u.z = 0; }
    return true;
  }
  const isLayupType = t => t === 'layup' || t === 'euro' || t === 'reverse' || t === 'floater';
  function dunkStep(u, dt) {
    const a = act, L = a.leap, hang = 260, fall = 280;
    const want = Math.atan2(-u.y, rimX() - u.x); u.face = turnToward(u.face, want, 16 * dt);
    if (a.t <= L) {
      const k = a.t / L, e = k * k * (3 - 2 * k);
      u.vx = (a.sx + (a.ex - a.sx) * e - u.x) / dt; u.vy = (a.sy + (a.ey - a.sy) * e - u.y) / dt;
      u.z = 4.2 * Math.sin(Math.PI / 2 * k); u.frame = 5;
    } else {
      u.vx = 0; u.vy = 0;
      if (!a.done) { a.done = true; finishDunk(u, a); }
      if (a.t <= L + hang) { u.z = 4.2; u.frame = 5; }
      else { const k = Math.min(1, (a.t - L - hang) / fall); u.z = 4.2 * (1 - k); u.frame = 0; if (k >= 1) { act = null; u.z = 0; } }
    }
    return true;
  }
  function finishDunk(u, a) { resolveDunk(user, a.type, a.oop ? a.timing : -1, true); }
  // A dunk at the rim (user or AI). Can be blocked or fouled in a game.
  function resolveDunk(si, type, timing, isUser) {
    const p = P[si], S = SH[type], cov = coverage(p.x, p.y, p.team);
    let pm = S.base * rf(rat(si, 'dunk')) / 1.14 * COVP()[cov] * fatigue(si);
    if (timing >= 0) pm *= Math.max(0.3, 1 - timing * 2.2);
    let blocked = -1, foul = 0;
    if (matchMode) { blocked = blockCheck(si, type, cov, 0.5); if (blocked < 0) foul = foulCheck(si, type, cov); }
    if (blocked >= 0) { lastShot = { type, grade: 'DUNK', cov, p: pm, made: false, three: false, dist: distRim(p.x, p.y), window: 0, blocked: true }; if (isUser) showTiming(-1, cov); matchBlocked(si, blocked, false); return; }
    const made = rng() < Math.min(0.98, pm);
    if (!matchMode) { stats.fga++; if (made) stats.fgm++; }
    else matchShotTaken(si, false, made, false, foul);
    if (isUser) showTiming(-1, cov);
    lastShot = { type, grade: 'DUNK', cov, p: pm, made, three: false, dist: distRim(p.x, p.y), window: 0 };
    const res = { kind: made ? 'make' : 'rim', pts: 2, si, team: p.team, ft: false, foul, three: false, dunk: true };
    if (made) { netDrop(); showResult(type === 'oop' ? 'ALLEY-OOP!' : 'DUNK!'); sfx(2); if (matchMode) matchMade(res); }
    else { ballState = 'held'; rimOut(10); showResult('RIM OUT'); if (matchMode) matchMissed(res); }
  }

  // ---------- release: grade the timing, roll the outcome, launch the ball ----------
  function release(u, a) {
    a.released = true; a.relT = a.t;
    resolveShot(user, a.type, a.t - a.target, { auto: !!a.auto, sx: a.sx, sy: a.sy, user: true });
  }
  // One released shot, from the user (meter timing) or the AI (simulated timing error). err = ms off the green.
  function resolveShot(si, type, err, o) {
    const u = P[si], S = SH[type], ft = type === 'ft', isUser = !!o.user;
    const d = distRim(u.x, u.y), three = !ft && isThree(o.sx, o.sy);
    const cov = ft ? 0 : coverage(u.x, u.y, u.team);
    const rk = ft ? 'ft' : S.rating === 'auto' ? (three ? 'three' : d < 10 ? 'close' : 'mid') : S.rating;
    const R = rf(rat(si, rk)), fat = fatigue(isUser && !matchMode ? undefined : si);
    const far = (!ft && d > 24) ? Math.max(0.15, 1 - 0.045 * (d - 24)) : 1;
    const w = S.green_ms * R * (ft ? 1 : COVW()[cov]) * fat * Math.max(0.4, far) * (isUser && optIndex('shot_meter') === 1 ? SCF.meteroff_bonus : 1);
    const ae = Math.abs(err);
    const g = o.auto ? 1 : ae <= w ? 0 : ae <= w * SCF.good_x ? 1 : ae <= w * SCF.slight_x ? 2 : 3;     // 0 excellent 1 good 2 slightly 3 very
    let p = S.base * R * (ft ? 1 : COVP()[cov]) * fat * far * [1, 1, SCF.slight_p, SCF.very_p][g];
    p = Math.max(0.02, Math.min(0.97, p));
    const lay = isLayupType(type);
    let blocked = -1, foul = 0;
    if (matchMode && !ft) { blocked = blockCheck(si, type, cov, 1); if (blocked < 0) foul = foulCheck(si, type, cov); }
    if (blocked >= 0) {
      lastShot = { type, grade: g, early: err < 0, cov, p, made: false, three, dist: d, window: w, err, blocked: true };
      if (isUser) { showTiming(g === 0 ? 0 : g * 2 - (err < 0 ? 1 : 0), cov); meterRes = 2; meterResT = 700; }
      matchBlocked(si, blocked, three); return;
    }
    const made = g === 0 ? true : rng() < p;
    if (!matchMode) { if (ft) { stats.fta++; if (made) stats.ftm++; } else { stats.fga++; if (three) stats.tpa++; if (made) { stats.fgm++; if (three) stats.tpm++; } } }
    else matchShotTaken(si, three, made, ft, foul);
    lastShot = { type, grade: g, early: err < 0, cov, p, made, three, dist: d, window: w, err };
    if (isUser) { showTiming(g === 0 ? 0 : g * 2 - (err < 0 ? 1 : 0), ft ? 5 : cov); meterRes = g === 0 ? 0 : g === 1 ? 1 : 2; meterResT = 700; }
    // the ball: leaves the hand above the head and flies to the rim (or short/long/off the rim)
    const hz = 8 + u.z;
    const T = lay ? (type === 'floater' ? 0.62 : 0.32) : 0.5 + d * 0.022;
    const apex = lay ? (type === 'floater' ? 15 : 11.5) : 10 + Math.max(4, d * 0.42);
    const pts = ft ? 1 : three ? 3 : 2;
    const res = { kind: 'make', pts, si, team: u.team, ft, foul, three, dunk: false };
    if (made) launch(ball.x, ball.y, hz, rimX(), 0, 10, apex, T, res);
    else if (g === 3 && !lay) {                                       // airball: short when early, long when late
      const k = err < 0 ? -2.6 : 2.2, dx = (rimX() - u.x) / (d || 1), dy = -u.y / (d || 1);
      res.kind = 'air'; launch(ball.x, ball.y, hz, rimX() + dx * k, dy * k, 0, apex, T * 1.15, res);
    } else {
      const ang = rng() * Math.PI * 2, off = 0.9;                     // hits the rim
      res.kind = 'rim'; launch(ball.x, ball.y, hz, rimX() + Math.cos(ang) * off, Math.sin(ang) * off, 10, apex, T, res);
    }
    sfx(1);
  }

  // ---------- the ball when nobody dribbles it ----------
  function launch(sx, sy, sz, ex, ey, ez, apex, T, res) {
    ballState = 'flight'; ballOwner = -1; fl.oop = false;
    fl.sx = sx; fl.sy = sy; fl.sz = sz; fl.ex = ex; fl.ey = ey; fl.ez = ez; fl.apex = Math.max(apex, sz + 1, ez + 1); fl.t = 0; fl.T = T; fl.res = res;
  }
  function flightZ(k) {     // quadratic through start, apex (at its natural time) and end
    const a = fl.apex, s = fl.sz, e = fl.ez;
    const r1 = Math.sqrt(a - s), r2 = Math.sqrt(a - e), km = r1 / (r1 + r2);
    return k <= km ? a - (a - s) * Math.pow((km - k) / km, 2) : a - (a - e) * Math.pow((k - km) / (1 - km), 2);
  }
  function netDrop() { ballState = 'net'; ballOwner = -1; ball.x = rimX(); ball.y = 0; ball.z = 10; ball.vx = 0; ball.vy = 0; ball.vz = -4; }
  function rimOut(z) {
    const ang = (atkDir() > 0 ? Math.PI : 0) + (rng() - 0.5) * 2.2;  // back out toward the court
    ballState = 'loose'; ballOwner = -1;
    ball.x = rimX() + Math.cos(ang) * 1.0; ball.y = Math.sin(ang) * 1.0; ball.z = z;
    const sp = 7 + rng() * 7; ball.vx = Math.cos(ang) * sp; ball.vy = Math.sin(ang) * sp; ball.vz = 6 + rng() * 5;
  }
  function ballStep(dt) {
    if (ballState === 'flight') {
      fl.t += dt; const k = Math.min(1, fl.t / fl.T);
      ball.x = fl.sx + (fl.ex - fl.sx) * k; ball.y = fl.sy + (fl.ey - fl.sy) * k; ball.z = flightZ(k);
      if (k >= 1) {
        const r = fl.res; fl.oop = false;
        if (r.kind === 'make') { netDrop(); showResult(r.pts === 3 ? '3PTS MADE!' : r.pts === 1 ? 'FT GOOD' : '2PTS MADE!'); sfx(2); if (matchMode) matchMade(r); }
        else if (r.kind === 'rim') { rimOut(10); showResult(r.ft ? 'FT MISSED' : 'MISS'); if (matchMode) matchMissed(r); }
        else if (r.kind === 'oopmiss') { rimOut(10.5); showResult('MISS'); }
        else { ballState = 'loose'; ball.vx = (fl.ex - fl.sx) / fl.T * 0.3; ball.vy = (fl.ey - fl.sy) / fl.T * 0.3; ball.vz = -8; showResult('AIRBALL'); if (matchMode) matchMissed(r); }
      }
      return;
    }
    if (ballState === 'net') {                                         // through the net, then drops to the floor
      ball.z += ball.vz * dt; ball.vz -= 20 * dt;
      if (ball.z <= 6) { ballState = 'loose'; ball.vx = (rng() - 0.7) * 4; ball.vy = (rng() - 0.5) * 4; }
      return;
    }
    if (ballState === 'loose') {
      ball.vz -= 32 * dt; ball.x += ball.vx * dt; ball.y += ball.vy * dt; ball.z += ball.vz * dt;
      if (ball.z <= 0) { ball.z = 0; if (Math.abs(ball.vz) > 2.5) { ball.vz = -ball.vz * 0.55; ball.vx *= 0.8; ball.vy *= 0.8; } else ball.vz = 0; }
      if (ball.z === 0 && ball.vz === 0) { const fr = Math.max(0, 1 - 1.6 * dt); ball.vx *= fr; ball.vy *= fr; }
      const lx = CT.halfL + CT.apron_ft, ly = CT.halfW + CT.apron_ft;   // seats wall
      if (Math.abs(ball.x) > lx) { ball.x = Math.sign(ball.x) * lx; ball.vx = -ball.vx * 0.5; }
      if (Math.abs(ball.y) > ly) { ball.y = Math.sign(ball.y) * ly; ball.vy = -ball.vy * 0.5; }
      if (matchMode) { matchLooseBall(); return; }                    // any player can grab it in a game
      const u = P[user];                                               // rebound: run into it to pick it up
      if (!act && Math.hypot(ball.x - u.x, ball.y - u.y) < 2.3 && ball.z < 5) { ballState = 'held'; ballOwner = user; sfx(1); }
    }
  }

  // ---------- feedback ----------
  function showType(t) { fbType = GC['fbs:' + t] || 0; fbTiming = 0; fbCov = 0; fbT = 1600; }
  function showTiming(i, cov) { fbTiming = i < 0 ? 0 : FBT[i]; fbCov = FBC[cov]; fbT = 1600; }
  let resX = 0;
  function showResult(s) { resC = GC['res:' + s] || 0; resT = 1500; resX = rimX(); }   // remembers which rim (possession may change)
  const FBT = [], FBC = [];
  const TIMING_LABELS = ['EXCELLENT', 'GOOD', 'GOOD', 'SLIGHTLY EARLY', 'SLIGHTLY LATE', 'VERY EARLY', 'VERY LATE'];
  // grade -> label index: 0 excellent, 1 good(early) 2 good(late) 3 slightly early 4 slightly late 5 very early 6 very late
  const COV_LABELS = ['WIDE OPEN', 'OPEN', 'LIGHTLY CONTESTED', 'HEAVILY CONTESTED', 'SMOTHERED', 'FREE THROW'];
  const SHOT_KEYS = ['jumper', 'pullup', 'stepback', 'fade', 'layup', 'euro', 'reverse', 'floater', 'dunk', 'standdunk', 'oop', 'ft', 'pump'];
  const RESULTS = ['2PTS MADE!', '3PTS MADE!', 'FT GOOD', 'FT MISSED', 'MISS', 'AIRBALL', 'DUNK!', 'ALLEY-OOP!', 'RIM OUT'];
  const MOVE_KEYS = ['crossover', 'inout', 'btl', 'btb', 'hesi', 'spin', 'stepback'];
  const MFC = [], MZC = [], MRC = [], AFC = [], AZC = [], ARC = [], BALLC = [], HD = [];
  function shootCostumes(n) {
    loadShootData();
    TIMING_LABELS.forEach((l, i) => { FBT[i] = n('fbt:' + l); });
    COV_LABELS.forEach((l, i) => { FBC[i] = n('fbc:' + l); });
    SHOT_KEYS.forEach(k => { GC['fbs:' + k] = n('fbs:' + k); });
    RESULTS.forEach(r => { GC['res:' + r] = n('res:' + r); });
    MOVE_KEYS.forEach(k => { GC['mvn:' + k] = n('mvn:' + k); });
    for (let i = 0; i <= 30; i++) { MFC[i] = n('mv:f:' + i); AFC[i] = n('ma:f:' + i); }
    for (let i = 1; i <= 12; i++) { MZC[i] = n('mv:z:' + i); AZC[i] = n('ma:z:' + i); }
    for (let i = 0; i < 3; i++) { MRC[i] = n('mv:r:' + i); ARC[i] = n('ma:r:' + i); }
    for (let i = 0; i < 8; i++) BALLC[i] = n(i ? 'ball:' + i : 'ball');
    for (let i = 0; i <= 9; i++) HD[i] = n('hd' + i);
    for (const k of ['hl:FG', 'hl:3PT', 'hl:FT']) LABW[n(k)] = COS[k] ? COS[k].w : 22;
    for (const k of ['mv:bg', 'ma:bg', 'hd/', 'stats:bg', 'hl:FG', 'hl:3PT', 'hl:FT', 'plsh', 'gl:FREE THROW SPOT  ·  HOLD SHOOT']) GC[k] = n(k);
  }

  // ---------- draw helpers (all costume numbers) ----------
  function drawShootHud(cx, cy) {
    const ppf = CT.px_per_ft, u = P[user], sx = u.x * ppf - cx, sy = u.y * ppf - cy + u.z * ppf * 0.5;
    // shot meter beside the player
    const a = act && act.kind === 'shot' ? act : null;
    if (a && meterVis && !a.released) {
      const fill = Math.max(0, Math.min(30, Math.round(a.t / a.meter * 30)));
      const S = SH[a.type], R = rf(rat(user, a.type === 'ft' ? 'ft' : 'mid'));
      const zi = Math.max(1, Math.min(12, Math.round((S.green_ms * R * 2 / a.meter) * 48 / 2)));
      if (optIndex('meter_style') === 1) { SN(GC['ma:bg'], sx, sy + 30); SN(AFC[fill], sx, sy + 30); SN(AZC[zi], sx, sy + 30); }
      else { SN(GC['mv:bg'], sx + 26, sy + 10); SN(MFC[fill], sx + 26, sy + 10); SN(MZC[zi], sx + 26, sy + 10); }
    } else if (meterRes >= 0 && meterResT > 0 && meterVis) {
      if (optIndex('meter_style') === 1) SN(ARC[meterRes], sx, sy + 30); else SN(MRC[meterRes], sx + 26, sy + 10);
    }
    // feedback: shot type, timing, coverage (2K popup above the shooter)
    if (fbT > 0) {
      let y = Math.min(sy + 62, 140);                                // the popup stays under the score bug / stats panel
      if (fbCov) SN(fbCov, sx, y);
      if (fbTiming) SN(fbTiming, sx, y + 18);
      if (fbType) SN(fbType, sx, y + 38);
    }
    if (mvnT > 0 && mvnC) SN(mvnC, sx, sy - (matchMode ? 58 : 44));   // a game puts the name plate + energy under the player first
    if (resT > 0 && resC) SN(resC, resX * ppf - cx - 60 * Math.sign(resX || 1), -cy + 34);
    if (matchMode) return;                                           // a game has its own score bug
    if (!act && ballOwner === user && ballState === 'held' && ftSpot(u)) SN(GC['gl:FREE THROW SPOT  ·  HOLD SHOOT'], 0, 150);
    // practice stats: FG m/a  3PT m/a  FT m/a
    SN(GC['stats:bg'], -306, 204);
    let x = -298;
    x = statPair(x, GC['hl:FG'], stats.fgm, stats.fga); x = statPair(x + 10, GC['hl:3PT'], stats.tpm, stats.tpa); statPair(x + 10, GC['hl:FT'], stats.ftm, stats.fta);
  }
  function statPair(x, lab, m, a) {
    SN(lab, x, 204); x += labW(lab) + 6;
    x = digits(x, m); SN(GC['hd/'], x + 4, 204); x += 9; return digits(x, a);
  }
  const LABW = {};
  function labW(c) { return LABW[c] || 22; }
  function digits(x, v) {
    v = Math.max(0, Math.floor(v));
    let d = 1; while (d * 10 <= v) d *= 10;
    while (d >= 1) { SN(HD[Math.floor(v / d) % 10], x + 4.5, 204); x += 9; d = Math.floor(d / 10); }
    return x;
  }
  function shootTimers(dt) {
    const ms = dt * 1000;
    if (fbT > 0) fbT -= ms; if (resT > 0) resT -= ms; if (mvnT > 0) mvnT -= ms; if (meterResT > 0) meterResT -= ms;
  }

  // Phase 4 hook: a foul sends the user to the line. Places him on the FT spot with the ball; SHOOT shoots it.
  function startFreeThrow() {
    const u = P[user]; u.x = CT.halfL - CT.ft_line_from_baseline_ft - 1; u.y = 0; u.vx = 0; u.vy = 0; u.face = 0;
    ballState = 'held'; ballOwner = user; act = null;
  }
