  // ===================== 5v5 GAME (Phase 4) =====================
  // Pasted into hh2k_core.js at //@@MATCH@@ (after the shooting code). One closure: it shares the input
  // layer, the draw list, the court (CT, MV), the players array P, the ball and the shooting model.
  //
  // PLAY NOW and CPU VS CPU: two of the 30 teams ("DATA teams", "DATA players" v3), five on five, NBA rules.
  // Every rule number and every tuning value is a row of "DATA rules" (one data file per system).
  // Practice (FEATURES > PRACTICE) is untouched: it runs with matchMode = false.
  //
  // Sides: P[0..4] = home (side 0), P[5..9] = away (side 1). P[i].team is the side, P[i].pid the roster
  // player in that slot (index into LG.players = team * 10 + roster slot). Slot j plays position j (PG..C).
  // Directions: home attacks +x in the first half and -x after it (dirOf). The "attack frame" of a side is
  // xr = x * dirOf(side): the rim it attacks is always at xr = +hoopX, its backcourt is xr < 0.
  //
  // State machine (MT.state):
  //   tip      jump ball (start of the game and of each overtime)
  //   live     ball in play; the game clock and the shot clock run
  //   dead     whistle: players walk to the next setup; the clock is stopped, except after a made basket
  //            (NBA: the clock only stops after a made basket in the last 2:00 of the 4th and of overtime)
  //   inbound  throw-in; the clocks start when the pass is touched
  //   ft       free throws (the user times his own with the shot meter; the CPU uses its rating)
  //   brk      between periods;  over  final buzzer, then the end-of-game screen
  //
  // Per-frame work: input, 10 players (AI think is staggered and timer-based), 45 body pairs, the ball and
  // the rule checks. No allocation in the frame loop except short-lived event objects (whistles, passes).

  let matchMode = false, cpuOnly = false;
  const LG = { teams: [], players: [], loaded: false };
  const MSEL = { home: 0, away: 1, cpu: false };          // set by the team select screen
  const RL = {};                                            // DATA rules
  const PNUM = ['team', 'slot', 'num', 'ovr', 'close', 'mid', 'three', 'layup', 'dunk', 'ft', 'handle', 'pass',
    'speed', 'def', 'steal', 'block', 'reb', 'height_in', 'skin'];
  function loadLeague() {
    if (LG.loaded) return; LG.loaded = true;
    const r = DATA.rules; if (r) for (const k in r.rows) RL[k] = parseFloat(r.rows[k].value);
    const t = DATA.teams;
    if (t) for (const k in t.rows) {
      const x = t.rows[k], id = +k.slice(1);
      LG.teams[id] = { id, city: x.city, name: x.name, abbr: x.abbr, c1: x.color1, c2: x.color2, arena: x.arena, ovr: +x.ovr };
    }
    const p = DATA.players;
    if (p) for (const k in p.rows) {
      if (k[0] !== 't') continue;                          // 'prac1' = the practice player
      const x = p.rows[k], o = { key: k, first: x.first, last: x.last, pos: x.pos, arch: x.arch };
      for (const f of PNUM) o[f] = +x[f];
      o.nm = o.first[0] + '. ' + o.last.toUpperCase();
      LG.players[o.team * 10 + o.slot] = o;
    }
  }

  // ---------- costume numbers, resolved once (rule 4) ----------
  let mcDone = false;
  const PB = [], PH = [], PJ = [], LOGO = { 120: [], 64: [], 22: [] }, SBT = [], TMT = [], VSL = [], VSR = [], NMC = [], NMW = [], NMP = [];
  const SD = {}, SBD = {}, SCD = [], BD = {}, GD = [], PER = [], BN = {}, ENB = [], MC = {}, CVP = [], ICC = [];
  function cn(k) { const c = COS[k]; if (!c) { missing.add(k); return 1; } return c.n; }
  function NM(pid, x, y) { const n = NMC[pid]; if (!n) return; for (let i = 0; i < n.c.length; i++) SN(n.c[i], x + 4 + n.x[i], y); }
  function cw(k) { const c = COS[k]; return c ? c.w : 0; }
  const BANNERS = ['TIP-OFF', 'JUMP BALL', 'SHOT CLOCK VIOLATION', '8 SECOND VIOLATION', 'BACKCOURT VIOLATION',
    '3 SECOND VIOLATION', 'DEFENSIVE 3 SECONDS', 'OUT OF BOUNDS', 'VIOLATION', 'SHOOTING FOUL', 'REACH-IN FOUL',
    'OFFENSIVE FOUL', 'AND ONE!', 'STEAL!', 'BLOCKED!', 'FOULED OUT', 'SUBSTITUTION', 'PICK AND ROLL',
    'END OF 1ST', 'HALFTIME', 'END OF 3RD', 'END OF REGULATION', 'END OF OT', 'OVERTIME', 'FINAL',
    'FREE THROW 1 OF 1', 'FREE THROW 1 OF 2', 'FREE THROW 2 OF 2', 'FREE THROW 1 OF 3', 'FREE THROW 2 OF 3', 'FREE THROW 3 OF 3'];
  const PERIODS = ['1ST', '2ND', '3RD', '4TH', 'OT', '2OT', '3OT', '4OT'];
  function matchCostumes() {
    if (mcDone) return; mcDone = true; loadLeague();
    for (let sk = 0; sk < 3; sk++) {
      PB[sk] = []; PH[sk] = [];
      for (let f = 0; f < 6; f++) PB[sk][f] = cn('pb:' + sk + ':' + f); PH[sk] = cn('ph:' + sk);
    }
    for (let t = 0; t < LG.teams.length; t++) {
      PJ[t] = [];
      for (let h = 0; h < 2; h++) PJ[t][h] = cn('pj:' + t + ':' + h);
      for (const px of [120, 64, 22]) LOGO[px][t] = cn('lg:' + t + ':' + px);
      SBT[t] = cn('sbt:' + t); TMT[t] = cn('tmt:' + t); VSL[t] = cn('vsl:' + t); VSR[t] = cn('vsr:' + t);
    }
    LG.players.forEach((p, pid) => {        // name -> glyph costumes + x offsets, built once (never per frame)
      const c = [], x = []; let w = 0;
      for (const ch of p.nm) { const k = 'gl:' + ch; if (!COS[k]) continue; if (ch !== ' ') { c.push(cn(k)); x.push(w); } w += cw(k) - 4; }
      NMC[pid] = { c, x }; NMW[pid] = w + 4;
      NMP[pid] = cn('nmp:' + Math.min(176, Math.max(48, 48 + Math.ceil((w + 4 + 10 - 48) / 16) * 16)));   // name plate, >= 5 px each side
    });
    for (const ch of '0123456789:.') SD[ch] = cn('sd' + ch);
    MC.sdw = cw('sd0'); MC.sdcw = cw('sd:');
    for (const ch of '0123456789:.') SBD[ch] = cn('sbd' + ch);
    MC.sbw = cw('sbd0'); MC.sbcw = cw('sbd:');
    for (let d = 0; d < 10; d++) { SCD[d] = cn('sc' + d); GD[d] = cn('gd' + d); }
    MC.scw = cw('sc0'); MC.gdw = cw('gd0');
    for (const ch of '0123456789-') BD[ch] = cn('bd' + ch);
    MC.bdw = cw('bd0');
    PERIODS.forEach((p, i) => { PER[i] = cn('per:' + p); });
    for (const b of BANNERS) BN[b] = cn('bn:' + b);
    for (let i = 0; i <= 20; i++) ENB[i] = cn('enb:' + i);
    for (const k of ['sb:bg', 'sb:sc', 'sb:poss', 'sb:bonus', 'ring', 'ring:d']) MC[k] = cn(k);
    for (let i = 0; i < 5; i++) CVP[i] = SCF['covp_' + i];
    // match screens' 2K26 stage backdrop ('match', appended last by build.py): number resolved by name once here
    const st = runtime.getTargetForStage(), bi = st ? st.getCostumes().findIndex(c => c.name === 'match') : -1;
    MC.bg = bi >= 0 ? bi + 1 : 6;
  }

  // ---------- game state ----------
  const MT = {
    tid: [0, 1], userSide: 0, roster: [[], []], on: [[0, 1, 2, 3, 4], [0, 1, 2, 3, 4]], lock: [[0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
    score: [0, 0], period: 1, qlen: 300, clock: 300, shot: 24, off: 0, tf: [0, 0], gt: 0,
    state: 'tip', stT: 0, deadT: 0, next: null, clockRun: false, buzzer: false,
    box: [], EN: [], front: false, backT: 0, holdT: 0, lastTouch: 0, lastHolder: -1, rimHit: false, shotLive: false, reb: false,
    lastPass: null, astPid: -1, pass: null, tipWin: 0, tipJump: -1, tipDone: false, ft: null, inb: -1, flip: 1, d3: new Float64Array(10),
    pend: [], subFlash: false, banner: 0, bannerT: 0, bnPid: -1, iconT: 0, icon: [-1, -1, -1, -1], jumpT: -1e9,
    helper: -1, play: 0, playT: 0, recorded: false, lastEvent: '', events: [],
  };
  const OPP = i => (i < 5 ? i + 5 : i - 5);                 // man-to-man matchup: same slot on the other side
  function dirOf(s) { const d = s === 0 ? 1 : -1; return MT.period >= 3 ? -d : d; }
  function atkDir() { return matchMode ? dirOf(MT.off) : 1; }
  const BX = i => MT.box[P[i].pid];
  function newBox() { return { pts: 0, reb: 0, oreb: 0, ast: 0, stl: 0, blk: 0, fgm: 0, fga: 0, tpm: 0, tpa: 0, ftm: 0, fta: 0, pf: 0, to: 0, sec: 0 }; }
  function lvl(s) { return cpuOnly || s === MT.userSide ? 1 : optIndex('difficulty'); }     // teammates play at PRO
  const SIGMA = [2.0, 1.7, 1.5, 1.3, 1.1], REACT = [4, 6, 8, 10, 13], STEALM = [0.5, 0.8, 1, 1.2, 1.5];
  function gauss() { let u = 0; for (let i = 0; i < 6; i++) u += rng(); return (u - 3) / 0.7071; }
  function ev(s) { MT.lastEvent = s; MT.events.push(s); if (MT.events.length > 40) MT.events.shift(); }   // test log

  function matchStart() {
    matchCostumes();
    matchMode = true; cpuOnly = !!MSEL.cpu;
    MT.tid[0] = MSEL.home; MT.tid[1] = MSEL.away; MT.userSide = cpuOnly ? -1 : 0;
    for (let s = 0; s < 2; s++) {
      MT.roster[s] = []; for (let j = 0; j < 10; j++) { const pid = MT.tid[s] * 10 + j; MT.roster[s].push(pid); MT.EN[pid] = 100; MT.box[pid] = newBox(); }
      MT.on[s] = [0, 1, 2, 3, 4]; MT.lock[s] = [0, 0, 0, 0, 0];
    }
    for (let i = 0; i < NP; i++) {
      const p = P[i], s = i < 5 ? 0 : 1; p.team = s; p.z = 0; p.vx = 0; p.vy = 0; p.ai = null; p.cool = 0; p.paintT = 0;
      p.st = 100; p.gas = false; p.sinceS = 9; p.spr = false; p.mode = 'spot'; p.modeT = 0; p.think = rng() * 0.5;
      seat(i, MT.roster[s][i % 5]);
    }
    MT.score[0] = MT.score[1] = 0; MT.period = 1; MT.qlen = [3, 5, 8, 10, 12][optIndex('quarter')] * 60; MT.clock = MT.qlen;
    MT.shot = RL.shot_clock; MT.tf[0] = MT.tf[1] = 0; MT.pend = []; MT.buzzer = false; MT.gt = 0; MT.recorded = false;
    MT.lastPass = null; MT.pass = null; MT.ft = null; MT.events = []; MT.st = { pass: 0, int: 0, strip: 0, viol: 0, made: 0, ast: 0 }; MT.bannerT = 0; MT.iconT = 0;
    shootReset(); act = null; stamina = 100; gassed = false; gameLastT = 0; camLock = null;
    startTip();
    const c = matchCamTarget(); camX = c[0]; camY = c[1];
    dirty = true;
  }
  // put roster player pid into P slot i (start, substitution)
  function seat(i, pid) {
    const p = P[i]; p.pid = pid; p.en = MT.EN[pid]; p.st = 100; p.gas = false; p.paintT = 0;
    const pl = LG.players[pid]; p.sk = pl ? pl.skin : 0; p.pj = PJ[MT.tid[p.team]][p.team === 0 ? 0 : 1];
  }
  function setUser(i) {
    if (cpuOnly || i === user) return;
    if (act && (act.kind === 'move' || act.kind === 'pump' || act.kind === 'jump' || act.kind === 'reach')) act = null;
    P[user].ai = null; user = i; stamina = P[i].st; gassed = P[i].gas; dirty = true;
  }
  function nearestOf(side, x, y, skip) {
    let b = -1, bd = 1e9;
    for (let j = 0; j < 5; j++) { const i = side * 5 + j; if (i === skip) continue; const d = Math.hypot(P[i].x - x, P[i].y - y); if (d < bd) { bd = d; b = i; } }
    return b;
  }
  function banner(label, pid) { MT.banner = BN[label] || 0; MT.bannerT = 2.0; MT.bnPid = pid === undefined ? -1 : pid; ev(label); }

  // ---------- tip-off ----------
  const TIPSPOT = [[-10, 0], [-6, 10], [-6, -10], [6, 14], [-1.3, 0]];   // attack frame by slot; the C jumps
  function startTip() {
    MT.state = 'tip'; MT.stT = 0; MT.tipDone = false; MT.tipJump = -1; MT.clockRun = false; MT.off = 0;
    MT.front = false; MT.backT = 0; MT.shot = RL.shot_clock; MT.rimHit = false; MT.shotLive = false; MT.reb = false; MT.lastPass = null;
    for (let i = 0; i < NP; i++) {
      const p = P[i], s = p.team, D = dirOf(s), sp = TIPSPOT[i % 5];
      p.x = sp[0] * D; p.y = sp[1] * (s ? -1 : 1); p.vx = p.vy = 0; p.z = 0; p.ai = null; p.frame = 0;
      p.face = Math.atan2(-p.y, -p.x); p.k = dirIndex(p.face); p.tx = p.x; p.ty = p.y;
    }
    ballState = 'tip'; ballOwner = -1; ball.x = 0; ball.y = 0; ball.z = 5; act = null;
    if (!cpuOnly) { user = 4; stamina = P[4].st; }
    banner(MT.period > 4 ? 'JUMP BALL' : 'TIP-OFF');
  }
  function tipStep() {
    const t = MT.stT;
    if (t < 1.0) { ball.x = 0; ball.y = 0; ball.z = 5; }
    else if (!MT.tipDone) { const k = Math.min(1, (t - 1.0) / 0.8); ball.z = 5 + 12 * (1 - (1 - k) * (1 - k)); }
    for (const i of [4, 9]) {                                       // the two centres jump
      const k = (t - 1.45) / 0.5; P[i].z = k > 0 && k < 1 ? 3.2 * Math.sin(Math.PI * k) : 0; P[i].frame = k > 0 && k < 1 ? 4 : 0;
    }
    if (t >= 1.8 && !MT.tipDone) {
      MT.tipDone = true;
      const sc = i => LG.players[P[i].pid].reb / 99 * 0.5 + (LG.players[P[i].pid].height_in - 80) / 20;
      let p0 = 0.5 + (sc(4) - sc(9)) * 0.6;
      if (MT.userSide === 0) p0 += MT.tipJump >= 1.5 && MT.tipJump <= 1.85 ? 0.2 : MT.tipJump >= 0 ? -0.05 : 0;
      p0 = Math.max(0.1, Math.min(0.9, p0));
      const w = rng() < p0 ? 0 : 1; MT.tipWin = w;
      launchPass(w * 5 + 4, w * 5, 'tip');                         // tapped to the point guard
      ev('TIP WON ' + w);
    }
  }

  // ---------- passing ----------
  // A pass flies to the receiver's hands (it homes in on him, so a moving receiver still catches it).
  // Interceptions are decided at release: a defender close to the passing lane can jump it.
  function launchPass(from, to, kind) {
    if (kind !== 'tip') MT.st.pass++;
    const a = P[from], b = P[to], spd = kind === 'tip' ? 30 : RL['pass_' + kind] || 40;
    let ex = b.x + b.vx * 0.25, ey = b.y + b.vy * 0.25;
    const L = Math.hypot(ex - ball.x, ey - ball.y), dur = Math.max(0.22, L / spd);
    let thief = -1, tk = 0;
    if (kind !== 'tip') {
      const lane = RL.int_lane * (kind === 'bounce' ? 0.8 : kind === 'lob' ? 0.55 : 1), dx = ex - a.x, dy = ey - a.y, L2 = dx * dx + dy * dy || 1;
      for (let j = 0; j < NP; j++) {
        if (P[j].team === a.team || P[j].z > 0.5) continue;
        const t = Math.max(kind === 'lob' ? 0.7 : 0.12, Math.min(0.92, ((P[j].x - a.x) * dx + (P[j].y - a.y) * dy) / L2));
        const d = Math.hypot(a.x + dx * t - P[j].x, a.y + dy * t - P[j].y);
        if (d >= lane) continue;
        let pi = (1 - d / lane) * RL.int_base * (rat(j, 'steal') / 75) * (1.3 - rat(from, 'pass') / 200) * STEALM[lvl(P[j].team)];
        if (j === user && !cpuOnly) pi *= 0.7;
        if (rng() < pi) { thief = j; tk = t; break; }
      }
    }
    const q = MT.pass || (MT.pass = {});
    q.from = from; q.to = thief >= 0 ? thief : to; q.want = to; q.kind = kind; q.thief = thief >= 0; q.t = 0;
    q.sx = ball.x; q.sy = ball.y; q.sz = Math.max(3, ball.z); q.ez = kind === 'lob' ? 8.5 : 4.5;
    q.ex = thief >= 0 ? a.x + (ex - a.x) * tk : ex; q.ey = thief >= 0 ? a.y + (ey - a.y) * tk : ey; q.T = thief >= 0 ? Math.max(0.15, dur * tk) : dur;
    ballState = 'pass'; ballOwner = -1; MT.lastTouch = a.team; MT.iconT = 0;
    if (from === user && act && (act.kind === 'move' || act.kind === 'pump')) act = null;
    a.mode = 'spot'; a.modeT = 0; a.think = 0.6;
    if (!cpuOnly && a.team === MT.userSide && kind !== 'tip') setUser(to);      // 2K: control follows the pass
    if (kind !== 'tip') sfx(1);
  }
  function passStep(dt) {
    const q = MT.pass; q.t += dt; const k = Math.min(1, q.t / q.T);
    if (!q.thief) { const r = P[q.to], f = Math.min(1, dt * 8); q.ex += (r.x + Math.cos(r.face) * 0.8 - q.ex) * f; q.ey += (r.y + Math.sin(r.face) * 0.8 - q.ey) * f; }
    ball.x = q.sx + (q.ex - q.sx) * k; ball.y = q.sy + (q.ey - q.sy) * k;
    if (q.kind === 'bounce') ball.z = k < 0.55 ? q.sz * (1 - k / 0.55) : q.ez * (k - 0.55) / 0.45;
    else if (q.kind === 'lob') ball.z = q.sz + (q.ez - q.sz) * k + 4 * (RL.lob_apex - Math.max(q.sz, q.ez)) * k * (1 - k);
    else if (q.kind === 'tip') ball.z = q.sz + (q.ez - q.sz) * k;
    else ball.z = q.sz + (q.ez - q.sz) * k + Math.sin(Math.PI * k) * 1.2;
    if (k >= 1) catchPass();
  }
  function catchPass() {
    const q = MT.pass, r = q.to;
    if (q.thief) {
      const b = MT.box[P[q.from].pid]; b.to++; BX(r).stl++; MT.st.int++;
      if (MT.state === 'inbound') { MT.state = 'live'; MT.clockRun = true; }
      banner('STEAL!', P[r].pid); gainBall(r, 'steal'); return;
    }
    if (Math.hypot(P[r].x - ball.x, P[r].y - ball.y) > 4) {           // overthrown: loose ball
      ballState = 'loose'; ball.vx = (q.ex - q.sx) / q.T * 0.35; ball.vy = (q.ey - q.sy) / q.T * 0.35; ball.vz = 0;
      if (MT.state !== 'live') { MT.state = 'live'; MT.clockRun = true; }
      return;
    }
    if (MT.state === 'tip' || MT.state === 'inbound') { MT.state = 'live'; MT.clockRun = true; MT.stT = 0; }
    if (q.kind !== 'tip') { MT.lastPass = MT.lastPass || {}; MT.lastPass.pid = P[q.from].pid; MT.lastPass.team = P[q.from].team; MT.lastPass.to = r; MT.lastPass.t = MT.gt; }
    gainBall(r, 'pass');
    // alley-oop: a lob caught near the rim by a player who can dunk is finished in the air
    if (q.kind === 'lob' && distRim(P[r].x, P[r].y) < 10 && rat(r, 'dunk') >= 55) aiShot(r, 'oop');
  }
  function gainBall(i, how) {
    const s = P[i].team;
    ballState = 'held'; ballOwner = i; MT.holdT = 0; MT.lastTouch = s; MT.lastHolder = i; MT.iconT = 0;
    P[i].mode = 'hold'; P[i].modeT = 0; P[i].think = 0.3 + rng() * 0.3;
    if (MT.reb && how === 'loose') { const b = BX(i); b.reb++; if (s === MT.off) b.oreb++; MT.reb = false; }
    if (s !== MT.off) changePoss(s);
    else if (MT.rimHit) MT.shot = Math.max(MT.shot, RL.shot_clock_oreb);     // offensive rebound off the rim: 14
    MT.rimHit = false; MT.shotLive = false;
    if (!cpuOnly && s === MT.userSide) setUser(i);
  }
  function changePoss(s) {
    MT.off = s; MT.shot = RL.shot_clock; MT.backT = 0; MT.front = false; MT.flip = rng() < 0.5 ? 1 : -1; MT.play = 0;
    for (let i = 0; i < NP; i++) { P[i].paintT = 0; MT.d3[i] = 0; if (P[i].mode !== 'hold') { P[i].mode = 'spot'; P[i].modeT = 0; } }
    if (!cpuOnly && s !== MT.userSide) setUser(nearestOf(MT.userSide, ball.x, ball.y, -1));
  }

  // ---------- shots: hooks called by hh2k_shoot.js ----------
  // A shot or dunk is starting: nearby defenders close out and jump to contest it.
  function matchShotStart(si) {
    if (!matchMode) return;
    MT.iconT = 0;
    for (let j = 0; j < NP; j++) {
      if (P[j].team === P[si].team || (j === user && !cpuOnly) || P[j].ai) continue;
      const d = Math.hypot(P[j].x - P[si].x, P[j].y - P[si].y);
      if (d < 7) P[j].ai = { kind: 'contest', t: 0, delay: 180 + rng() * 260 + d * 25 };
    }
  }
  // Block: returns the blocker's slot or -1. Open shots are never blocked. The user only blocks when he jumps.
  function blockCheck(si, type, cov, mult) {
    if (cov < 2) return -1;
    const s = P[si], inside = isLayupType(type) || type === 'dunk' || type === 'standdunk' || type === 'oop';
    const base = inside ? RL.block_inside : RL.block_jumper, reach = inside ? 5 : 4.2, hs = LG.players[s.pid].height_in;
    for (let j = 0; j < NP; j++) {
      if (P[j].team === s.team) continue;
      const d = Math.hypot(P[j].x - s.x, P[j].y - s.y); if (d > reach) continue;
      let p = base * mult * Math.pow(rat(j, 'block') / 70, 1.6) * (1 + (LG.players[P[j].pid].height_in - hs) / 24) * (1 - d / reach) * 1.6;
      if (j === user && !cpuOnly) p *= (act && act.kind === 'jump') || T - MT.jumpT < 450 ? 2.4 : 0.2;
      if (rng() < p) return j;
    }
    return -1;
  }
  // Shooting foul: returns fouler slot + 1, or 0 (no foul). Contact is likelier on contested shots at the rim.
  function foulCheck(si, type, cov) {
    if (cov < 2) return 0;
    const inside = isLayupType(type) || type === 'dunk' || type === 'standdunk' || type === 'oop';
    let p = (inside ? RL.foul_inside : RL.foul_jumper) * (cov >= 4 ? 1.5 : cov === 3 ? 1 : 0.5);
    const d = nearestOf(1 - P[si].team, P[si].x, P[si].y, -1); if (d < 0) return 0;
    p *= 1.3 - rat(d, 'def') / 150;
    if (d === user && !cpuOnly && down[IDX.POST_UP]) p *= 1.25;
    return rng() < p ? d + 1 : 0;
  }
  function matchBlocked(si, j, three) {
    const b = BX(si); b.fga++; if (three) b.tpa++; BX(j).blk++;
    banner('BLOCKED!', P[j].pid);
    const s = P[si], d = distRim(s.x, s.y) || 1, ux = (s.x - rimX()) / d, uy = s.y / d;
    ballState = 'loose'; ballOwner = -1; ball.z = 7; ball.vx = ux * 11 + (rng() - 0.5) * 6; ball.vy = uy * 11 + (rng() - 0.5) * 6; ball.vz = 3;
    MT.reb = true; MT.rimHit = false; MT.shotLive = false; MT.lastTouch = P[j].team; MT.front = false;
    if (j !== user || cpuOnly) P[j].ai = { kind: 'contest', t: 0, delay: 0 };
    sfx(3);
    if (MT.buzzer) endPeriod();
  }
  function matchShotTaken(si, three, made, ft, foul) {
    const b = BX(si), lp = MT.lastPass;   // assist candidate: a pass caught by the shooter within 5 s of the release
    MT.astPid = !ft && lp && lp.to === si && lp.team === P[si].team && MT.gt - lp.t < 5 ? lp.pid : -1;
    if (ft) { b.fta++; if (made) b.ftm++; }
    else if (!(foul && !made)) { b.fga++; if (three) b.tpa++; if (made) { b.fgm++; if (three) b.tpm++; } }   // a fouled miss is not an attempt
    MT.shotLive = true; MT.rimHit = false; MT.lastTouch = P[si].team;
  }
  function addPts(si, n) {
    MT.score[P[si].team] += n; BX(si).pts += n;
  }
  function matchMade(res) {
    MT.shotLive = false;
    addPts(res.si, res.pts); if (!res.ft) MT.st.made++;
    if (!res.ft && MT.astPid >= 0) { MT.box[MT.astPid].ast++; MT.st.ast++; }
    MT.astPid = -1;
    MT.lastPass = null;
    ev('MADE ' + res.pts + ' side ' + res.team);
    if (res.ft) { ftResult(true, res); return; }
    if (res.foul) { callFoul(res.foul - 1, res.si, 'shoot', 1); return; }       // and-one
    madeBasket(res.team);
  }
  function matchMissed(res) {
    MT.shotLive = false;
    if (res.ft) { ftResult(false, res); return; }
    if (res.foul) { callFoul(res.foul - 1, res.si, 'shoot', res.three ? 3 : 2); return; }
    MT.rimHit = res.kind === 'rim'; MT.reb = true;
    if (MT.buzzer) endPeriod();
  }
  // loose ball (rebounds, blocks, deflections): the closest player who can reach it takes it
  function matchLooseBall() {
    if (MT.state !== 'live') return;
    if (ball.z < 0.6 && (Math.abs(ball.x) > CT.halfL || Math.abs(ball.y) > CT.halfW)) { outOfBounds(1 - MT.lastTouch); return; }
    if (ball.z > 10) return;
    let best = -1, bs = 1e9;
    for (let i = 0; i < NP; i++) {
      const p = P[i];
      if (p.ai && (p.ai.kind === 'shot' || p.ai.kind === 'dunk')) continue;
      if (i === user && !cpuOnly && act && (act.kind === 'shot' || act.kind === 'dunk')) continue;
      const r = rat(i, 'reb'), reach = 1.9 + r / 99 * 1.1 + (p.z > 0.5 ? 1 : 0);
      const zr = 6.5 + (LG.players[p.pid].height_in - 78) / 12 + p.z * 1.2;
      const d = Math.hypot(ball.x - p.x, ball.y - p.y);
      if (d < reach && ball.z < zr) { const sc = d - r / 60 + rng() * 0.6; if (sc < bs) { bs = sc; best = i; } }
    }
    if (best >= 0) gainBall(best, 'loose');
  }

  // ---------- whistles, inbounds, free throws ----------
  function whistle(label, secs, next, pid) {
    MT.state = 'dead'; MT.stT = 0; MT.deadT = secs; MT.next = next; MT.clockRun = false; MT.iconT = 0; MT.lastPass = null;
    if (label) banner(label, pid);
    if (act && (act.kind === 'move' || act.kind === 'pump' || act.kind === 'jump' || act.kind === 'reach')) act = null;
    if (ballState === 'pass') { ballState = 'loose'; ball.vx = ball.vy = 0; }
    applySubs();
    sfx(3);
  }
  function sideSpot(side, x, ys) {            // throw-in spot on the sideline nearest x
    return { kind: 'inb', side, x: Math.max(-CT.halfL + 4, Math.min(CT.halfL - 4, x)), y: (ys || -1) * (CT.halfW + 1.2), base: false };
  }
  function violation(label, who) {
    const s = MT.off, h = who >= 0 && P[who].team === s ? who : MT.lastHolder >= 0 && P[MT.lastHolder].team === s ? MT.lastHolder : -1;
    if (h >= 0) BX(h).to++; MT.st.viol++; MT.st[label] = (MT.st[label] || 0) + 1; ev("V " + label);
    whistle(label, RL.dead_s, sideSpot(1 - s, ball.x, Math.sign(ball.y)), h >= 0 ? P[h].pid : -1);
  }
  function outOfBounds(toSide) {
    if (toSide !== MT.off) { const h = MT.lastHolder; if (h >= 0 && P[h].team === MT.off) BX(h).to++; }
    whistle('OUT OF BOUNDS', RL.dead_s, sideSpot(toSide, ball.x, Math.sign(ball.y)));
  }
  function madeBasket(scorer) {
    const late = MT.period >= 4 && MT.clock <= 120;
    const rx = CT.hoopX * dirOf(scorer);
    MT.state = 'dead'; MT.stT = 0; MT.deadT = RL.made_s; MT.clockRun = !late; MT.iconT = 0;
    MT.next = { kind: 'inb', side: 1 - scorer, x: Math.sign(rx) * (CT.halfL + 1.2), y: rng() < 0.5 ? -4 : 4, base: true };
    if (late) applySubs();
    if (MT.buzzer) endPeriod();
  }
  // kind: 'shoot' (n free throws), 'reach' (non-shooting), 'charge' (offensive), 'tech' (defensive 3 s)
  function callFoul(f, v, kind, n) {
    const d = P[f].team, lim = MT.period > 4 ? RL.bonus_ot : RL.bonus;
    if (kind !== 'tech') { const b = BX(f); b.pf++; if (b.pf >= RL.foul_out) ev('FOULED OUT ' + P[f].pid); }
    if (kind === 'charge') { BX(f).to++; whistle('OFFENSIVE FOUL', RL.dead_s, sideSpot(1 - d, P[f].x, Math.sign(P[f].y)), P[f].pid); return; }
    if (kind !== 'tech') MT.tf[d]++;
    const label = kind === 'shoot' ? (n === 1 ? 'AND ONE!' : 'SHOOTING FOUL') : kind === 'tech' ? 'DEFENSIVE 3 SECONDS' : 'REACH-IN FOUL';
    if (kind === 'shoot' || kind === 'tech') { whistle(label, RL.dead_s, { kind: 'ft', shooter: v, n, after: kind === 'tech' ? 'retain' : '' }, P[f].pid); return; }
    if (MT.tf[d] >= lim) { whistle(label, RL.dead_s, { kind: 'ft', shooter: v, n: 2, after: '' }, P[f].pid); return; }
    MT.shot = Math.max(MT.shot, RL.foul_reset);                         // NBA: a defensive foul resets the shot clock to 14
    whistle(label, RL.dead_s, sideSpot(P[v].team, P[v].x, Math.sign(P[v].y)), P[f].pid);
  }
  function beginNext() {
    const n = MT.next; MT.next = null;
    if (!n) { MT.state = 'live'; return; }
    if (n.kind === 'inb') startInbound(n.side, n.x, n.y, n.base);
    else if (n.kind === 'ft') startFT(n.shooter, n.n, n.after);
    else if (n.kind === 'end') endPeriod();
  }
  function startInbound(side, x, y, base) {
    if (side !== MT.off) changePoss(side);
    MT.state = 'inbound'; MT.stT = 0; MT.clockRun = !!base && !(MT.period >= 4 && MT.clock <= 120);   // after a make the clock keeps running
    const ib = side * 5 + (base ? 3 : 1), p = P[ib];
    p.x = x; p.y = y; p.vx = p.vy = 0; p.ai = null; p.face = Math.atan2(-y, -x * 0.3); p.k = dirIndex(p.face);
    MT.inb = ib; ballState = 'held'; ballOwner = ib; MT.lastHolder = ib; MT.lastTouch = side; MT.holdT = 0;
    MT.front = x * dirOf(side) > 0;
    if (!cpuOnly && side === MT.userSide) setUser(side * 5);
  }
  function inboundStep() {
    if (MT.inb < 0 || ballState !== 'held' || ballOwner !== MT.inb || MT.stT < RL.inbound_s) return;
    const ib = MT.inb, s = P[ib].team; let r = -1, bs = -1e9;
    for (let j = 0; j < 5; j++) {
      const i = s * 5 + j; if (i === ib) continue;
      const d = Math.hypot(P[i].x - P[ib].x, P[i].y - P[ib].y); if (d > 34) continue;
      let open = 99; for (let o = 0; o < 5; o++) { const q = P[(1 - s) * 5 + o]; open = Math.min(open, Math.hypot(q.x - P[i].x, q.y - P[i].y)); }
      const sc = Math.min(open, 8) - d * 0.08 + (j === 0 ? 2 : 0);
      if (sc > bs) { bs = sc; r = i; }
    }
    if (r < 0) r = s * 5 + (ib % 5 === 0 ? 1 : 0);
    MT.inb = -1; launchPass(ib, r, 'chest');
  }
  const LANE = [[38.5, 9], [38.5, -9], [35, 9], [35, -9], [31.5, 9], [31.5, -9]];
  function ftSetup(i, out) {                   // where each player stands for a free throw (attack frame of the shooter)
    const f = MT.ft, s = P[f.shooter].team, D = dirOf(s), j = i % 5, def = P[i].team !== s;
    let xr, y;
    if (i === f.shooter) { xr = CT.halfL - CT.ft_line_from_baseline_ft - 1; y = 0; }
    else if (def && j >= 2) { const l = LANE[j === 2 ? 4 : j - 3]; xr = l[0]; y = l[1]; }
    else if (!def && j >= 3) { const l = LANE[j - 1]; xr = l[0]; y = l[1]; }
    else { xr = 18 + j * 1.5; y = (j % 2 ? 1 : -1) * (12 + (def ? 3 : 0)); }
    out[0] = xr * D; out[1] = y;
  }
  const TMP = [0, 0];
  function startFT(shooter, n, after) {
    const s = P[shooter].team;
    MT.state = 'ft'; MT.stT = 0; MT.clockRun = false; MT.off = s;
    MT.ft = { shooter, n, k: 1, after, ready: false, shooting: false };
    for (let i = 0; i < NP; i++) { const p = P[i]; ftSetup(i, TMP); p.x = TMP[0]; p.y = TMP[1]; p.vx = p.vy = 0; p.ai = null; p.z = 0; p.tx = p.x; p.ty = p.y; }
    P[shooter].face = dirOf(s) > 0 ? 0 : Math.PI; P[shooter].k = dirIndex(P[shooter].face);
    ballState = 'held'; ballOwner = shooter; act = null;
    if (!cpuOnly && s === MT.userSide) setUser(shooter);
    banner('FREE THROW 1 OF ' + n, P[shooter].pid);
  }
  function ftStep() {
    const f = MT.ft; if (!f) return;
    if (!f.ready && MT.stT >= RL.ft_s) {
      f.ready = true; ballState = 'held'; ballOwner = f.shooter; ball.z = 4;
      const p = P[f.shooter]; ftSetup(f.shooter, TMP); p.x = TMP[0]; p.y = TMP[1]; p.vx = p.vy = 0;
    }
    if (!f.ready || f.shooting) return;
    if (!cpuOnly && f.shooter === user) { if (act && act.kind === 'shot') f.shooting = true; }
    else if (MT.stT >= RL.ft_s + 0.6) { aiShot(f.shooter, 'ft'); f.shooting = true; }
  }
  function ftResult(made, res) {
    const f = MT.ft; if (!f) return;
    f.shooting = false;
    if (f.k < f.n) { f.k++; f.ready = false; MT.stT = 0; banner('FREE THROW ' + f.k + ' OF ' + f.n, P[f.shooter].pid); return; }
    const s = P[f.shooter].team; MT.ft = null;
    if (f.after === 'retain') { MT.state = 'dead'; MT.stT = 0; MT.deadT = 0.8; MT.next = sideSpot(s, 0, -1); return; }
    if (made) { if (MT.buzzer) { endPeriod(); return; } madeBasket(s); return; }
    if (res.kind === 'air') { whistle('VIOLATION', RL.dead_s, sideSpot(1 - s, 20 * dirOf(s), -1)); return; }
    if (MT.buzzer) { endPeriod(); return; }
    MT.state = 'live'; MT.clockRun = true; MT.rimHit = true; MT.reb = true;     // live rebound off the last miss
  }

  // ---------- periods ----------
  function clockTick(dt) {
    MT.clock -= dt; MT.gt += dt;
    if (MT.state === 'live' && !MT.rimHit) MT.shot -= dt;
    for (let i = 0; i < NP; i++) MT.box[P[i].pid].sec += dt;
    if (MT.clock <= 0) {
      MT.clock = 0; MT.buzzer = true; ev('BUZZER');
      if (!MT.shotLive && (MT.state === 'live' || MT.state === 'dead' || MT.state === 'inbound')) endPeriod();
    }
  }
  function endPeriod() {
    if (MT.state === 'brk' || MT.state === 'over') return;
    const p = MT.period, tied = MT.score[0] === MT.score[1];
    MT.clockRun = false; MT.buzzer = false; MT.shotLive = false; MT.stT = 0; MT.ft = null; MT.next = null;
    if (ballState === 'pass' || ballState === 'held') { ballState = 'loose'; ballOwner = -1; ball.vx = ball.vy = 0; }
    if (p >= 4 && !tied) { MT.state = 'over'; banner('FINAL'); recordResult(); sfx(2); return; }
    MT.state = 'brk';
    banner(p === 1 ? 'END OF 1ST' : p === 2 ? 'HALFTIME' : p === 3 ? 'END OF 3RD' : p === 4 ? 'END OF REGULATION' : 'END OF OT');
    const add = p === 2 ? RL.en_half : RL.en_break;
    for (let s = 0; s < 2; s++) for (const pid of MT.roster[s]) MT.EN[pid] = Math.min(100, MT.EN[pid] + add);
    for (let i = 0; i < NP; i++) P[i].en = MT.EN[P[i].pid];
    MT.tf[0] = MT.tf[1] = 0;
  }
  function nextPeriod() {
    MT.period++; MT.clock = MT.period > 4 ? Math.min(RL.ot_min * 60, MT.qlen) : MT.qlen; MT.shot = RL.shot_clock; MT.buzzer = false;
    applySubs();
    if (MT.period > 4) { startTip(); banner('OVERTIME'); return; }
    const side = MT.period === 4 ? MT.tipWin : 1 - MT.tipWin;            // NBA: Q2 + Q3 to the tip loser, Q4 to the winner
    const spot = sideSpot(side, -dirOf(side) * 2, -1);
    MT.off = side; MT.next = spot; MT.state = 'dead';  // (setup targets read MT.next)
    for (let i = 0; i < NP; i++) { const p = P[i]; aiTarget(i); p.x = p.tx; p.y = p.ty; p.vx = p.vy = 0; p.z = 0; p.ai = null; }
    changePoss(side); MT.next = null; startInbound(side, spot.x, spot.y, false);
  }
  function recordResult() {
    if (MT.recorded) return; MT.recorded = true;
    const r = section('records'); r.games = (+r.games || 0) + 1;
    if (!cpuOnly) { if (MT.score[0] > MT.score[1]) r.wins = (+r.wins || 0) + 1; else r.losses = (+r.losses || 0) + 1; }
    writeSave();
  }

  // ---------- substitutions + fatigue ----------
  // Subs happen at dead balls with the clock stopped (and between periods). CPU teams always auto-sub;
  // the user's team auto-subs when GAMEPLAY > AUTO SUBSTITUTIONS is ON, and always takes his queued swaps.
  function fouledOut(pid) { return MT.box[pid].pf >= RL.foul_out; }
  function swapIn(s, j, ri) {
    const i = s * 5 + j, old = MT.on[s][j]; if (old === ri) return;
    MT.on[s][j] = ri; seat(i, MT.roster[s][ri]); MT.subFlash = true;
  }
  function onCourt(s, ri) { for (let j = 0; j < 5; j++) if (MT.on[s][j] === ri) return j; return -1; }
  function applySubs() {
    if (!matchMode || (MT.clockRun && MT.state === 'dead')) return;
    MT.subFlash = false;
    for (let s = 0; s < 2; s++) {
      const auto = cpuOnly || s !== MT.userSide || optIndex('auto_subs') === 0;
      if (s === MT.userSide) { for (const [j, ri] of MT.pend) if (onCourt(s, ri) < 0 && !fouledOut(MT.roster[s][ri])) { swapIn(s, j, ri); MT.lock[s][j] = ri !== j ? 1 : 0; } MT.pend.length = 0; }
      for (let j = 0; j < 5; j++) {
        const pid = MT.roster[s][MT.on[s][j]], out = fouledOut(pid);
        if (!out && (!auto || MT.EN[pid] >= RL.sub_out)) continue;
        let best = -1, bs = -1e9;
        for (let ri = 0; ri < 10; ri++) {
          const q = MT.roster[s][ri]; if (onCourt(s, ri) >= 0 || fouledOut(q) || (!out && MT.EN[q] < RL.sub_in)) continue;
          const pl = LG.players[q], sc = pl.ovr + (pl.pos === LG.players[MT.roster[s][j]].pos ? 12 : 0) + MT.EN[q] * 0.1;
          if (sc > bs) { bs = sc; best = ri; }
        }
        if (best >= 0) swapIn(s, j, best);
      }
      if (auto) for (let j = 0; j < 5; j++) {                          // rested starters come back to their own slot
        const st = MT.roster[s][j];
        if (!MT.lock[s][j] && MT.on[s][j] !== j && onCourt(s, j) < 0 && MT.EN[st] >= RL.sub_back && !fouledOut(st)) swapIn(s, j, j);   // a slot the user filled by hand stays as set
      }
    }
    if (MT.subFlash && MT.bannerT <= 0) banner('SUBSTITUTION');
  }
  function energy(dt, run) {
    if (!run) return;
    const q = 720 / MT.qlen;                                        // fatigue scales with the quarter length
    for (let i = 0; i < NP; i++) {
      const p = P[i]; p.en = Math.max(0, p.en - (RL.en_drain + (p.spr ? RL.en_sprint : 0)) * q * dt); MT.EN[p.pid] = p.en;
    }
    for (let s = 0; s < 2; s++) for (let ri = 0; ri < 10; ri++) if (onCourt(s, ri) < 0) { const pid = MT.roster[s][ri]; MT.EN[pid] = Math.min(100, MT.EN[pid] + RL.en_rest * q * dt); }
  }

  // ---------- movement (user and AI share one momentum model) ----------
  function topSpeed(i, spr) {
    const p = P[i], r = LG.players[p.pid].speed;
    const f = (0.86 + 0.28 * (r - 25) / 74) * (p.en >= 50 ? 1 : 0.85 + 0.15 * p.en / 50);
    let s = MV.walk_fts;
    if (spr) s = p.st >= MV.tired_below ? MV.sprint_fts : MV.walk_fts + (MV.sprint_fts - MV.walk_fts) * (0.4 + 0.6 * p.st / MV.tired_below);
    if (ballOwner === i && ballState === 'held') s *= MV.ball_mult;
    if (i === user && !cpuOnly && down[IDX.POST_UP] && P[i].team !== MT.off) s *= 0.8;   // intense D: slower but tighter
    return s * f;
  }
  function steer(i, ix, iy, mag, spr, dt, scripted, faceA) {
    const u = P[i];
    spr = spr && !u.gas && u.st > 0 && mag > 0.5;
    const speed = topSpeed(i, spr) * mag;
    if (!scripted) {
      const dvx = ix * speed - u.vx, dvy = iy * speed - u.vy, dl = Math.hypot(dvx, dvy), cur = Math.hypot(u.vx, u.vy);
      const braking = mag === 0 || (u.vx * ix + u.vy * iy) < 0 || speed < cur;
      const rate = (braking ? MV.decel : spr ? MV.sprint_accel : MV.accel) * dt;
      if (dl > rate) { u.vx += dvx / dl * rate; u.vy += dvy / dl * rate; } else { u.vx += dvx; u.vy += dvy; }
    }
    u.x += u.vx * dt; u.y += u.vy * dt;
    const sp = Math.hypot(u.vx, u.vy);
    if (!scripted || (i === user && act && act.kind === 'move' && act.mv !== 'spin' && act.mv !== 'stepback' && act.mv !== 'btb' && act.mv !== 'crossover' && act.mv !== 'inout')) {
      const want = faceA !== undefined && sp < MV.walk_fts * 1.05 ? faceA : sp > 0.6 ? Math.atan2(u.vy, u.vx) : mag > 0 ? Math.atan2(iy, ix) : u.face;
      u.face = turnToward(u.face, want, (spr ? MV.sprint_turn_dps : MV.turn_dps) * Math.PI / 180 * dt);
    }
    u.k = dirIndex(u.face);
    u.phase += sp * dt / MV.stride_ft;
    if (!scripted && u.z < 0.05 && !(i === user && act && act.kind === 'reach')) u.frame = sp > 0.6 ? (Math.floor(u.phase) % 4) : 0;
    u.spr = spr && sp > MV.walk_fts * 0.9;
    if (u.spr) { u.st -= MV.stamina_drain * dt; u.sinceS = 0; }
    else { u.sinceS += dt; if (u.sinceS > MV.stamina_regen_delay) u.st += MV.stamina_regen * dt; }
    if (u.st <= 0) { u.st = 0; u.gas = true; } if (u.st > 100) u.st = 100; if (u.gas && u.st >= MV.gassed_recover) u.gas = false;
  }
  const heavy = i => P[i].z > 0.3 || (P[i].ai && (P[i].ai.kind === 'shot' || P[i].ai.kind === 'dunk')) || (i === user && !cpuOnly && act && (act.kind === 'shot' || act.kind === 'dunk'));
  function bodies() {
    const rr = MV.player_radius * 2;
    for (let i = 0; i < NP; i++) for (let j = i + 1; j < NP; j++) {
      const a = P[i], b = P[j], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy);
      if (d >= rr || d < 1e-6) continue;
      const ha = heavy(i), hb = heavy(j); if (ha && hb) continue;
      const o = rr - d, nx = dx / d, ny = dy / d, wa = ha ? 0 : hb ? 1 : 0.5, wb = 1 - wa;
      a.x -= nx * o * wa; a.y -= ny * o * wa; b.x += nx * o * wb; b.y += ny * o * wb;
      if (MT.state === 'live' && ballState === 'held' && (ballOwner === i || ballOwner === j)) chargeCheck(ballOwner === i ? i : j, ballOwner === i ? j : i);
    }
    const lx = CT.halfL + CT.apron_ft - MV.player_radius, ly = CT.halfW + CT.apron_ft - MV.player_radius;
    for (let i = 0; i < NP; i++) {
      const u = P[i];
      if (u.x > lx) { u.x = lx; u.vx = Math.min(0, u.vx); } if (u.x < -lx) { u.x = -lx; u.vx = Math.max(0, u.vx); }
      if (u.y > ly) { u.y = ly; u.vy = Math.min(0, u.vy); } if (u.y < -ly) { u.y = -ly; u.vy = Math.max(0, u.vy); }
    }
  }
  // offensive foul: the ball handler runs at full speed into a set defender in front of him
  function chargeCheck(h, d) {
    if (P[h].team === P[d].team || P[h].cool > 0) return;
    const a = P[h], b = P[d], sp = Math.hypot(a.vx, a.vy); if (sp < MV.sprint_fts * 0.8 || Math.hypot(b.vx, b.vy) > 3) return;
    const front = ((b.x - a.x) * a.vx + (b.y - a.y) * a.vy) / (sp * Math.hypot(b.x - a.x, b.y - a.y)); if (front < 0.8) return;
    a.cool = 1.0;
    if (rng() < RL.charge_p) callFoul(h, d, 'charge', 0);
  }

  // ---------- user input ----------
  const ICON_ACT = ['SHOOT', 'PASS', 'LOB', 'BOUNCE'];
  function userControlled(i) {
    return !cpuOnly && i === user && (MT.state === 'live' || MT.state === 'inbound' || MT.state === 'ft') && !(P[i].ai && (P[i].ai.kind === 'dunk' || P[i].ai.kind === 'shot'));
  }
  function iconOrder() { let n = 0; const s = P[user].team; for (let j = 0; j < 5; j++) { const i = s * 5 + j; if (i !== user) MT.icon[n++] = i; } }
  const canPass = () => !act || act.kind === 'move';
  function passDir(ix, iy, mag, kind) {          // to the teammate the stick points at (else the most open one)
    const u = P[user]; let best = -1, bs = -1e9;
    for (let j = 0; j < 5; j++) {
      const i = u.team * 5 + j; if (i === user) continue;
      const dx = P[i].x - u.x, dy = P[i].y - u.y, d = Math.hypot(dx, dy) || 1;
      let open = 99; for (let o = 0; o < 5; o++) { const q = P[(1 - u.team) * 5 + o]; open = Math.min(open, Math.hypot(q.x - P[i].x, q.y - P[i].y)); }
      const sc = mag > 0 ? (dx * ix + dy * iy) / d * 10 - d * 0.05 : Math.min(open, 10) - d * 0.1;
      if (sc > bs) { bs = sc; best = i; }
    }
    if (best >= 0) launchPass(user, best, kind);
    return best >= 0;
  }
  function userInput(dt) {
    if (cpuOnly) return;
    const u = P[user], st = MT.state;
    if (!userControlled(user)) return;
    let [ix, iy, mag] = moveInput();
    stamina = u.st; gassed = u.gas;
    const hasBall = ballOwner === user && ballState === 'held';
    if (st === 'ft') {
      ix = iy = mag = 0;
      if (hasBall && MT.ft && MT.ft.shooter === user && MT.ft.ready && !MT.ft.shooting && (pressed('SHOOT') || shotQueued)) shootInput(u, 0, 0, 0);
    } else if (st === 'inbound') {
      if (hasBall) { ix = iy = mag = 0; }
    } else if (hasBall) {
      if (pressed('ICON_PASS')) { if (MT.iconT > 0) MT.iconT = 0; else { MT.iconT = 2.5; iconOrder(); } }
      let done = false;
      if (MT.iconT > 0) {
        for (let k = 0; k < 4; k++) if (pressed(ICON_ACT[k])) { if (canPass()) launchPass(user, MT.icon[k], 'chest'); MT.iconT = 0; done = true; break; }
        done = true;                                                   // icon mode owns the face buttons
      } else if (canPass()) {
        if (pressed('PASS')) done = passDir(ix, iy, mag, 'chest');
        else if (pressed('BOUNCE')) done = passDir(ix, iy, mag, 'bounce');
        else if (pressed('LOB')) done = passDir(ix, iy, mag, 'lob');
        else if (pressed('CALL_PLAY')) { MT.play = 1; MT.playT = 0; banner('PICK AND ROLL'); }
      }
      if (!done) shootInput(u, ix, iy, mag);
    } else if (u.team !== MT.off && ballState !== 'loose') {
      if (pressed('PASS')) { const i = nearestOf(u.team, ball.x, ball.y, user); if (i >= 0) setUser(i); return; }
      if (pressed('SHOOT') && u.cool <= 0 && !act) { act = { kind: 'reach', t: 0 }; u.cool = 0.6; stealTry(user); }
      else if (pressed('LOB') && !act && u.z < 0.05) { act = { kind: 'jump', t: 0 }; MT.jumpT = T; }
    } else if (pressed('LOB') && !act && u.z < 0.05) { act = { kind: 'jump', t: 0 }; MT.jumpT = T; }   // rebound jump
    const scripted = actStep(u, dt);
    const D = MT.off === u.team ? undefined : faceBall(u);
    steer(user, ix, iy, mag, !!down[IDX.SPRINT], dt, scripted, D);
    u.st = Math.min(u.st, stamina); stamina = u.st; gassed = u.gas;
  }
  const faceBall = p => Math.atan2(ball.y - p.y, ball.x - p.x);
  // steal attempt by defender d on the ball handler
  function stealTry(d) {
    const h = ballOwner; if (h < 0 || ballState !== 'held' || P[h].team === P[d].team || MT.state !== 'live') return;
    if (P[h].ai && (P[h].ai.kind === 'shot' || P[h].ai.kind === 'dunk')) return;
    if (h === user && act && (act.kind === 'shot' || act.kind === 'dunk')) return;
    const a = P[d], b = P[h], dist = Math.hypot(a.x - b.x, a.y - b.y); if (dist > 4) return;
    const behind = (Math.cos(b.face) * (a.x - b.x) + Math.sin(b.face) * (a.y - b.y)) < 0;
    const p = RL.steal_base * Math.pow(rat(d, 'steal') / Math.max(30, rat(h, 'handle')), 2) * (1 - dist / 5) * (behind ? 1.3 : 1);
    if (rng() < p) { BX(d).stl++; BX(h).to++; MT.st.strip++; banner('STEAL!', P[d].pid); gainBall(d, 'steal'); return; }
    if (rng() < RL.reach_foul * (behind ? 1.6 : 1)) callFoul(d, h, 'reach', 0);
  }

  // ---------- AI ----------
  // Offense spots in the attack frame, by slot: PG top, SG wing, SF corner, PF wing, C block (mirrored per possession).
  const SPOT = [[16.5, 0], [24.5, 18.5], [41, -23], [24.5, -18.5], [37, 10]];   // attack frame; 1-4 sit behind the 3-point line (corner 3 = 22 ft)
  const paintXR = () => CT.halfL - CT.ft_line_from_baseline_ft;
  function inPaint(x, y, D) { const xr = x * D; return xr > paintXR() && xr <= CT.halfL && Math.abs(y) < CT.key_width_ft / 2; }
  function stay(p) { p.tx = p.x; p.ty = p.y; p.spr = false; }   // hold position (also out of bounds, e.g. the inbounder)
  function setT(p, x, y, spr) {           // AI move target, kept 1.5 ft inside the lines (no stepping out of bounds)
    const mx = CT.halfL - 1.5, my = CT.halfW - 1.5;
    p.tx = x > mx ? mx : x < -mx ? -mx : x; p.ty = y > my ? my : y < -my ? -my : y; p.spr = spr;
  }
  function aiTarget(i) {
    const p = P[i], s = p.team, j = i % 5, st = MT.state;
    if (st === 'ft' && MT.ft) { ftSetup(i, TMP); setT(p, TMP[0], TMP[1], false); return; }
    if (st === 'tip') { const D = dirOf(s), sp = TIPSPOT[j]; setT(p, sp[0] * D, sp[1] * (s ? -1 : 1), false); return; }
    if (st === 'brk' || st === 'over') { stay(p); return; }
    const off = MT.off, D = dirOf(off), rx = CT.hoopX * D;
    if ((st === 'dead' || st === 'inbound') && i === MT.inb) { stay(p); return; }
    if (st === 'dead' && MT.next && MT.next.kind === 'inb') {      // walk to the throw-in setup
      const n = MT.next, nd = dirOf(n.side);
      if (s === n.side && j === (n.base ? 3 : 1)) { setT(p, n.x, n.y, false); return; }
      if (s === n.side) {                                          // receivers spread out near the throw-in
        const bx = n.x * nd, xr = n.base ? -30 + j * 7 : Math.max(-24, Math.min(30, bx + (j - 2) * 5));
        setT(p, xr * nd, n.base ? (j % 2 ? 9 : -9) : (j - 2) * 6 * MT.flip, false); return;
      }
      const m = P[OPP(i)], mx = m.tx * nd + 4;                      // defenders between their man and the rim, no press
      setT(p, Math.max(mx, n.base ? 4 : -40) * nd, m.ty * 0.85, false); return;
    }
    if (ballState === 'pass' && MT.pass && MT.pass.to === i) {        // interceptor jumps the lane; receiver comes to the ball
      if (MT.pass.thief) setT(p, MT.pass.ex, MT.pass.ey, true); else setT(p, p.x + (ball.x - p.x) * 0.1, p.y + (ball.y - p.y) * 0.1, false);
      return;
    }
    if (ballState === 'loose' || ballState === 'flight' || ballState === 'net') {
      const d = Math.hypot(ball.x - p.x, ball.y - p.y), big = j >= 3;
      if (ballState === 'loose' && d < 18) { setT(p, ball.x + ball.vx * 0.25, ball.y + ball.vy * 0.25, true); return; }
      if (ballState === 'flight' && (big || d < 14)) {
        const dr = Math.hypot(p.x - rx, p.y) || 1, rr = s === off ? 7 : 5;      // crash / box out under the rim
        setT(p, rx + (p.x - rx) / dr * rr, p.y / dr * rr, false); return;
      }
      if (s !== off) { const m = P[OPP(i)]; setT(p, m.x + (rx - m.x) * 0.3, m.y * 0.7, false); return; }
      const sp = SPOT[j]; setT(p, sp[0] * D, sp[1] * MT.flip, false); return;
    }
    if (s === off) offTarget(i, D, rx); else defTarget(i, D, rx);
  }
  function offTarget(i, D, rx) {
    const p = P[i], j = i % 5, sp = SPOT[j];
    if (ballOwner === i) return;                                         // the handler steers himself (handlerThink)
    const h = ballOwner >= 0 && ballState === 'held' ? ballOwner : -1;
    let tx = sp[0] * D, ty = sp[1] * MT.flip;
    if (MT.play === 1 && j === 4 && h >= 0 && h % 5 !== 4) {           // called pick and roll: the C screens, then rolls
      if (MT.playT < 1.6) { const hd = P[OPP(h)], hx = P[h].x, hy = P[h].y, dd = Math.hypot(hd.x - hx, hd.y - hy) || 1;
        tx = hd.x + (hd.x - hx) / dd * 0.4 + (hy - hd.y) / dd * 1.5; ty = hd.y + (hd.y - hy) / dd * 0.4 + (hd.x - hx) / dd * 1.5; }
      else { tx = (CT.hoopX - 3) * D; ty = 0; }
      setT(p, tx, ty, MT.playT >= 1.6); return;
    }
    if (p.mode === 'cut') { tx = (CT.hoopX - 4) * D; ty = Math.sign(p.y || 1) * 3; }
    else if (p.mode === 'screen' && h >= 0) { const hd = P[OPP(h)]; tx = hd.x + (P[h].y - hd.y) * 0.4; ty = hd.y + (hd.x - P[h].x) * 0.4; }
    else if (p.mode === 'roll') { tx = (CT.hoopX - 3) * D; ty = Math.sign(p.y || 1) * 2; }
    if (p.paintT > 1.1) { tx = (paintXR() - 4) * D; ty = Math.sign(p.y || 1) * 12; }   // get out of the lane before 3 seconds
    if (!MT.front && h >= 0) tx = Math.max(tx * D, P[h].x * D + 6) * D;   // run ahead of the ball up the floor
    setT(p, tx, ty, Math.abs(p.x - tx) > 14);
  }
  function defTarget(i, D, rx) {
    const p = P[i], m = P[OPP(i)];
    const dmr = Math.hypot(rx - m.x, m.y) || 1, ux = (rx - m.x) / dmr, uy = -m.y / dmr;
    if (ballOwner === OPP(i) && ballState === 'held') {
      const pl = LG.players[m.pid], gap = (dmr > 26 ? 5 : 3) + (pl.three < 60 && dmr > 20 ? 2 : 0);
      setT(p, m.x + ux * gap, m.y + uy * gap, Math.hypot(p.x - m.x, p.y - m.y) > 10); return;
    }
    if (MT.helper === i && ballOwner >= 0) {                              // help: step in front of the driver
      const h = P[ballOwner], dh = Math.hypot(rx - h.x, h.y) || 1;
      setT(p, h.x + (rx - h.x) / dh * 3.2, h.y - h.y / dh * 3.2, true); return;
    }
    const bx = ball.x, by = ball.y, sag = 3 + Math.hypot(bx - m.x, by - m.y) / 9;
    let ax = m.x + (bx - m.x) * 0.3 + ux * sag, ay = m.y + (by - m.y) * 0.3 + uy * sag;
    if (MT.d3[i] > 1.4 && inPaint(ax, ay, dirOf(m.team))) ax = (paintXR() - 2.5) * dirOf(m.team);   // clear the lane before defensive 3 seconds
    setT(p, ax, ay, Math.hypot(p.x - ax, p.y - ay) > 10);
  }
  function pickHelper() {
    MT.helper = -1;
    if (ballOwner < 0 || ballState !== 'held' || MT.state !== 'live') return;
    const h = P[ballOwner], D = dirOf(h.team), rx = CT.hoopX * D, dh = Math.hypot(rx - h.x, h.y);
    if (dh > 15) return;
    const md = P[OPP(ballOwner)], dmr = Math.hypot(rx - md.x, md.y);
    if (dmr < dh - 1 && Math.hypot(md.x - h.x, md.y - h.y) < 6) return;    // his man is still in front: no help
    let best = -1, bd = 1e9;
    for (let j = 0; j < 5; j++) {
      const i = (1 - h.team) * 5 + j; if (i === OPP(ballOwner) || (i === user && !cpuOnly)) continue;
      const d = Math.hypot(P[i].x - h.x, P[i].y - h.y) - (j >= 3 ? 4 : 0); if (d < bd) { bd = d; best = i; }
    }
    MT.helper = best;
  }
  // value of a shot from (x, y) by slot i: expected points (AI uses it to choose shoot / pass / drive)
  function shotValue(i, x, y, cov) {
    const d = distRim(x, y), three = isThree(x, y);
    const key = d < 6 ? 'layup' : d < 10 ? 'close' : three ? 'three' : 'mid', base = d < 6 ? 0.62 : d < 10 ? 0.48 : three ? 0.6 : 0.5;
    const far = d > 24 ? Math.max(0.15, 1 - 0.045 * (d - 24)) : 1;
    return base * rf(rat(i, key)) * CVP[cov] * fatigue(i) * far * 0.82 * (three ? 3 : 2);
  }
  function openness(i) { let o = 99; const s = P[i].team; for (let j = 0; j < 5; j++) { const q = P[(1 - s) * 5 + j]; o = Math.min(o, Math.hypot(q.x - P[i].x, q.y - P[i].y)); } return o; }
  function laneRisk(a, b) {
    const dx = P[b].x - P[a].x, dy = P[b].y - P[a].y, L2 = dx * dx + dy * dy || 1; let r = 0;
    for (let j = 0; j < 5; j++) {
      const q = P[(1 - P[a].team) * 5 + j], t = Math.max(0.1, Math.min(0.9, ((q.x - P[a].x) * dx + (q.y - P[a].y) * dy) / L2));
      const d = Math.hypot(P[a].x + dx * t - q.x, P[a].y + dy * t - q.y); if (d < 3) r = Math.max(r, 1 - d / 3);
    }
    return r;
  }
  function handlerThink(i) {
    const p = P[i], D = dirOf(p.team), xr = p.x * D, d = distRim(p.x, p.y);
    p.think = 0.22 + rng() * 0.2;
    if (MT.holdT < 0.45) { stay(p); return; }        // gather after the catch
    const sc = MT.shot, urgent = sc < 3.5 || (MT.clock < 3.5 && MT.clock < sc && MT.clock > 0);
    if (!MT.front && xr < 0) {                                           // bring it up the floor
      let fast = true; for (let j = 0; j < 5; j++) if (P[(1 - p.team) * 5 + j].x * D > xr + 4 && Math.abs(P[(1 - p.team) * 5 + j].x * D) < 30) fast = false;
      setT(p, 14 * D, p.y * 0.4, fast || MT.backT > 4); return;
    }
    const cov = coverage(p.x, p.y, p.team), myV = shotValue(i, p.x, p.y, cov);
    if (p.paintT > 2 && MT.front) { aiFinish(i, d); return; }          // never camp in the lane: finish before 3 seconds
    if (p.mode === 'drive' && MT.helper >= 0 && d < 16 && d > 7 && rng() < 0.55) {   // drive and kick: help came, find the open man
      let kb = -1, ko = 0; for (let j = 0; j < 5; j++) { const t = p.team * 5 + j; if (t === i) continue; const o = openness(t) - laneRisk(i, t) * 6; if (o > ko) { ko = o; kb = t; } }
      if (kb >= 0 && ko > 6) { p.mode = 'probe'; launchPass(i, kb, laneRisk(i, kb) > 0.3 ? 'bounce' : 'chest'); return; }
    }
    if (d < 8.5 && (p.mode === 'drive' || cov <= 2 || urgent)) { aiFinish(i, d); return; }
    const thr = sc > 18 ? 1.15 : sc > 12 ? 1.0 : sc > 7 ? 0.85 : 0.65;
    const catchOpen = MT.holdT < 1.4 && MT.lastPass && MT.lastPass.to === i && openness(i) > 4.5;   // catch and shoot when left open
    const thrE = catchOpen ? thr - 0.25 : thr;
    if (urgent || (myV >= thrE && rng() < 0.75 && d < 27)) { aiShot(i, Math.hypot(p.vx, p.vy) > 4 ? 'pullup' : 'jumper'); return; }
    if (MT.holdT > 0.8) {
      let best = -1, bv = -1e9, oop = false;
      for (let j = 0; j < 5; j++) {
        const t = p.team * 5 + j; if (t === i) continue;
        const ct = coverage(P[t].x, P[t].y, p.team), v = shotValue(t, P[t].x, P[t].y, ct) + Math.min(openness(t), 8) * 0.03 - laneRisk(i, t) * 1.2;
        if (v > bv) { bv = v; best = t; oop = P[t].mode === 'cut' && distRim(P[t].x, P[t].y) < 9 && rat(t, 'dunk') >= 60 && ct <= 2; }
      }
      const swing = best >= 0 && MT.holdT > 2.2 && rng() < 0.35 && laneRisk(i, best) < 0.4;   // ball movement: don't hold it all possession
      if (best >= 0 && ((bv > myV + 0.12 && rng() < 0.6) || swing)) { launchPass(i, best, oop ? 'lob' : laneRisk(i, best) > 0.3 ? 'bounce' : 'chest'); return; }
    }
    // drive when the lane is open (no defender in front within 4 ft)
    let open = true; const ux = (rimX() - p.x) / (d || 1), uy = -p.y / (d || 1);
    for (let j = 0; j < 5; j++) { const q = P[(1 - p.team) * 5 + j], ox = q.x - p.x, oy = q.y - p.y, od = Math.hypot(ox, oy); if (od < 5 && (ox * ux + oy * uy) / (od || 1) > 0.5) open = false; }
    const lim = MT.play === 1 && MT.playT > 0.8;
    if (p.mode === 'drive' || ((open || lim) && rng() < 0.25 + (rat(i, 'close') - 60) / 120)) {
      p.mode = 'drive'; p.modeT = 0; setT(p, rimX() - ux * 3, -uy * 3 * 0.5, true); return;
    }
    if (p.modeT > 1.6 || p.mode === 'hold') { p.mode = 'probe'; p.modeT = 0; const sp = SPOT[i % 5]; setT(p, (sp[0] - 2 + rng() * 6) * D, (sp[1] + (rng() - 0.5) * 10) * MT.flip, false); }
  }
  function aiFinish(i, d) {
    const dunkR = rat(i, 'dunk'), p = P[i];
    if (dunkR >= 60 && d < 7.5 && rng() < (dunkR - 45) / 50) { aiShot(i, Math.hypot(p.vx, p.vy) > 5 ? 'dunk' : 'standdunk'); return; }
    const xr = p.x * dirOf(p.team);
    aiShot(i, d > 8 ? 'floater' : Math.abs(p.y) > 2 && xr > CT.hoopX - 3 ? 'reverse' : coverage(p.x, p.y, p.team) >= 3 && rng() < 0.4 ? 'euro' : 'layup');
  }
  function aiShot(i, type) {
    const u = P[i], S = SH[type], d = distRim(u.x, u.y), dx = (rimX() - u.x) / (d || 1), dy = -u.y / (d || 1);
    if (type === 'dunk' || type === 'standdunk' || type === 'oop') {
      u.ai = { kind: 'dunk', type, t: 0, sx: u.x, sy: u.y, ex: rimX() - dx * 1.1, ey: -dy * 1.1, leap: type === 'standdunk' ? 300 : type === 'oop' ? 320 : 420, done: false };
      matchShotStart(i); return;
    }
    const meter = S.meter_ms, target = meter * SCF.target;
    const sig = S.green_ms * SIGMA[lvl(u.team)] * (type === 'ft' ? RL.ai_ft_sigma : 1 + 0.02 * Math.max(0, d - 10));
    const err = Math.max(-target + 40, gauss() * sig);
    const a = { kind: 'shot', type, t: 0, meter, target, rel: target + err, err, sx: u.x, sy: u.y, ex: u.x, ey: u.y, side: 0, dx, dy, released: false };
    if (type === 'layup') { a.ex = rimX() - dx * 2.2; a.ey = -dy * 2.2; }
    else if (type === 'euro') { const s = rng() < 0.5 ? 1 : -1; a.ex = rimX() - dx * 2.4 + dy * s * 1.2; a.ey = -dy * 2.4 - dx * s * 1.2; a.side = s; }
    else if (type === 'reverse') { a.ex = rimX() + dx * 1.4; a.ey = dy * 1.4; }
    else if (type === 'floater') { a.ex = u.x + dx * 3; a.ey = u.y + dy * 3; }
    else if (type === 'pullup') { a.ex = u.x + u.vx * 0.18; a.ey = u.y + u.vy * 0.18; }
    u.ai = a; if (type !== 'ft') matchShotStart(i);
  }
  // scripted AI actions; returns true when the action owns the velocity this frame
  function aiAct(i, dt) {
    const u = P[i], a = u.ai; a.t += dt * 1000;
    if (a.kind === 'shot') {
      if (!a.released && a.t >= a.rel) {
        a.released = true; a.relT = a.t;
        if (ballOwner === i && ballState === 'held') { ball.x = u.x + Math.cos(u.face) * 0.6; ball.y = u.y + Math.sin(u.face) * 0.6; ball.z = 7 + u.z; resolveShot(i, a.type, a.err, { sx: a.sx, sy: a.sy }); }
      }
      u.face = turnToward(u.face, Math.atan2(-u.y, rimX() - u.x), 14 * dt);
      const k = Math.min(1, a.t / a.meter), e = k * k * (3 - 2 * k);
      const nx = a.sx + (a.ex - a.sx) * e, ny = a.sy + (a.ey - a.sy) * e;
      if (a.type === 'euro') { const lat = Math.sin(Math.PI * k) * 2.2 * a.side; u.vx = (nx - a.dy * lat - u.x) / dt; u.vy = (ny + a.dx * lat - u.y) / dt; }
      else { u.vx = (nx - u.x) / dt; u.vy = (ny - u.y) / dt; }
      const lay = isLayupType(a.type), ft = a.type === 'ft', air = lay ? 520 : 600, jump = ft ? 0.4 : lay ? 2.6 : 1.7, t0 = a.target - air / 2;
      u.z = jump * Math.sin(Math.PI * Math.max(0, Math.min(1, (a.t - t0) / air))); u.frame = a.t > t0 ? 4 : 0;
      if (a.released && a.t > Math.max(a.relT + 220, t0 + air)) { u.ai = null; u.z = 0; }
      return true;
    }
    if (a.kind === 'dunk') {
      const L = a.leap, hang = 260, fall = 280;
      u.face = turnToward(u.face, Math.atan2(-u.y, rimX() - u.x), 16 * dt);
      if (a.t <= L) {
        const k = a.t / L, e = k * k * (3 - 2 * k);
        u.vx = (a.sx + (a.ex - a.sx) * e - u.x) / dt; u.vy = (a.sy + (a.ey - a.sy) * e - u.y) / dt; u.z = 4.2 * Math.sin(Math.PI / 2 * k); u.frame = 5;
      } else {
        u.vx = 0; u.vy = 0;
        if (!a.done) { a.done = true; if (ballOwner === i && ballState === 'held') resolveDunk(i, a.type, a.type === 'oop' ? Math.abs(gauss()) * 0.08 : -1, false); }
        if (a.t <= L + hang) { u.z = 4.2; u.frame = 5; }
        else { const k = Math.min(1, (a.t - L - hang) / fall); u.z = 4.2 * (1 - k); u.frame = 0; if (k >= 1) { u.ai = null; u.z = 0; } }
      }
      return true;
    }
    return false;                                                        // contest: vertical only (see contestZ)
  }
  function contestZ(i) {
    const u = P[i], a = u.ai; if (!a || a.kind !== 'contest') return;
    const k = (a.t - a.delay) / 520;
    if (k < 0) return;
    if (k >= 1) { u.ai = null; u.z = 0; return; }
    u.z = 3.0 * Math.sin(Math.PI * k); u.frame = 4;
  }
  function aiStep(dt) {
    pickHelper();
    const live = MT.state === 'live';
    for (let i = 0; i < NP; i++) {
      if (userControlled(i)) continue;
      const p = P[i];
      if (p.cool > 0) p.cool -= dt;
      p.modeT += dt;
      if (p.ai && (p.ai.kind === 'shot' || p.ai.kind === 'dunk')) { const sc = aiAct(i, dt); steer(i, 0, 0, 0, false, dt, sc); continue; }
      if (p.ai && p.ai.kind === 'contest') p.ai.t += dt * 1000;
      p.think -= dt;
      const holder = ballOwner === i && ballState === 'held';
      if (holder && live && p.think <= 0) handlerThink(i);
      else if (!holder) {
        aiTarget(i);
        if (live && p.think <= 0) {
          p.think = 0.5 + rng() * 0.5;
          if (p.team === MT.off && p.mode !== 'hold') {                  // off-ball: spot, cut, screen
            if (p.modeT > (p.mode === 'spot' ? 1.5 : 1.3)) {
              const r = rng(), big = i % 5 >= 3;
              p.mode = p.mode === 'screen' ? 'roll' : r < (big ? 0.06 : 0.2) ? 'cut' : r < (big ? 0.2 : 0.24) && MT.front ? 'screen' : 'spot'; p.modeT = 0;
            }
          } else if (p.team !== MT.off && ballOwner === OPP(i) && ballState === 'held') {
            if (rng() < RL.ai_steal_try * STEALM[lvl(p.team)]) { p.cool = 0.8; stealTry(i); if (MT.state !== 'live') return; }
          }
        }
      } else if (MT.state === 'inbound' || MT.state === 'dead' || MT.state === 'ft' || MT.state === 'tip' || MT.state === 'brk') stay(p);
      // move toward the target (CPU defenders react with a lag set by the difficulty)
      let dx = p.tx - p.x, dy = p.ty - p.y;
      if (p.team !== MT.off && live) { const rk = Math.min(1, REACT[lvl(p.team)] * dt); p.ax = (p.ax === undefined ? p.tx : p.ax + (p.tx - p.ax) * rk); p.ay = (p.ay === undefined ? p.ty : p.ay + (p.ty - p.ay) * rk); dx = p.ax - p.x; dy = p.ay - p.y; }
      else { p.ax = p.tx; p.ay = p.ty; }
      const d = Math.hypot(dx, dy), mag = d < 0.35 ? 0 : Math.min(1, d / 2.5);
      const fa = p.team !== MT.off && ballState !== 'loose' ? faceBall(p) : (MT.state === 'ft' || MT.state === 'inbound' || MT.state === 'dead') && d < 1 ? faceBall(p) : undefined;
      steer(i, d > 0 ? dx / d : 0, d > 0 ? dy / d : 0, mag, p.spr && d > 6 && MT.state === 'live', dt, false, fa);
      contestZ(i);
      if (p.mode === 'drive' && holder && p.modeT > 2.5) p.mode = 'probe';
    }
  }

  // ---------- rules checked every live frame ----------
  function rules(dt) {
    if (MT.state !== 'live') return;
    const D = dirOf(MT.off), h = ballState === 'held' ? ballOwner : -1, control = ballState === 'held' || ballState === 'pass';
    if (h >= 0) {
      MT.holdT += dt; MT.lastHolder = h;
      const hx = P[h].x * D;
      if (!MT.front) { if (hx > 0.3) MT.front = true; else { MT.backT += dt; if (MT.backT > RL.backcourt_s) { violation('8 SECOND VIOLATION', h); return; } } }
      else if (hx < -0.3 && MT.lastTouch === MT.off) { violation('BACKCOURT VIOLATION', h); return; }
      if (Math.abs(P[h].x) > CT.halfL || Math.abs(P[h].y) > CT.halfW) { violation('OUT OF BOUNDS', h); return; }
    } else if (!MT.front && ballState !== 'flight') MT.backT += dt;
    if (MT.shot <= 0 && !MT.shotLive && !MT.rimHit) { MT.shot = 0; violation('SHOT CLOCK VIOLATION', h); return; }
    for (let j = 0; j < 5; j++) {                                       // offensive 3 seconds
      const i = MT.off * 5 + j, p = P[i];
      const shooting = (p.ai && (p.ai.kind === 'shot' || p.ai.kind === 'dunk')) || (i === user && act && (act.kind === 'shot' || act.kind === 'dunk'));
      if (MT.front && control && inPaint(p.x, p.y, D) && !shooting) { p.paintT += dt; if (p.paintT > RL.three_sec) { violation('3 SECOND VIOLATION', i); return; } }
      else p.paintT = 0;
    }
    for (let j = 0; j < 5; j++) {                                       // defensive 3 seconds (technical)
      const i = (1 - MT.off) * 5 + j, p = P[i];
      let guarding = false; for (let o = 0; o < 5; o++) { const q = P[MT.off * 5 + o]; if (Math.hypot(q.x - p.x, q.y - p.y) < RL.d3_guard) { guarding = true; break; } }
      if (MT.front && control && inPaint(p.x, p.y, D) && !guarding) { MT.d3[i] += dt; if (MT.d3[i] > RL.three_sec) { MT.d3[i] = 0; let best = MT.off * 5; for (let o = 0; o < 5; o++) if (rat(MT.off * 5 + o, 'ft') > rat(best, 'ft')) best = MT.off * 5 + o; callFoul(i, best, 'tech', 1); return; } }
      else MT.d3[i] = 0;
    }
    if (MT.play === 1) { MT.playT += dt; if (MT.playT > 4) MT.play = 0; }
  }

  // ---------- the ball ----------
  function holdBall(dt) {
    const o = P[ballOwner], fx = Math.cos(o.face), fy = Math.sin(o.face);
    const sh = ballOwner === user && !cpuOnly ? act : o.ai;
    if (sh && (sh.kind === 'shot' || sh.kind === 'pump' || sh.kind === 'dunk')) { ball.x = o.x + fx * 0.6; ball.y = o.y + fy * 0.6; ball.z = (sh.kind === 'dunk' ? 6 : 7) + o.z; return; }
    if (MT.state !== 'live') { ball.x = o.x + fx * 0.9; ball.y = o.y + fy * 0.9; ball.z = 4; return; }
    const side = ballOwner === user && !cpuOnly ? handSide : 1;
    const hz = MV.dribble_hz_idle + (MV.dribble_hz_sprint - MV.dribble_hz_idle) * Math.min(1, Math.hypot(o.vx, o.vy) / MV.sprint_fts);
    ball.phase += hz * dt; ball.z = MV.dribble_height * Math.abs(Math.cos(Math.PI * ball.phase));
    ball.x = o.x + fx * MV.hand_forward_ft + fy * MV.hand_side_ft * side;
    ball.y = o.y + fy * MV.hand_forward_ft - fx * MV.hand_side_ft * side;
    if (ballOwner === user && act && act.kind === 'move' && (act.mv === 'crossover' || act.mv === 'btb' || act.mv === 'btl')) {
      const s = Math.min(1, act.t / act.dur), c = Math.cos(Math.PI * Math.min(1, s / 0.45)), from = act.hFrom * c;
      ball.x = o.x + fx * (act.mv === 'crossover' ? 1.0 : -0.5) + fy * MV.hand_side_ft * from; ball.y = o.y + fy * (act.mv === 'crossover' ? 1.0 : -0.5) - fx * MV.hand_side_ft * from;
      ball.z = Math.min(ball.z, 1.2);
    }
  }
  function ballUpdate(dt) {
    if (ballState === 'held' && ballOwner >= 0) holdBall(dt);
    else if (ballState === 'pass') { if (MT.pass) passStep(dt); else ballState = 'loose'; }   // no pass record: treat as a loose ball
    else if (ballState === 'tip') { /* tipStep moves it */ }
    else ballStep(dt);
  }

  // ---------- one frame ----------
  function matchUpdate(dt) {
    if (pressed('PAUSE') && MT.state !== 'over') { sfx(2); go('mpause'); gameLastT = 0; return; }
    MT.stT += dt;
    if (MT.bannerT > 0) MT.bannerT -= dt;
    if (MT.iconT > 0) MT.iconT -= dt;
    shootTimers(dt);
    const run = MT.clockRun && MT.clock > 0 && (MT.state === 'live' || MT.state === 'dead' || MT.state === 'inbound');
    if (MT.state === 'tip' && !cpuOnly && pressed('SHOOT') && MT.tipJump < 0) MT.tipJump = MT.stT;   // time the jump
    if (run) clockTick(dt);
    userInput(dt);
    if (P[user].cool > 0 && !cpuOnly) P[user].cool -= dt;
    aiStep(dt);
    bodies();
    ballUpdate(dt);
    rules(dt);
    switch (MT.state) {
      case 'tip': tipStep(); break;
      case 'dead': if (MT.stT >= MT.deadT) beginNext(); break;
      case 'inbound': inboundStep(); break;
      case 'ft': ftStep(); break;
      case 'brk': if (MT.stT >= RL.break_s) nextPeriod(); break;
      case 'over': if (MT.stT >= RL.final_s) toEndgame(); break;
    }
    energy(dt, run);
    const ct = matchCamTarget(), k = 1 - Math.exp(-CAM[camPreset()].k * dt);
    camX += (ct[0] - camX) * k; camY += (ct[1] - camY) * k; clampCam();
    dirty = true;
  }
  const CAMT = [0, 0];
  function matchCamTarget() {
    if (camLock) return camLock;
    const c = CAM[camPreset()], ppf = CT.px_per_ft;
    CAMT[0] = ball.x * ppf + dirOf(MT.off) * c.lead * 0.6; CAMT[1] = ball.y * ppf * c.yf; return CAMT;
  }
  function toEndgame() { stack.pop(); go('endgame'); }

  // ---------- draw ----------
  const MORD = new Int32Array(NP + 1);
  function matchDraw() {
    const ppf = CT.px_per_ft, cx = Math.round(camX), cy = Math.round(camY);
    SN(GC.court, -cx, -cy);
    const showUser = !cpuOnly && MT.state !== 'brk' && MT.state !== 'over';
    if (showUser) { const u = P[user]; SN(u.team === MT.off ? MC.ring : MC['ring:d'], u.x * ppf - cx, u.y * ppf - cy); }
    for (let i = 0; i <= NP; i++) MORD[i] = i;
    for (let i = 1; i <= NP; i++) {
      const v = MORD[i], yv = v === NP ? ball.y : P[v].y; let j = i - 1;
      while (j >= 0 && (MORD[j] === NP ? ball.y : P[MORD[j]].y) < yv) { MORD[j + 1] = MORD[j]; j--; }
      MORD[j + 1] = v;
    }
    let drawn = 0;
    for (let n = 0; n <= NP; n++) {
      const i = MORD[n];
      if (i === NP) { const bx = ball.x * ppf - cx, by = ball.y * ppf - cy; SN(GC.ballsh, bx, by); SN(BALLC[Math.min(7, Math.floor(ball.z / 2.2))], bx, by + ball.z * ppf * 0.5); continue; }
      const p = P[i], sx = p.x * ppf - cx, sy0 = p.y * ppf - cy;
      if (sx < -340 || sx > 340 || sy0 < -260 || sy0 > 260) continue;
      let sy = sy0;
      if (p.z > 0.05 || p.frame >= 4) { SN(GC.plsh, sx, sy0); sy = sy0 + p.z * ppf * 0.5; }
      const kd = KDIR[p.k]; SN(PB[p.sk][p.frame], sx, sy, kd); SN(p.pj, sx, sy, kd); SN(PH[p.sk], sx, sy, kd);
      drawn++;
    }
    lastDrawnPlayers = drawn;
    SN(GC['hoop:R'], CT.hoopX * ppf - cx, -cy); SN(GC['hoop:L'], -CT.hoopX * ppf - cx, -cy);
    if (showUser) {                                                      // name plate + sprint energy UNDER the user (2K)
      const u = P[user], sx = u.x * ppf - cx, sy = u.y * ppf - cy;       // dark plate: legible over the centre logo / paint
      SN(NMP[u.pid], sx, sy - NAMEDY); NM(u.pid, sx - NMW[u.pid] / 2, sy - NAMEDY);
      if (u.st < 100 || u.spr) SN(STC[Math.round(u.st / 5)], sx, sy - NAMEDY - 13);
    }
    if (MT.iconT > 0 && !cpuOnly) {                                       // icon pass: a button over each teammate
      iconChips();
      for (let k = 0; k < 4; k++) { const r = P[MT.icon[k]]; SN(ICC[k], r.x * ppf - cx, r.y * ppf - cy + 44); }
    }
    drawShootHud(cx, cy);
    if (MT.bannerT > 0 && MT.banner) {                                   // banner below the score bug, subject's name plate under it
      SN(MT.banner, 0, BANNERY);
      if (MT.bnPid >= 0) { SN(NMP[MT.bnPid], 0, BANNERY - 27); NM(MT.bnPid, -NMW[MT.bnPid] / 2, BANNERY - 27); }
    }
    drawBug();
  }
  const NAMEDY = 31, BANNERY = 146;
  let iconSig = '';
  function iconChips() {
    const sig = device + '|' + bindVer; if (sig === iconSig) return; iconSig = sig;
    for (let k = 0; k < 4; k++) ICC[k] = cn(chipKey(ICON_ACT[k]));
  }
  // score bug: compact 2K broadcast bar, top centre just under the frame-meter strip (314 x 24, build.py SB):
  // [team 62][score 38][team 62][score 38] | [period 34][clock 50][shot clock 30]. Possession = yellow bar under
  // the team block, BONUS under the score of the team shooting bonus free throws.
  const BUGY = 206, BUGX = [-126, -76, -26, 24, 60, 102, 142];   // segment centres
  function drawBug() {
    SN(MC['sb:bg'], 0, BUGY);
    SN(SBT[MT.tid[0]], BUGX[0], BUGY); SN(SBT[MT.tid[1]], BUGX[2], BUGY);
    numC(SBD, MC.sbw, MT.score[0], BUGX[1], BUGY); numC(SBD, MC.sbw, MT.score[1], BUGX[3], BUGY);
    if (MT.state !== 'tip') SN(MC['sb:poss'], MT.off === 0 ? BUGX[0] : BUGX[2], BUGY - 14);
    const lim = MT.period > 4 ? RL.bonus_ot : RL.bonus;
    if (MT.tf[1] >= lim) SN(MC['sb:bonus'], BUGX[1], BUGY - 22);
    if (MT.tf[0] >= lim) SN(MC['sb:bonus'], BUGX[3], BUGY - 22);
    SN(PER[Math.min(PERIODS.length - 1, MT.period - 1)], BUGX[4], BUGY);
    drawClock(MT.clock, BUGX[5], BUGY);
    if (MT.state !== 'brk' && MT.state !== 'over' && MT.state !== 'tip' && !(MT.clock < MT.shot && MT.clock > 0)) {   // shot clock off = empty cell
      SN(MC['sb:sc'], BUGX[6], BUGY + 11); numC(SCD, MC.scw, Math.max(0, Math.ceil(MT.shot - 1e-6)), BUGX[6], BUGY);
    }
  }
  function numC(set, w, v, x, y) {             // integer centred on x
    v = Math.max(0, Math.floor(v)); let n = 1, d = 1; while (d * 10 <= v) { d *= 10; n++; }
    x -= n * w / 2;
    while (d >= 1) { SN(set[Math.floor(v / d) % 10], x + w / 2, y); x += w; d = Math.floor(d / 10); }
  }
  function drawClock(c, x, y) {                // m:ss, or ss.t in the last minute (NBA)
    const SD = SBD, w = MC.sbw, cwid = MC.sbcw;
    if (c >= 60) {
      const s = Math.ceil(c - 1e-6), m = Math.floor(s / 60), ss = s % 60, nm = m >= 10 ? 2 : 1, tw = (nm + 2) * w + cwid;
      let xx = x - tw / 2;
      if (nm === 2) { SN(SD[Math.floor(m / 10)], xx + w / 2, y); xx += w; }
      SN(SD[m % 10], xx + w / 2, y); xx += w; SN(SD[':'], xx + cwid / 2, y); xx += cwid;
      SN(SD[Math.floor(ss / 10)], xx + w / 2, y); xx += w; SN(SD[ss % 10], xx + w / 2, y);
    } else {
      const t = Math.floor(c * 10), s = Math.floor(t / 10), te = t % 10, ns = s >= 10 ? 2 : 1, tw = (ns + 1) * w + cwid;
      let xx = x - tw / 2;
      if (ns === 2) { SN(SD[Math.floor(s / 10)], xx + w / 2, y); xx += w; }
      SN(SD[s % 10], xx + w / 2, y); xx += w; SN(SD['.'], xx + cwid / 2, y); xx += cwid; SN(SD[te], xx + w / 2, y);
    }
  }
  function matchHintKind() { return cpuOnly ? 'mx' : MT.off === MT.userSide ? 'mo' : 'md'; }
  Object.assign(HINTS, {
    mo: [[['SHOOT'], 'SHOOT'], [['PASS'], 'PASS'], [['LOB'], 'LOB'], [['ICON_PASS'], 'ICON PASS'], [['PAUSE'], 'PAUSE']],
    md: [[['SHOOT'], 'STEAL'], [['LOB'], 'BLOCK'], [['PASS'], 'SWITCH'], [['POST_UP'], 'INTENSE D'], [['PAUSE'], 'PAUSE']],
    mx: [[['PAUSE'], 'PAUSE']],
    teamsel: [[['MENU_LEFT', 'MENU_RIGHT'], 'TEAM'], [['TAB_LEFT', 'TAB_RIGHT'], 'SIDE'], [['CONFIRM'], 'SELECT'], [['BACK'], 'BACK']],
    versus: [[['CONFIRM'], 'TIP OFF'], [['BACK'], 'BACK']],
    box: [[['MENU_LEFT', 'MENU_RIGHT'], 'TEAM'], [['BACK'], 'BACK']],
    subs: [[['MENU_UP', 'MENU_DOWN'], 'MOVE'], [['CONFIRM'], 'SWAP'], [['BACK'], 'BACK']],
    endgame: [[['MENU_LEFT', 'MENU_RIGHT'], 'MOVE'], [['CONFIRM'], 'SELECT']],
    rosters: [[['MENU_LEFT', 'MENU_RIGHT'], 'TEAM'], [['BACK'], 'BACK']],
  });

  // ===================== MATCH SCREENS (menus) =====================
  // Team select, versus, box score, substitutions, end of game, rosters. Same engine rules as the other
  // menus: they redraw only when dirty, and every label they show was pre-rendered by gen/build.py.
  function bdC(v, x, y) { numC(BD, MC.bdw, v, x, y); }
  function pairC(a, b, x, y) {                  // "a-b" centred on x (made-attempted)
    const s = String(a) + '-' + String(b), w = MC.bdw; let xx = x - s.length * w / 2;
    for (let i = 0; i < s.length; i++) { SN(BD[s[i]], xx + w / 2, y); xx += w; }
  }
  function matchMenuUpdate(kind, s, scr) {
    ensureMatchUI();
    const m = memOf(s.id);
    switch (kind) {
      case 'teamsel': {
        const nT = LG.teams.length, side = m.col || 0;
        if (rep('MENU_LEFT') || rep('MENU_RIGHT')) {
          const d = hit[IDX.MENU_LEFT] || (down[IDX.MENU_LEFT] && !down[IDX.MENU_RIGHT]) ? -1 : 1;
          if (side === 0) MSEL.home = (MSEL.home + d + nT) % nT; else MSEL.away = (MSEL.away + d + nT) % nT;
          if (MSEL.home === MSEL.away) { if (side === 0) MSEL.home = (MSEL.home + d + nT) % nT; else MSEL.away = (MSEL.away + d + nT) % nT; }
          sfx(1); dirty = true;
        } else if (rep('TAB_LEFT') || rep('TAB_RIGHT') || rep('MENU_UP') || rep('MENU_DOWN')) { m.col = side ? 0 : 1; sfx(1); dirty = true; }
        else if (pressed('CONFIRM')) { MSEL.cpu = s.id === 'teamsel_cpu'; sfx(2); go('versus'); }
        else if (pressed('BACK')) back();
        break;
      }
      case 'versus':
        if (pressed('CONFIRM')) { sfx(2); stack.pop(); go('match'); }
        else if (pressed('BACK')) back();
        break;
      case 'box':
        if (rep('MENU_LEFT') || rep('MENU_RIGHT') || rep('TAB_LEFT') || rep('TAB_RIGHT')) { m.tab = m.tab ? 0 : 1; sfx(1); dirty = true; }
        else if (pressed('BACK') || pressed('PAUSE')) back();
        break;
      case 'subs': {
        if (rep('MENU_UP')) { if (m.focus > 0) { m.focus--; sfx(1); dirty = true; } }
        else if (rep('MENU_DOWN')) { if (m.focus < 9) { m.focus++; sfx(1); dirty = true; } }
        else if (pressed('CONFIRM')) { subsPick(m, m.focus); }
        else if (pressed('BACK') || pressed('PAUSE')) { if (m.sel >= 0 && m.sel !== undefined) { m.sel = -1; dirty = true; sfx(3); } else back(); }
        break;
      }
      case 'endgame': {                         // buttons sit in a row: left/right (and up/down) move the focus
        const n = scr.items.length;
        if (rep('MENU_LEFT') || rep('MENU_UP')) { m.focus = (m.focus - 1 + n) % n; sfx(1); dirty = true; }
        else if (rep('MENU_RIGHT') || rep('MENU_DOWN')) { m.focus = (m.focus + 1) % n; sfx(1); dirty = true; }
        else if (pressed('CONFIRM')) runAction(scr.items[m.focus]);
        break;
      }
      case 'rosters': {
        const nT = LG.teams.length;
        if (rep('MENU_LEFT') || rep('TAB_LEFT')) { m.tab = (m.tab - 1 + nT) % nT; sfx(1); dirty = true; }
        else if (rep('MENU_RIGHT') || rep('TAB_RIGHT')) { m.tab = (m.tab + 1) % nT; sfx(1); dirty = true; }
        else if (pressed('BACK')) back();
        else if (pressed('PAUSE')) { sfx(2); go('pause'); }
        break;
      }
    }
  }
  function ensureMatchUI() { loadLeague(); matchCostumes(); }
  // subs: pick an on-court player and a bench player (either order) -> the swap is queued for the next dead ball
  function subsPick(m, row) {
    const s = cpuOnly ? 0 : MT.userSide;
    if (m.sel === undefined || m.sel < 0) { m.sel = row; sfx(2); dirty = true; return; }
    const a = m.sel, b = row, ja = onCourt(s, a), jb = onCourt(s, b);
    m.sel = -1; dirty = true;
    if ((ja >= 0) === (jb >= 0)) { sfx(3); return; }                    // need one on court and one on the bench
    const j = ja >= 0 ? ja : jb, ri = ja >= 0 ? b : a;
    if (fouledOut(MT.roster[s][ri])) { sfx(3); return; }
    for (let k = MT.pend.length - 1; k >= 0; k--) if (MT.pend[k][0] === j || MT.pend[k][1] === ri) MT.pend.splice(k, 1);
    MT.pend.push([j, ri]); sfx(2); ev('SUB QUEUED ' + j + '<-' + ri);
    if (MT.state === 'dead' && !MT.clockRun || MT.state === 'brk') applySubs();
  }
  function pendingFor(ri) { for (const q of MT.pend) if (q[1] === ri) return true; return false; }
  function pendingOut(j) { for (const q of MT.pend) if (q[0] === j) return true; return false; }

  // Layout (R2, 2K26 look): all match screens on the dark 'match' stage (MC.bg). Title top-left at the list
  // screens' spot; hint chips bottom-left (menu engine). Team select cards: TS_* (art in build.py, same numbers).
  const TS_X = 168, TS_Y = -10, TS_W = 236, TS_H = 316, TS_TOP = TS_Y + TS_H / 2;
  function matchMenuDraw(kind, s, scr, hot) {
    ensureMatchUI();
    const m = memOf(s.id);
    BG = MC.bg;
    switch (kind) {
      case 'teamsel': {
        S('ttl:' + scr.title, -300, 206);
        const side = m.col || 0, cpu = s.id === 'teamsel_cpu';
        [MSEL.home, MSEL.away].forEach((tid, k) => {
          const x = k ? TS_X : -TS_X, t = LG.teams[tid], ly = TS_TOP - 100;
          S('panel:team', x, TS_Y);
          const hk = 'tag:' + (k ? 'AWAY' : 'HOME'), ck = cpu || k ? 'tagg:CPU' : 'tagy:YOU';   // header band: side + who plays it
          S(hk, x - TS_W / 2 + 14 + W(hk) / 2, TS_TOP - 16); S(ck, x + TS_W / 2 - 14 - W(ck) / 2, TS_TOP - 16);
          SN(LOGO[120][tid], x, ly);
          S('tc:' + t.city, x, TS_TOP - 176); S('tn:' + t.name, x, TS_TOP - 206);   // 30 px apart: no overlap
          S('colh:TEAM OVR', x - 24, TS_TOP - 276); numC(SD, MC.sdw, t.ovr, x + 44, TS_TOP - 276);
          if (side === k) { S('tarrL', x - 96, ly); S('tarrR', x + 96, ly); }   // inside the card, beside the logo
          hot({ x0: x - TS_W / 2, x1: x + TS_W / 2, y0: TS_Y - TS_H / 2, y1: TS_TOP, h: () => { if ((m.col || 0) !== k) { m.col = k; sfx(1); dirty = true; } },
            c: (mx) => { m.col = k; const nT = LG.teams.length, d = mx < x ? -1 : 1;
              if (k === 0) { MSEL.home = (MSEL.home + d + nT) % nT; if (MSEL.home === MSEL.away) MSEL.home = (MSEL.home + d + nT) % nT; }
              else { MSEL.away = (MSEL.away + d + nT) % nT; if (MSEL.home === MSEL.away) MSEL.away = (MSEL.away + d + nT) % nT; }
              sfx(1); dirty = true; } });
        });
        const f = slide('focus', s.id, side ? TS_X : -TS_X, TS_Y); S('frame:team', f[0], f[1]);
        S('big:VS', 0, TS_TOP - 100);
        break;
      }
      case 'versus': {
        const h = LG.teams[MSEL.home], a = LG.teams[MSEL.away];
        SN(VSL[MSEL.home], -160, 0); SN(VSR[MSEL.away], 160, 0);      // team-colour light fading into the stage
        [h, a].forEach((t, k) => {
          const x = k ? 170 : -170;
          SN(LOGO[120][k ? MSEL.away : MSEL.home], x, 76);
          S('tc:' + t.city, x, -6); S('tn:' + t.name, x, -36);
          S('colh:OVR', x - 20, -78); numC(SD, MC.sdw, t.ovr, x + 18, -78);
        });
        S('vs:VS', 0, 76);
        S('eg:rule', 0, -108);
        S('ar:' + h.arena, 0, -130);
        S('val:' + OPTS.quarter.values[optIndex('quarter')], -70, -160); S('val:' + OPTS.difficulty.values[optIndex('difficulty')], 70, -160);
        S('colh:QUARTERS', -70, -182); S('colh:DIFFICULTY', 70, -182);
        break;
      }
      case 'box': {
        S('ttl:' + scr.title, -300, 206);
        const side = m.tab ? 1 : 0;
        for (let k = 0; k < 2; k++) {
          const x = k ? 90 : -90; SN(TMT[MT.tid[k]], x - 22, 168); numC(SD, MC.sdw, MT.score[k], x + 64, 168);
          if (k === side) S('ul:team', x - 22, 148);   // under the team tag (tmt is 130 wide, centred at x - 22)
          hot({ x0: x - 90, x1: x + 90, y0: 154, y1: 184, c: () => { if (m.tab !== k) { m.tab = k; sfx(1); dirty = true; } } });
        }
        drawBox(side);
        break;
      }
      case 'subs': drawSubs(m); break;
      case 'endgame': drawEnd(s, scr, m, hot); break;
      case 'rosters': drawRosters(m, hot); break;
    }
  }
  const BXC = [-112, -76, -42, -8, 26, 60, 104, 156, 206, 252, 288];   // MIN PTS REB AST STL BLK FG 3PT FT TO PF
  const BXH = ['MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'FG', '3PT', 'FT', 'TO', 'PF'];
  const BX_HY = 132, BX_Y0 = 106, BX_DY = 26;                          // header row, first row, row pitch
  function drawBox(side) {
    S('bx:hd', 0, BX_HY); S('colh:PLAYER', -250, BX_HY);
    BXH.forEach((h, k) => S('colh:' + h, BXC[k], BX_HY));
    const tot = newBox();
    for (let ri = 0; ri < 10; ri++) {
      const pid = MT.roster[side][ri], b = MT.box[pid], y = BX_Y0 - ri * BX_DY;
      if (!b) continue;
      S(ri % 2 ? 'bx:row' : 'bx:rowa', 0, y);
      if (onCourt(side, ri) >= 0 && matchMode) S('dot', -293, y);
      NM(pid, -288, y);
      if (fouledOut(pid)) S('tagr:OUT', -150, y);
      const vals = [Math.floor(b.sec / 60), b.pts, b.reb, b.ast, b.stl, b.blk];
      vals.forEach((v, k) => bdC(v, BXC[k], y));
      pairC(b.fgm, b.fga, BXC[6], y); pairC(b.tpm, b.tpa, BXC[7], y); pairC(b.ftm, b.fta, BXC[8], y);
      bdC(b.to, BXC[9], y); bdC(b.pf, BXC[10], y);
      for (const k in tot) tot[k] += b[k];
    }
    const y = BX_Y0 - 10 * BX_DY - 4;
    S('bx:tot', 0, y); S('colh:TOTAL', -250, y);
    [Math.floor(tot.sec / 300), tot.pts, tot.reb, tot.ast, tot.stl, tot.blk].forEach((v, k) => { if (k) bdC(v, BXC[k], y); });
    pairC(tot.fgm, tot.fga, BXC[6], y); pairC(tot.tpm, tot.tpa, BXC[7], y); pairC(tot.ftm, tot.fta, BXC[8], y); bdC(tot.to, BXC[9], y); bdC(tot.pf, BXC[10], y);
  }
  function drawSubs(m) {
    S('ttl:SUBSTITUTIONS', -300, 206);
    const s = cpuOnly ? 0 : MT.userSide;
    SN(TMT[MT.tid[s]], 215, 206);                   // right edge on the rows' right edge
    S('colh:PLAYER', -190, 160); S('colh:POS', -50, 160); S('colh:OVR', -12, 160); S('colh:ENERGY', 62, 160); S('colh:PF', 134, 160); S('colh:MIN', 170, 160); S('colh:STATUS', 230, 160);
    for (let ri = 0; ri < 10; ri++) {
      const pid = MT.roster[s][ri], pl = LG.players[pid], b = MT.box[pid], y = 136 - ri * 29, j = onCourt(s, ri);
      S(m.sel === ri ? 'srow:sel' : ri === m.focus ? 'srow:f' : 'srow', 0, y);
      S('pos:' + (j >= 0 ? ['PG', 'SG', 'SF', 'PF', 'C'][j] : 'BN'), -258, y);
      NM(pid, -228, y);
      S('pos:' + pl.pos, -50, y); bdC(pl.ovr, -12, y);
      SN(ENB[Math.max(0, Math.min(20, Math.round(MT.EN[pid] / 5)))], 62, y);
      bdC(b.pf, 134, y); bdC(Math.floor(b.sec / 60), 170, y);
      if (fouledOut(pid)) S('tagr:FOULED OUT', 230, y);   // status column centred at 230: widest tag (SUB PENDING) stays inside the 560 row
      else if (pendingFor(ri) || (j >= 0 && pendingOut(j))) S('tagy:SUB PENDING', 230, y);
      else if (j >= 0) S('tag:ON COURT', 230, y);
    }
    const f = slide('focus', 'subs', 0, 136 - m.focus * 29); S('srowframe', f[0], f[1]);
    S('colh:SWAPS HAPPEN AT THE NEXT DEAD BALL', 0, -170);
  }
  // End of game (2K final screen): scoreboard header (team-colour light, 120 px logos, big scores, yellow
  // FINAL pill), then top performer per team + a team stats comparison, then three buttons in a row.
  const EG_X = 200, EG_SY = 120, EG_MY = -6, EG_BY = -150, EG_BX = 196;
  const EGS = [['FG', 'fgm', 'fga'], ['3PT', 'tpm', 'tpa'], ['REB', 'reb'], ['AST', 'ast'], ['TO', 'to']];
  function drawEnd(s, scr, m, hot) {
    SN(VSL[MT.tid[0]], -160, 0); SN(VSR[MT.tid[1]], 160, 0);
    const tot = [newBox(), newBox()];
    for (let k = 0; k < 2; k++) {
      const x = k ? EG_X : -EG_X, t = LG.teams[MT.tid[k]];
      SN(LOGO[120][MT.tid[k]], x, 136); S('tc:' + t.city, x, 58); S('tn:' + t.name, x, 28);
      numC(GD, MC.gdw, MT.score[k], k ? 88 : -88, EG_SY);
      let best = MT.roster[k][0];                       // top performer: most points
      for (const pid of MT.roster[k]) { const b = MT.box[pid]; if (!b) continue; for (const f in tot[k]) tot[k][f] += b[f]; if (b.pts > MT.box[best].pts) best = pid; }
      const b = MT.box[best];
      S('colh:TOP PERFORMER', x, EG_MY); NM(best, x - NMW[best] / 2, EG_MY - 22);
      S('colh:PTS', x - 52, EG_MY - 48); S('colh:REB', x, EG_MY - 48); S('colh:AST', x + 52, EG_MY - 48);
      numC(SD, MC.sdw, b.pts, x - 52, EG_MY - 70); numC(SD, MC.sdw, b.reb, x, EG_MY - 70); numC(SD, MC.sdw, b.ast, x + 52, EG_MY - 70);
    }
    S('egfin:' + (MT.period > 4 ? 'FINAL / OT' : 'FINAL'), 0, EG_SY);
    S('eg:rule', 0, 12);
    S('colh:TEAM STATS', 0, EG_MY);
    EGS.forEach((r, i) => {
      const y = EG_MY - 22 - i * 19;
      S('colh:' + r[0], 0, y);
      if (r[2]) { pairC(tot[0][r[1]], tot[0][r[2]], -62, y); pairC(tot[1][r[1]], tot[1][r[2]], 62, y); }
      else { bdC(tot[0][r[1]], -62, y); bdC(tot[1][r[1]], 62, y); }
    });
    S('eg:rule', 0, EG_BY + 34);
    const n = scr.items.length;
    for (let i = 0; i < n; i++) S('egb', (i - (n - 1) / 2) * EG_BX, EG_BY);
    const f = slide('focus', s.id, (m.focus - (n - 1) / 2) * EG_BX, EG_BY); S('egb:f', f[0], f[1]);   // yellow slab slides under the labels
    scr.items.forEach((it, i) => {
      const x = (i - (n - 1) / 2) * EG_BX;
      S((i === m.focus ? 'prk:' : 'pr:') + it.label, x, EG_BY);
      hot({ x0: x - 92, x1: x + 92, y0: EG_BY - 19, y1: EG_BY + 19, h: () => { if (m.focus !== i) { m.focus = i; sfx(1); dirty = true; } }, c: () => { m.focus = i; runAction(it); } });
    });
  }
  const RCOL = ['three', 'mid', 'close', 'dunk', 'handle', 'pass', 'speed', 'def', 'reb'], RCH = ['3PT', 'MID', 'CLS', 'DNK', 'HND', 'PAS', 'SPD', 'DEF', 'REB'];
  const RO_HY = 90, RO_Y0 = 64, RO_DY = 26;                          // header row, first row, row pitch
  function drawRosters(m, hot) {
    S('ttl:ROSTERS', -300, 206);
    const tid = m.tab || 0, t = LG.teams[tid], ck = 'tc:' + t.city, nk = 'tn:' + t.name;
    // team header aligned to the table: logo on its left edge, city + name left-aligned beside it, TEAM OVR and
    // the team arrows on its right edge
    SN(LOGO[64][tid], -268, 144); S(ck, -226 + W(ck) / 2, 158); S(nk, -226 + W(nk) / 2, 130);
    S('colh:TEAM OVR', 220, 158); numC(SD, MC.sdw, t.ovr, 220, 134);
    S('marrL', 149, 144); S('marrR', 291, 144);
    hot({ x0: 138, x1: 162, y0: 130, y1: 158, c: () => { m.tab = (tid - 1 + LG.teams.length) % LG.teams.length; sfx(1); dirty = true; } });
    hot({ x0: 278, x1: 302, y0: 130, y1: 158, c: () => { m.tab = (tid + 1) % LG.teams.length; sfx(1); dirty = true; } });
    S('bx:hd', 0, RO_HY); S('colh:#', -290, RO_HY); S('colh:PLAYER', -210, RO_HY); S('colh:POS', -110, RO_HY); S('colh:OVR', -76, RO_HY);
    RCH.forEach((h, k) => S('colh:' + h, -36 + k * 38, RO_HY));
    for (let ri = 0; ri < 10; ri++) {
      const pl = LG.players[tid * 10 + ri], y = RO_Y0 - ri * RO_DY;
      S(ri % 2 ? 'bx:row' : 'bx:rowa', 0, y);
      bdC(pl.num, -290, y); NM(tid * 10 + ri, -268, y); S('pos:' + pl.pos, -110, y); bdC(pl.ovr, -76, y);
      RCOL.forEach((k, c) => bdC(pl[k], -36 + c * 38, y));
    }
  }

  // test hooks (read-only views + a fast-forward for CPU vs CPU simulations)
  const MATCH_HOOKS = {
    MT, LG, MSEL, RL, get mode() { return matchMode; }, get cpu() { return cpuOnly; }, get userIdx() { return user; }, get ballState() { return ballState; }, get ballOwner() { return ballOwner; }, P, get user() { return user; },
    dirOf, atkDir: () => atkDir(), sel: (h, a, cpu) => { MSEL.home = h; MSEL.away = a; MSEL.cpu = !!cpu; },
    sim: (sec, step) => { const dt = step || 1 / 60, n = Math.round(sec / dt); const t0 = now(); for (let k = 0; k < n && top() && top().id === 'match'; k++) { matchUpdate(dt); hit.fill(0); } return now() - t0; },
    update: dt => matchUpdate(dt), setClock: c => { MT.clock = c; }, setShot: c => { MT.shot = c; }, setState: s => { MT.state = s; },
    give: i => { gainBall(i, 'pass'); MT.state = 'live'; MT.clockRun = true; },
    place: (i, x, y) => { P[i].x = x; P[i].y = y; P[i].vx = 0; P[i].vy = 0; P[i].tx = x; P[i].ty = y; },
    pass: (a, b, k) => launchPass(a, b, k), steal: d => stealTry(d), foul: (f, v, k, n) => callFoul(f, v, k, n), applySubs: () => applySubs(),
    shot: (i, type) => aiShot(i, type), endPeriod: () => endPeriod(), inPaint: (x, y, D) => inPaint(x, y, D),
    get pending() { return MT.pend.slice(); }, costBench: () => { const t0 = now(); for (let i = 0; i < 1000; i++) matchUpdate(1 / 60); return now() - t0; },
  };
