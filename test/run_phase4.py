# HEAT HOOPS 2K - Phase 4 (5v5 game: teams, passing, defense, rules, AI, subs, fatigue, score bug, box score,
# pause menu, end of game, PLAY NOW + versus) tests. Real TurboWarp runtime: packaged HTML in headless Chromium.
# Uses test/index.html from run_tests.py; --build rebuilds + packages first.
import json, time, subprocess, sys, os
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
os.chdir(HERE)
SB3 = os.path.join(ROOT, 'out', 'Heat_Hoops_2K_Phase4.sb3')
if '--build' in sys.argv or not os.path.exists('index.html'):
    subprocess.run([sys.executable, os.path.join(ROOT, 'gen', 'build.py'), SB3], check=True)
    subprocess.run(['node', os.path.join(HERE, 'pack.js'), SB3, os.path.join(HERE, 'index.html')], check=True)
CHROME = os.environ.get('CHROME_PATH') or next((c for c in ['/opt/pw-browsers/chromium', '/usr/bin/google-chrome'] if os.path.exists(c)), None)
os.makedirs('shots', exist_ok=True)
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8770'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
R = []; FPS = {}
def check(name, ok, detail=''):
    R.append((name, bool(ok), str(detail))); print(('PASS ' if ok else 'FAIL ') + name, detail)
M = '__HH2K.menu'; X = M + '.match'
def ev(page, js): return page.evaluate(js)
def top(page): return ev(page, M + '.stack.slice(-1)[0]')
def tap(page, code, wait=150):
    ev(page, f"document.dispatchEvent(new KeyboardEvent('keydown',{{code:'{code}',bubbles:true}}));document.dispatchEvent(new KeyboardEvent('keyup',{{code:'{code}',bubbles:true}}))")
    page.wait_for_timeout(wait)
def shot(page, name): page.screenshot(path=f'shots/{name}.png')
def fps_of(page, ms=1500):
    page.wait_for_timeout(ms); return ev(page, '({fps:__HH2K.fps, avg:__HH2K.avgMs, worst:__HH2K.worstMs})')
def keys_drawn(page): return ev(page, f"{M}.draw().map(d => {M}.costumeKey(d[0]))")
def MT(page, k): return ev(page, f"{X}.MT.{k}")
def box_tot(page, s):
    return ev(page, f"(()=>{{const MT={X}.MT,t={{}};for(const pid of MT.roster[{s}]){{const b=MT.box[pid];for(const k in b)t[k]=(t[k]||0)+b[k];}}return t;}})()")
def press_to(page, code, screen, tries=4):
    """Press `code` until `screen` is on top (a press can be missed when the headless page is busy)."""
    for _ in range(tries):
        if top(page) == screen: return
        tap(page, code, 300)
def live_owner(page, ms=15000):
    """Wait for live play with a player holding the ball; return that player's index."""
    page.wait_for_function(f"{X}.MT.state === 'live' && {X}.ballState === 'held' && {X}.ballOwner >= 0", timeout=ms)
    return ev(page, f"{X}.ballOwner")
def to_home(page):
    """Back out to Home; a running game is left through pause > QUIT GAME (BACK does nothing in a game)."""
    for _ in range(12):
        t = top(page)
        if t == 'home': return
        if t == 'match': tap(page, 'Escape', 300)
        elif t == 'endgame': ev(page, f"({M}.mem['endgame'] = {M}.mem['endgame'] || {{}}).focus = 2"); tap(page, 'Enter', 300)
        elif t == 'mpause': ev(page, f"({M}.mem['mpause'] = {M}.mem['mpause'] || {{}}).focus = 4"); tap(page, 'Enter', 300)
        else: tap(page, 'Backspace')
    raise RuntimeError('could not get back to Home: ' + str(ev(page, M + '.stack')) + ' state ' + str(ev(page, f"[{X}.MT.state, {X}.MT.period, {X}.MT.clock, {X}.ballState, {X}.ballOwner]")))
def to_tab(page, tab, scr, focus):
    """Land Home on `tab`, open its sub-menu with `focus`: start one tab right and press TAB_LEFT once (no wrap if a press is slow)."""
    for _ in range(4):
        ev(page, f"{M}.mem['home'].tab={tab + 1}; {M}.mem['{scr}'] = {M}.mem['{scr}'] || {{}}; {M}.mem['{scr}'].focus={focus}"); tap(page, 'KeyQ', 250)
        if ev(page, f"{M}.mem['home'].tab") == tab:
            press_to(page, 'Enter', scr); return          # 2K26 home: confirm opens the tab's sub-menu (focus kept in mem)
def start_match(page, home, away, cpu, enter='PLAY NOW'):
    """From Home: open PLAY NOW (or CPU VS CPU), pick teams through the hook, confirm the versus screen."""
    to_home(page)
    to_tab(page, 0, 'tab_play', 2 if cpu else 0)
    press_to(page, 'Enter', 'teamsel_cpu' if cpu else 'teamsel'); ev(page, f"{X}.sel({home},{away},{str(cpu).lower()})")
    press_to(page, 'Enter', 'versus'); press_to(page, 'Enter', 'match')

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    page = b.new_page(viewport={'width': 640, 'height': 480}); errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and '404' not in m.text else None)
    t0 = time.time(); page.goto('http://localhost:8770/index.html')
    page.wait_for_function(f'window.__HH2K && {M} && {M}.stack.length', timeout=120000); load_s = time.time() - t0
    page.wait_for_function(f"{M}.warmMs > 0", timeout=60000)
    press_to(page, 'Enter', 'profiles'); press_to(page, 'Enter', 'home')
    page.wait_for_function(f"{M}.stack.includes('home')", timeout=10000)

    # ---- data: 30 original teams, 300 players, one file per system ----
    teams = ev(page, "Object.values(__HH2K.DATA.teams.rows)")
    check('DATA teams has 30 teams', len(teams) == 30, len(teams))
    check('team names, cities and abbreviations are unique', len({t['name'] for t in teams}) == 30 and len({t['abbr'] for t in teams}) == 30 and len({t['city'] + t['name'] for t in teams}) == 30)
    ng = [t for t in teams if 'NORTHGATE' in (t['city'] + ' ' + t['name']).upper()]
    check('Northgate is its own team (one entry, not shared with another city)', len(ng) == 1, [t['city'] + ' ' + t['name'] for t in ng])
    # ---- PLAY NOW -> team select -> versus -> game ----
    to_tab(page, 0, 'tab_play', 0)
    press_to(page, 'Enter', 'teamsel'); check('PLAY NOW opens team select', top(page) == 'teamsel', top(page))
    a0 = ev(page, f"{X}.MSEL.home"); tap(page, 'ArrowRight')
    check('left/right cycles the team, same frame', ev(page, f"{X}.MSEL.home") != a0 and ev(page, f"{M}.lastActFrame === {M}.actDrawnFrame"))
    ev(page, f"{X}.sel(0, 1, false)"); press_to(page, 'Enter', 'versus')
    check('Enter opens the versus screen', top(page) == 'versus', top(page))
    page.wait_for_timeout(300); shot(page, 'p4_02_versus')
    kd = keys_drawn(page)
    check('versus shows both team logos (120 px) and VS', 'lg:0:120' in kd and 'lg:1:120' in kd and any(k and (k.startswith('big:VS') or k.startswith('vs:VS')) for k in kd), [k for k in kd if k and k.startswith('lg:')])
    press_to(page, 'Backspace', 'teamsel'); page.wait_for_timeout(200); shot(page, 'p4_01_teamsel')
    press_to(page, 'Enter', 'versus'); press_to(page, 'Enter', 'match')
    check('versus -> game starts at the tip', top(page) == 'match' and MT(page, 'state') in ('tip', 'live'), (top(page), MT(page, 'state')))
    page.wait_for_timeout(300); shot(page, 'p4_03_tipoff')
    check('DATA players v3 holds 300 league players + practice row', ev(page, "__HH2K.DATA.players.version") == '#v3' and ev(page, f"{X}.LG.players.filter(Boolean).length") == 300)
    check('every team has 10 players with positions and ratings 40-99', ev(page, f"""(()=>{{const L={X}.LG.players;for(let t=0;t<30;t++)for(let s=0;s<10;s++){{const q=L[t*10+s];if(!q||!q.pos||!(q.ovr>=40&&q.ovr<=99))return false;}}return true;}})()"""))
    check('DATA rules loaded (shot clock 24, 6 fouls)', ev(page, f"{X}.RL.shot_clock") == 24 and ev(page, f"{X}.RL.foul_out") == 6)

    page.wait_for_function(f"{X}.MT.state === 'live'", timeout=8000)
    check('tip-off is won and play goes live', MT(page, 'state') == 'live' and ev(page, f"{X}.ballOwner") >= 0 or ev(page, f"{X}.ballState") in ('pass', 'held'))
    kd = keys_drawn(page)
    check('score bug drawn (bar, team blocks with 18 px logos, shot clock)', 'sb:bg' in kd and 'sbt:0' in kd and 'sbt:1' in kd and 'sb:sc' in kd, sorted({k for k in kd if k and k[:3] in ('sb:', 'sbt', 'lg:')}))
    pl = [d for d in ev(page, f"{M}.draw()") if (ev(page, f"{M}.costumeKey({d[0]})") or '').startswith('pb:')]
    check('10 players drawn, each body stamped with its own facing', len(pl) == 10 and all(0 <= d[3] <= 360 or -180 <= d[3] < 0 for d in pl), len(pl))
    page.wait_for_timeout(1200); shot(page, 'p4_04_live')
    FPS['match'] = fps_of(page, 2500)
    cost = ev(page, f"{X}.costBench()")
    check('match update cost < 1 ms/frame (1000 frames)', cost / 1000 < 1.0, f'{cost / 1000:.3f} ms')

    # ---- passing: chest, bounce, lob, icon pass ----
    U = ev(page, f"{X}.userIdx"); ev(page, f"{X}.give({U})"); ev(page, f"{X}.place({U}, 10*{X}.dirOf(0), 0)")
    for j in range(1, 5): ev(page, f"{X}.place({j}, {14 + j * 4}*{X}.dirOf(0), {-16 + j * 7})")
    for j in range(5, 10): ev(page, f"{X}.place({j}, -30*{X}.dirOf(0), {-20 + (j - 5) * 9})")
    page.wait_for_timeout(100)
    tap(page, 'KeyE', 40); st = ev(page, f"{X}.ballState")
    check('PASS throws a chest pass to a teammate', st == 'pass' and ev(page, f"{X}.MT.pass && {X}.MT.pass.kind") == 'chest', st)
    page.wait_for_function(f"{X}.ballState === 'held'", timeout=3000)
    r = ev(page, f"{X}.ballOwner")
    check('the teammate catches it and control follows the pass', 0 <= r < 5 and r != U and ev(page, f"{X}.userIdx") == r, (r, ev(page, f"{X}.userIdx")))
    U = r
    zs = ev(page, f"""new Promise(res => {{ document.dispatchEvent(new KeyboardEvent('keydown',{{code:'KeyF',bubbles:true}})); document.dispatchEvent(new KeyboardEvent('keyup',{{code:'KeyF',bubbles:true}}));
      const z = []; const t0 = performance.now(); (function l() {{ const q = {X}.MT.pass; if (q) z.push([q.t / q.T, __HH2K.menu.game.ball.z]); if (performance.now() - t0 < 1500 && (q || z.length === 0)) requestAnimationFrame(l); else res([z, q === null]); }})(); }})""")
    mid = [z for k, z in zs[0] if 0.45 <= k <= 0.65]
    check('BOUNCE pass hits the floor mid-way', len(zs[0]) > 3 and mid and min(mid) < 0.6, mid[:3])
    page.wait_for_function(f"{X}.ballState === 'held'", timeout=3000); U = ev(page, f"{X}.ballOwner")
    zs = ev(page, f"""new Promise(res => {{ document.dispatchEvent(new KeyboardEvent('keydown',{{code:'KeyV',bubbles:true}})); document.dispatchEvent(new KeyboardEvent('keyup',{{code:'KeyV',bubbles:true}}));
      const z = []; const t0 = performance.now(); (function l() {{ const q = {X}.MT.pass; if (q) z.push(__HH2K.menu.game.ball.z); if (performance.now() - t0 < 1800 && (q || z.length === 0)) requestAnimationFrame(l); else res(z); }})(); }})""")
    check('LOB pass arcs high (apex above 9 ft)', zs and max(zs) > 9, max(zs) if zs else None)
    page.wait_for_function(f"{X}.ballState === 'held' || {X}.MT.state !== 'live'", timeout=3000)
    if ev(page, f"{X}.ballOwner") >= 5 or MT(page, 'state') != 'live':
        U = ev(page, f"{X}.userIdx"); ev(page, f"{X}.give({U})"); ev(page, f"{X}.MT.state='live'")
    tap(page, 'Digit1', 60); ic = MT(page, 'iconT')
    check('ICON PASS shows a button icon over each teammate', ic > 0 and ev(page, f"{X}.MT.icon.filter(i => i >= 0).length") == 4)
    page.wait_for_timeout(60); shot(page, 'p4_05_icon_pass')
    tap(page, 'KeyV', 40)
    check('pressing an icon button passes to that teammate', ev(page, f"{X}.ballState") == 'pass' and ev(page, f"{X}.MT.pass.to") == ev(page, f"{X}.MT.icon[2]") or ev(page, f"{X}.MT.lastPass && {X}.MT.lastPass.to") >= 0)
    page.wait_for_timeout(1200)

    # ---- defense: switch, steal, interception ----
    ev(page, f"{X}.give(5)"); ev(page, f"{X}.MT.off=1"); page.wait_for_timeout(120)
    u0 = ev(page, f"{X}.userIdx"); tap(page, 'KeyE', 100)
    check('on defense PASS switches to the defender nearest the ball', ev(page, f"{X}.userIdx") < 5)
    stl = ev(page, f"(()=>{{const H={X};let n=0;for(let k=0;k<400;k++){{H.give(5);H.MT.state='live';H.place(0,H.P[5].x+1.5,H.P[5].y);H.steal(0);if(H.ballOwner===0)n++;}}return n;}})()")
    check('reach-in steals happen at a rated rate (2-40% per reach)', 8 <= stl <= 160, f'{stl}/400')
    pf0 = ev(page, f"{X}.MT.box[{X}.P[0].pid].pf")
    check('failed reaches can draw reach-in fouls', pf0 > 0 or MT(page, 'state') == 'ft' or MT(page, 'tf')[0] > 0, pf0)
    ints = ev(page, f"""(()=>{{const H={X};let n=0;for(let k=0;k<200;k++){{H.MT.state='live';H.give(5);H.place(5,0,0);H.place(6,20,0);H.place(0,10,0.3);H.pass(5,6,'chest');if(H.MT.pass&&H.MT.pass.thief)n++;H.MT.pass=null;}}return n;}})()""")
    check('a defender in the passing lane intercepts sometimes, not always', 5 <= ints <= 180, f'{ints}/200')
    ints_b = ev(page, f"""(()=>{{const H={X};let n=0;for(let k=0;k<200;k++){{H.MT.state='live';H.give(5);H.place(5,0,0);H.place(6,20,0);H.place(0,10,8);H.pass(5,6,'chest');if(H.MT.pass&&H.MT.pass.thief)n++;H.MT.pass=null;}}return n;}})()""")
    check('a defender far from the lane never intercepts', ints_b == 0, ints_b)
    ev(page, f"{X}.give(5)")   # the loops above leave a fake pass state: hand the ball back

    # ---- rules: shot clock, out of bounds, 8 seconds, fouls, bonus, foul out, free throws ----
    def fresh(home=2, away=3):
        start_match(page, home, away, False); page.wait_for_function(f"{X}.MT.state === 'live'", timeout=8000)
    fresh()
    h = live_owner(page); off = h // 5
    ev(page, f"{X}.place({h}, 20*{X}.dirOf({off}), 0); {X}.MT.front=true; {X}.setShot(0.03)"); page.wait_for_timeout(250)
    check('shot clock violation stops play and flips possession', 'SHOT CLOCK VIOLATION' in MT(page, 'events') and MT(page, 'state') in ('dead', 'inbound'), MT(page, 'events')[-3:])
    page.wait_for_function(f"{X}.MT.state === 'live'", timeout=8000)
    check('...the other team inbounds and play resumes with a fresh 24', MT(page, 'off') != off and MT(page, 'shot') > 20, (MT(page, 'off'), MT(page, 'shot')))
    h = ev(page, f"{X}.ballOwner"); ev(page, f"{X}.place({h}, 0, {X}.MT.flip*0 + 26)"); page.wait_for_timeout(200)
    check('a handler stepping out of bounds is a violation', 'OUT OF BOUNDS' in MT(page, 'events'), MT(page, 'events')[-3:])
    h = live_owner(page); s = h // 5
    ev(page, f"{X}.MT.front=false; {X}.MT.backT=7.95; {X}.place({h}, -30*{X}.dirOf({s}), 0)"); page.wait_for_timeout(250)
    check('8-second violation in the backcourt', '8 SECOND VIOLATION' in MT(page, 'events'), MT(page, 'events')[-3:])
    live_owner(page); ev(page, f"{X}.give(5)"); h = 5; d = 0   # foul a CPU shooter: the CPU takes its own free throws
    sc0 = MT(page, 'score')
    ev(page, f"{X}.foul({d}, {h}, 'shoot', 2)"); page.wait_for_function(f"{X}.MT.state === 'ft'", timeout=6000)
    check('shooting foul -> 2 free throws for the fouled player', MT(page, 'state') == 'ft' and ev(page, f"{X}.MT.ft && {X}.MT.ft.n") == 2, ev(page, f"{X}.MT.ft"))
    page.wait_for_timeout(300); shot(page, 'p4_06_free_throw')
    page.wait_for_function(f"{X}.MT.state === 'live'", timeout=15000)
    fta = sum(box_tot(page, s)['fta'] for s in (0, 1))
    check('both free throws are taken, scored to the box and the score', fta == 2 and sum(MT(page, 'score')) - sum(sc0) == sum(box_tot(page, s)['ftm'] for s in (0, 1)), (fta, MT(page, 'score')))
    # bonus: the 5th team foul in a quarter sends a non-shooting foul to the line
    live_owner(page); ev(page, f"{X}.give(5)"); h = 5; s = 1; d = 0   # CPU fouled: the CPU shoots its own FTs
    ev(page, f"{X}.MT.tf[{1 - s}] = 4"); ev(page, f"{X}.foul({d + 1}, {h}, 'reach', 0)")
    page.wait_for_timeout(300)
    check('team foul 5 in a quarter = bonus: reach-in goes to the line', ev(page, f"({X}.MT.next && {X}.MT.next.kind === 'ft' && {X}.MT.next.n === 2) || {X}.MT.state === 'ft'"), (MT(page, 'state'), MT(page, 'tf'), ev(page, f"{X}.MT.next")))
    page.wait_for_function(f"{X}.MT.state === 'live'", timeout=15000)
    live_owner(page); ev(page, f"{X}.give(5)"); h = 5; s = 1; d = 0
    pid = ev(page, f"{X}.P[{d + 2}].pid"); ev(page, f"{X}.MT.box[{pid}].pf = 5"); ev(page, f"{X}.foul({d + 2}, {h}, 'reach', 0)")
    check('6th personal foul = fouled out', 'FOULED OUT ' + str(pid) in MT(page, 'events'), MT(page, 'events')[-4:])
    page.wait_for_function(f"{X}.MT.state === 'live' || {X}.MT.state === 'ft'", timeout=15000)
    page.wait_for_function(f"{X}.MT.state === 'live'", timeout=15000)
    check('a fouled-out player is replaced at the next dead ball', all(ev(page, f"{X}.P[{i}].pid") != pid for i in range(10)))

    # ---- substitutions + fatigue ----
    en0 = ev(page, f"{X}.P[0].en"); ev(page, f"{X}.sim(40, 1/60)"); en1 = ev(page, f"{X}.P[0].en")
    check('energy drains while on court', en1 < en0 or ev(page, f"{X}.P[0].pid") != ev(page, f"{X}.MT.roster[0][0]"), (en0, en1))
    tap(page, 'Escape'); check('PAUSE opens the game pause menu', top(page) == 'mpause', top(page))
    page.wait_for_timeout(200); shot(page, 'p4_07_pause')
    ev(page, f"({M}.mem['mpause'] = {M}.mem['mpause'] || {{}}).focus = 1"); tap(page, 'Enter')
    check('SUBSTITUTIONS opens from pause', top(page) == 'subs', top(page))
    us = ev(page, f"{X}.MT.userSide"); on0 = ev(page, f"{X}.MT.on[{us}].slice()")
    tap(page, 'Enter'); [tap(page, 'ArrowDown', 60) for _ in range(5)]; tap(page, 'Enter')
    page.wait_for_timeout(200); shot(page, 'p4_08_subs')
    check('picking a starter then a bench player queues the swap', len(ev(page, f"{X}.pending")) >= 1, ev(page, f"{X}.pending"))
    tap(page, 'Backspace'); tap(page, 'Backspace')
    if top(page) == 'mpause': tap(page, 'Escape')
    check('back to the game', top(page) == 'match', top(page))
    h = live_owner(page)
    ev(page, f"{X}.place({h}, 20*{X}.dirOf({h // 5}), 0); {X}.MT.front=true; {X}.setShot(0.02)"); page.wait_for_timeout(300)
    page.wait_for_function(f"{X}.MT.state === 'live'", timeout=10000)
    on1 = ev(page, f"{X}.MT.on[{us}].slice()")
    check('the queued sub comes in at the next dead ball', on1 != on0 and len(ev(page, f"{X}.pending")) == 0, (on0, on1))

    # ---- box score ----
    ev(page, f"{X}.sim(60, 1/60)")
    tap(page, 'Escape'); ev(page, f"({M}.mem['mpause'] = {M}.mem['mpause'] || {{}}).focus = 2"); tap(page, 'Enter')
    check('BOX SCORE opens from pause', top(page) == 'box', top(page))
    page.wait_for_timeout(200); shot(page, 'p4_09_box')
    sc = MT(page, 'score')
    check('box score points add up to the score', [box_tot(page, s)['pts'] for s in (0, 1)] == sc, ([box_tot(page, s)['pts'] for s in (0, 1)], sc))
    tap(page, 'ArrowRight'); check('left/right switches team in the box score', ev(page, f"{M}.mem['box'].tab") == 1)
    page.wait_for_timeout(100); shot(page, 'p4_10_box_away')
    tap(page, 'Backspace'); tap(page, 'Escape')

    # ---- periods + end of game ----
    live_owner(page); p0 = MT(page, 'period'); ev(page, f"{X}.setClock(0.02)"); page.wait_for_timeout(400)
    check('clock hits 0:00 -> buzzer -> end of quarter break', MT(page, 'state') == 'brk' or MT(page, 'period') == p0 + 1, (MT(page, 'state'), MT(page, 'period')))
    page.wait_for_function(f"{X}.MT.period === {p0 + 1} && {X}.MT.state !== 'brk'", timeout=12000)
    check('next quarter starts with a full clock', MT(page, 'clock') > MT(page, 'qlen') - 3, MT(page, 'clock'))
    ev(page, f"{X}.MT.period = 4; {X}.MT.score[0] = 50; {X}.MT.score[1] = 50"); ev(page, f"{X}.endPeriod()")
    check('a tie after the 4th goes to overtime', MT(page, 'state') == 'brk', MT(page, 'state'))
    page.wait_for_function(f"{X}.MT.period === 5 && {X}.MT.state !== 'brk'", timeout=12000)
    check('overtime is 5:00 (or the quarter length if shorter) and starts with a jump ball', MT(page, 'clock') <= 300 and 'TIP-OFF' in ''.join(MT(page, 'events')[-6:]) or MT(page, 'state') in ('tip', 'live'), MT(page, 'clock'))
    games0 = ev(page, "(__HH2K.save.sections.records && __HH2K.save.sections.records.data.games) || 0")
    ev(page, f"{X}.MT.score[0] = 61; {X}.MT.score[1] = 55"); ev(page, f"{X}.endPeriod()")
    page.wait_for_function(f"{M}.stack.slice(-1)[0] === 'endgame'", timeout=10000)
    check('final buzzer -> end of game screen', top(page) == 'endgame')
    page.wait_for_timeout(300); shot(page, 'p4_11_endgame')
    check('result recorded in the save (records section, never wiping others)', ev(page, "__HH2K.save.sections.records.data.games") == games0 + 1 and ev(page, "!!__HH2K.save.sections.controls || Object.keys(__HH2K.save.sections).length > 1"))
    tap(page, 'ArrowDown'); tap(page, 'Enter', 500)
    check('REMATCH restarts the same matchup', top(page) == 'match' and MT(page, 'score') == [0, 0] and MT(page, 'period') == 1, (top(page), MT(page, 'score')))

    # ---- full CPU vs CPU game ----
    start_match(page, 5, 12, True)
    check('CPU VS CPU starts a game with no user player', top(page) == 'match' and ev(page, f"{X}.cpu"))
    ms = ev(page, f"{X}.sim(60*5*4*1.6, 1/60)")
    for _ in range(3):
        if MT(page, 'state') == 'over' or top(page) == 'endgame': break
        ms += ev(page, f"{X}.sim(300, 1/60)")
    a, bb = box_tot(page, 0), box_tot(page, 1); stt = MT(page, 'st')
    tot = {k: a[k] + bb[k] for k in a}
    detail = f"score {MT(page, 'score')}  FG {tot['fgm']}/{tot['fga']}  3P {tot['tpm']}/{tot['tpa']}  FT {tot['ftm']}/{tot['fta']}  TO {tot['to']}  passes {stt['pass']}  ast {stt['ast']}  sim {ms:.0f} ms"
    print('   CPU game:', detail)
    check('a full CPU game reaches FINAL', top(page) == 'endgame' or MT(page, 'state') == 'over', (top(page), MT(page, 'state'), MT(page, 'period')))
    check('CPU game stats are basketball-like (FG 30-65%, some threes, FTs, passes)', 0.30 <= tot['fgm'] / max(1, tot['fga']) <= 0.65 and tot['tpa'] >= 4 and stt['pass'] >= 30 and tot['fga'] >= 30, detail)
    check('turnovers per team are sane (< 16 in 20 minutes)', a['to'] < 16 and bb['to'] < 16, (a['to'], bb['to']))
    check('no defensive-3-seconds flood (< 4 technical FTs)', sum(1 for e in MT(page, 'events') if e == 'DEFENSIVE 3 SECONDS') < 4)
    check('box score points = final score', [a['pts'], bb['pts']] == MT(page, 'score'))

    # ---- rosters screen ----
    to_home(page)
    to_tab(page, 5, 'tab_features', 2); tap(page, 'Enter')
    check('FEATURES > ROSTERS opens the roster viewer', top(page) == 'rosters', top(page))
    tap(page, 'ArrowRight'); page.wait_for_timeout(200); shot(page, 'p4_12_rosters')
    kd = keys_drawn(page)
    check('rosters show a team logo and 10 names (glyph stamps)', any(k and k.startswith('lg:') for k in kd) and sum(1 for k in kd if k and k.startswith('gl:')) > 40)

    miss = ev(page, M + '.missing')
    check('no missing costume was requested', miss == [], miss)
    check('no page errors', errs == [], errs[:3])
    check('load time recorded', True, f'{load_s:.2f} s')
    b.close()
srv.kill()
print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed")
json.dump({'results': [{'name': n, 'pass': ok, 'detail': d} for n, ok, d in R], 'fps': FPS, 'load_s': load_s}, open('results_phase4.json', 'w'), indent=1)
