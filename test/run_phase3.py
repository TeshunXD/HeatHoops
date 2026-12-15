# HEAT HOOPS 2K - Phase 3 (shooting, meter, shot types, free throws, dribble moves) tests. Real TurboWarp runtime: packaged HTML in headless Chromium.
# Uses test/index.html from run_tests.py; --build rebuilds + packages first.
import json, time, subprocess, sys, os, math, io
from playwright.sync_api import sync_playwright
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
os.chdir(HERE)
SB3 = os.path.join(ROOT, 'out', 'Heat_Hoops_2K_Phase4.sb3')
if '--build' in sys.argv or not os.path.exists('index.html'):
    subprocess.run([sys.executable, os.path.join(ROOT, 'gen', 'build.py'), SB3], check=True)
    subprocess.run(['node', os.path.join(HERE, 'pack.js'), SB3, os.path.join(HERE, 'index.html')], check=True)
CHROME = os.environ.get('CHROME_PATH') or next((c for c in ['/opt/pw-browsers/chromium', '/usr/bin/google-chrome'] if os.path.exists(c)), None)
os.makedirs('shots', exist_ok=True)
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8769'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
R = []; FPS = {}
def check(name, ok, detail=''):
    R.append((name, bool(ok), str(detail))); print(('PASS ' if ok else 'FAIL ') + name, detail)
PAD = """
window.__pad = {connected:false, id:'Xbox Wireless Controller (STANDARD GAMEPAD)', buttons:Array.from({length:17},()=>({pressed:false,value:0})), axes:[0,0,0,0]};
navigator.getGamepads = () => [window.__pad.connected ? window.__pad : null];
"""
M = '__HH2K.menu'; GM = M + '.game'
def ev(page, js): return page.evaluate(js)
def top(page): return ev(page, M + '.stack.slice(-1)[0]')
def tap(page, code, wait=120):
    ev(page, f"document.dispatchEvent(new KeyboardEvent('keydown',{{code:'{code}',bubbles:true}}));document.dispatchEvent(new KeyboardEvent('keyup',{{code:'{code}',bubbles:true}}))")
    page.wait_for_timeout(wait)
def key(page, code, down):
    ev(page, f"document.dispatchEvent(new KeyboardEvent('{'keydown' if down else 'keyup'}',{{code:'{code}',bubbles:true}}))")
def user(page): return ev(page, f"(()=>{{const u={GM}.user;return {{x:u.x,y:u.y,vx:u.vx,vy:u.vy,sp:Math.hypot(u.vx,u.vy),face:u.face}}}})()")
def place(page, x, y): ev(page, f"{GM}.place({x},{y})"); page.wait_for_timeout(60)
def shot(page, name): page.screenshot(path=f'shots/{name}.png')
def fps_of(page, name, ms=1200):
    page.wait_for_timeout(ms); return ev(page, '({fps:__HH2K.fps, avg:__HH2K.avgMs, worst:__HH2K.worstMs})')
def pixels(page):
    return Image.open(io.BytesIO(page.screenshot())).convert('RGB')
def near_white(img, x, y, r=2):
    best = 0
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            p = img.getpixel((int(round(x)) + dx, int(round(y)) + dy)); best = max(best, min(p))
    return best


def S(page, js): return ev(page, GM + '.' + js)
def clear_defenders(page):
    for i in range(1, 10): ev(page, f"{GM}.moveOther({i}, {-40 + i * 3}, -22)")
def reset_spot(page, x, y, face=0):
    page.wait_for_function(f"!{GM}.act", timeout=4000)
    clear_defenders(page); ev(page, f"{GM}.giveBall()"); place(page, x, y); ev(page, f"{GM}.face({face})"); page.wait_for_timeout(80)
# hold SHOOT and let go when the meter reaches `at` ms (polled inside the page so frame timing is exact enough)
REL = """(at) => new Promise(res => {
  document.dispatchEvent(new KeyboardEvent('keydown',{code:'Space',bubbles:true}));
  const t0 = performance.now();
  const poll = () => { const a = __HH2K.menu.game.act;
    if (a && a.kind === 'shot' && a.t >= at(a)) { document.dispatchEvent(new KeyboardEvent('keyup',{code:'Space',bubbles:true})); res(a.type); return; }
    if (performance.now() - t0 > 3000) { document.dispatchEvent(new KeyboardEvent('keyup',{code:'Space',bubbles:true})); res('timeout'); return; }
    setTimeout(poll, 1); };
  poll(); })"""
def release_at(page, expr):   # expr: JS of a (the act) giving the release time in ms
    return page.evaluate(f"({REL})(a => {expr})")
def wait_ball_settled(page, ms=2500):
    page.wait_for_timeout(ms)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    ctx = b.new_context(viewport={'width': 640, 'height': 480})
    ctx.add_init_script(PAD)
    page = ctx.new_page(); errs = []
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and '404' not in m.text else None)
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto('http://localhost:8769/index.html'); ev(page, "localStorage.clear()"); page.reload()
    page.wait_for_function('window.__HH2K && __HH2K.menu && __HH2K.menu.stack.length', timeout=60000)
    page.wait_for_timeout(300)
    page.wait_for_function(f"{M}.stack.slice(-1)[0] === 'title'", timeout=15000); page.wait_for_timeout(300); shot(page, 'p3_01_title_logo')  # warm-up + 1.8 s splash
    tap(page, 'Enter'); tap(page, 'Enter')
    for _ in range(5): tap(page, 'KeyE')
    tap(page, 'Enter')                                   # open the FEATURES sub-menu (PRACTICE is item 0)
    tap(page, 'Enter', 400)
    check('PRACTICE opens the court', top(page) == 'court')
    ev(page, f"{GM}.setSeed(12345)")

    # ---- data files ----
    sh = S(page, 'SH'); mv = S(page, 'MOV'); scf = S(page, 'SCF')
    check('DATA shots has every shot type', set(sh) == {'jumper', 'pullup', 'stepback', 'fade', 'layup', 'euro', 'reverse', 'floater', 'dunk', 'standdunk', 'oop', 'ft'}, sorted(sh))
    check('DATA moves has every dribble move', set(mv) == {'crossover', 'inout', 'btl', 'btb', 'hesi', 'spin', 'stepback'}, sorted(mv))
    check('DATA players (v3 since Phase 4) carries ratings', ev(page, "__HH2K.DATA.players.version") == '#v3' and S(page, 'RT.three') == 75, ev(page, "__HH2K.DATA.players.version"))
    check('shot rules read from cfg rows', scf['target'] == 0.86 and scf['cov_wide'] == 10, scf)

    # ---- 3-point line = DATA court geometry ----
    hx = 47 - 5.25
    t = [S(page, f'isThree({hx - 24},0)'), S(page, f'isThree({hx - 23.5},0)'), S(page, 'isThree(40,22.5)'), S(page, 'isThree(40,21.5)'), S(page, f'isThree({hx - 16.5},-17.5)')]
    check('3PT rule: arc 23.75 ft, corners 22 ft', t == [True, False, True, False, True], t)

    # ---- coverage from the nearest defender ----
    reset_spot(page, 20, 0)
    c0 = S(page, 'coverage(20,0)')
    ev(page, f"{GM}.moveOther(5, 22, 0)"); c4 = S(page, 'coverage(20,0)')
    ev(page, f"{GM}.moveOther(5, 25, 0)"); c2 = S(page, 'coverage(20,0)')
    ev(page, f"{GM}.moveOther(5, 17.5, 0)"); cb = S(page, 'coverage(20,0)')
    check('coverage: wide open / smothered / lightly contested by distance', (c0, c4, c2) == (0, 4, 2), (c0, c4, c2))
    check('a defender BEHIND the shooter contests less than one in front', cb < 4, cb)
    clear_defenders(page)

    # ---- shot selection (what SHOOT means where you are) ----
    def pick(x, y, vx, vy, ix=0, iy=0, mag=0, sprint=False):
        reset_spot(page, x, y)
        if sprint: key(page, 'ShiftLeft', True); page.wait_for_timeout(100)
        r = ev(page, f"({GM}.setVel({vx},{vy}), {GM}.pickShot({ix},{iy},{mag}))")   # same tick: no friction in between
        if sprint: key(page, 'ShiftLeft', False)
        return r
    sel = {
        'jumper': pick(20, 0, 0, 0), 'pullup': pick(20, 0, 8, 0), 'stepback': pick(14, 0, 0, 0, -1, 0, 1),
        'fade': pick(29, 0, 0, 0, -1, 0, 1), 'layup': pick(35, 0, 12, 0), 'floater': pick(30.5, 0, 12, 0),
        'euro': pick(35, 0, 12, 0, 0, 1, 1), 'reverse': pick(40, 4, 6, -6), 'ft': pick(27, 0, 0, 0), 'standdunk': pick(38, 0, 0, 0, 0, 0, 0, True),
    }
    check('shot selection picks every shot type from position + stick', all(k == v for k, v in sel.items()), sel)
    check('driving + SPRINT near the rim = dunk', pick(34, 0, 12, 0, 1, 0, 1, True) == 'dunk')

    # ---- the meter: EXCELLENT release is a guaranteed make ----
    reset_spot(page, 20, 0)
    page.wait_for_timeout(100)
    tp = release_at(page, 'a.target - 6')
    page.wait_for_timeout(30)
    ls = S(page, 'lastShot')
    check('jumper: release in the green = EXCELLENT', tp == 'jumper' and ls and ls['grade'] == 0 and ls['made'], ls)
    page.wait_for_timeout(150); shot(page, 'p3_02_excellent_feedback')
    check('feedback shows shot type, timing and coverage', all(S(page, 'fb')[k] for k in ['timing', 'cov']), S(page, 'fb'))
    page.wait_for_timeout(1200)
    st = S(page, 'stats')
    check('make counted in practice stats (FG 1/1)', st['fgm'] == 1 and st['fga'] == 1, st)
    keys_ = ev(page, f"{M}.draw().map(d=>{M}.costumeKey(d[0]))")
    check('stats HUD drawn', 'stats:bg' in keys_ and 'hl:FG' in keys_)

    # ---- meter visible while holding (vertical + arc styles) ----
    reset_spot(page, 20, 0)
    key(page, 'Space', True); page.wait_for_timeout(200)
    kv = ev(page, f"{M}.draw().map(d=>{M}.costumeKey(d[0]))"); shot(page, 'p3_03_meter_vertical')
    key(page, 'Space', False); page.wait_for_timeout(1500)
    check('vertical meter drawn while SHOOT is held (fill + green window)', any(k.startswith('mv:f:') for k in kv) and any(k.startswith('mv:z:') for k in kv))
    ev(page, "__HH2K.save.sections.settings.data.meter_style = 1")
    reset_spot(page, 20, 0)
    key(page, 'Space', True); page.wait_for_timeout(250)
    ka = ev(page, f"{M}.draw().map(d=>{M}.costumeKey(d[0]))"); shot(page, 'p3_04_meter_arc')
    key(page, 'Space', False); page.wait_for_timeout(1500)
    check('arc meter style draws the arc meter', any(k.startswith('ma:f:') for k in ka))
    ev(page, "__HH2K.save.sections.settings.data.meter_style = 0")

    # ---- timing grades ----
    reset_spot(page, 20, 0)
    release_at(page, 'a.target - 290'); page.wait_for_timeout(30)
    ls = S(page, 'lastShot')
    check('releasing far too soon = VERY EARLY', ls['grade'] == 3 and ls['early'], {k: ls[k] for k in ['grade', 'early', 'err', 'window']})
    page.wait_for_timeout(2200)
    reset_spot(page, 20, 0)
    release_at(page, 'a.target + a.window_dummy || a.target + 90'); page.wait_for_timeout(30)
    ls = S(page, 'lastShot')
    check('releasing a bit late = GOOD or SLIGHTLY LATE (not green)', ls['grade'] in (1, 2) and not ls['early'], {k: ls[k] for k in ['grade', 'err', 'window']})
    page.wait_for_timeout(2200)

    # ---- pump fake ----
    reset_spot(page, 20, 0); st0 = S(page, 'stats')
    tap(page, 'Space', 60)
    a = S(page, 'act')
    page.wait_for_timeout(400)
    check('a quick tap of SHOOT is a pump fake (no shot)', a and a['kind'] == 'pump' and S(page, 'stats')['fga'] == st0['fga'] and S(page, 'ballState') == 'held', a)

    # ---- contested: smaller green window ----
    reset_spot(page, 20, 0); ev(page, f"{GM}.moveOther(5, 22, 0)")
    release_at(page, 'a.target'); page.wait_for_timeout(30)
    lc = S(page, 'lastShot')
    check('heavily contested shot has a smaller green window than open', lc['cov'] >= 3 and lc['window'] < ls['window'] * 0.6, (lc['window'], ls['window']))
    page.wait_for_timeout(2200)

    # ---- three-pointer ----
    reset_spot(page, 16, 0); st0 = S(page, 'stats')
    release_at(page, 'a.target - 4'); page.wait_for_timeout(1600)
    st = S(page, 'stats'); l3 = S(page, 'lastShot')
    check('green 3 from 25.75 ft counts 3PT made', l3['three'] and l3['made'] and st['tpm'] == st0['tpm'] + 1 and st['tpa'] == st0['tpa'] + 1, (l3, st))
    page.wait_for_timeout(1000)

    # ---- free throw ----
    ev(page, f"{GM}.startFreeThrow()"); clear_defenders(page); page.wait_for_timeout(150)
    shot(page, 'p3_05_ft_spot')
    tp = release_at(page, 'a.target - 5'); page.wait_for_timeout(30)
    lf = S(page, 'lastShot')
    check('free throw: own slower meter, never contested', tp == 'ft' and sh['ft']['meter_ms'] > sh['jumper']['meter_ms'] and lf['cov'] == 0 and lf['made'], lf)
    page.wait_for_timeout(1700)
    st = S(page, 'stats')
    check('FT counted (FT 1/1) and not as a field goal', st['ftm'] == 1 and st['fta'] == 1, st)

    # ---- layup (drive) ----
    reset_spot(page, 30, 0); key(page, 'KeyD', True); page.wait_for_function(f"{GM}.user.x > 34", timeout=3000)
    tap(page, 'Space', 30); key(page, 'KeyD', False)
    page.wait_for_timeout(700); shot(page, 'p3_06_layup')
    ll = S(page, 'lastShot')
    check('driving + tap SHOOT inside 9 ft = layup, auto-timed GOOD', ll['type'] in ('layup', 'euro', 'reverse') and ll['grade'] == 1, (ll['type'], ll['grade']))
    page.wait_for_timeout(1800)

    # ---- dunk ----
    reset_spot(page, 24, 0); key(page, 'ShiftLeft', True); key(page, 'KeyD', True)
    page.wait_for_function(f"{GM}.user.x > 33.5", timeout=4000)
    tap(page, 'Space', 30)
    a = S(page, 'act'); page.wait_for_timeout(200); shot(page, 'p3_07_dunk')
    key(page, 'ShiftLeft', False); key(page, 'KeyD', False)
    page.wait_for_timeout(900)
    ld = S(page, 'lastShot')
    check('sprint drive + SHOOT = dunk (leaps to the rim)', a and a['kind'] == 'dunk' and ld['type'] == 'dunk', (a, ld and ld['type']))
    page.wait_for_timeout(1500)

    # ---- alley-oop (self lob off the drive, SHOOT on the catch) ----
    reset_spot(page, 16, 0); key(page, 'ShiftLeft', True); key(page, 'KeyD', True)
    page.wait_for_function(f"{GM}.user.x > 22", timeout=4000)
    tap(page, 'KeyV', 30)
    lob = S(page, 'ballState')
    ok = page.evaluate("""() => new Promise(res => { const t0 = performance.now(); const poll = () => { const u = __HH2K.menu.game.user;
        if (Math.hypot(u.x - 40.75, u.y) < 6) { document.dispatchEvent(new KeyboardEvent('keydown',{code:'Space',bubbles:true})); setTimeout(()=>{document.dispatchEvent(new KeyboardEvent('keyup',{code:'Space',bubbles:true})); res(true);}, 40); return; }
        if (performance.now() - t0 > 2500) { res(false); return; } setTimeout(poll, 2); }; poll(); })""")
    key(page, 'ShiftLeft', False); key(page, 'KeyD', False)
    page.wait_for_timeout(1000)
    lo = S(page, 'lastShot')
    check('LOB on the drive throws it up; SHOOT near the rim = alley-oop', lob == 'flight' and ok and lo['type'] == 'oop', (lob, ok, lo and lo['type']))
    page.wait_for_timeout(1500)

    # ---- rebound: a loose ball is picked up by running into it ----
    reset_spot(page, 20, 0)
    release_at(page, 'a.target - 290'); page.wait_for_timeout(2600)
    bs = S(page, 'ballState'); bx = ev(page, GM + '.ball.x'); by = ev(page, GM + '.ball.y')
    place(page, bx, by); page.wait_for_timeout(200)
    check('after a miss the ball is loose; running into it picks it up', bs == 'loose' and S(page, 'ballState') == 'held', bs)

    # ---- dribble moves (right stick / arrows, relative to facing) ----
    def flick(code, wait=600):
        tap(page, code, 40); m = S(page, 'lastMove'); page.wait_for_timeout(wait); return m
    reset_spot(page, 10, 0, 0); h0 = S(page, 'handSide')
    m1 = flick('ArrowUp'); h1 = S(page, 'handSide')
    check('side flick away from the ball hand = CROSSOVER, ball changes hands', m1 == 'crossover' and h1 == -h0, (m1, h0, h1))
    m2 = flick('ArrowUp'); check('standing flick to the ball side = BETWEEN THE LEGS', m2 == 'btl', m2)
    m3 = flick('ArrowRight'); check('forward flick = HESITATION', m3 == 'hesi', m3)
    m4 = flick('ArrowLeft'); check('back flick standing = STEP-BACK', m4 == 'stepback', m4)
    key(page, 'KeyD', True); page.wait_for_timeout(500)
    m5 = flick('ArrowLeft', 500); check('back flick on the move = BEHIND THE BACK', m5 == 'btb', m5)
    key(page, 'ShiftLeft', True); page.wait_for_timeout(300)
    m6 = flick('ArrowRight', 650); check('forward flick while sprinting = SPIN', m6 == 'spin', m6)
    key(page, 'ShiftLeft', False)
    hs = S(page, 'handSide'); m7 = flick('ArrowDown' if hs == 1 else 'ArrowUp', 400)
    check('on the move, flick to the ball side = IN-AND-OUT', m7 == 'inout', (hs, m7))
    key(page, 'KeyD', False); page.wait_for_timeout(400)
    reset_spot(page, 10, 0, 0)
    tap(page, 'ArrowUp', 240); c1 = S(page, 'combo'); tap(page, 'ArrowUp', 160); c2 = S(page, 'combo')
    page.wait_for_timeout(120); shot(page, 'p3_08_move_combo')
    check('moves chain into combos', c2 == c1 + 1, (c1, c2))
    page.wait_for_timeout(600)
    # step-back into a shot = step-back jumper
    reset_spot(page, 16, 0, 0); tap(page, 'ArrowLeft', 150)
    tp = release_at(page, 'a.target - 5'); check('step-back dribble then SHOOT = step-back jumper', tp == 'stepback', tp)
    page.wait_for_timeout(2200)
    # better handle = quicker move (DATA players rating drives it)

    # ---- art + same-frame + costs ----
    check('no missing costumes', ev(page, M + '.missing.length === undefined ? ' + M + '.missing.size === 0 : ' + M + '.missing.length === 0'), ev(page, f"[...{M}.missing]"))
    reset_spot(page, 20, 0)
    key(page, 'ShiftLeft', True); key(page, 'KeyD', True); page.wait_for_timeout(300)
    ev(page, M + '.resetDrawWorst()')
    tap(page, 'ArrowUp', 40); key(page, 'Space', True)
    FPS['shot meter + move + camera'] = fps_of(page, 'shoot', 300)
    key(page, 'Space', False); key(page, 'ShiftLeft', False); key(page, 'KeyD', False)
    page.wait_for_timeout(1200)
    FPS['ball in flight + feedback'] = fps_of(page, 'flight', 900)
    dw = ev(page, M + '.drawWorstAll')
    bench = ev(page, GM + '.costBench()')
    check('game update (incl. shooting) < 50 us per frame', bench < 50, f'{bench:.2f} us per call (1000-call benchmark)')
    check('redraw worst < 4 ms while shooting', dw < 4, f'{dw:.2f} ms')
    for k, v in FPS.items():
        check(f'60 FPS: {k} (headless)', 57 <= v['fps'] <= 65 and v['worst'] < 34, v)
    check('no page errors', not errs, '; '.join(errs[:3]))
    b.close()
srv.terminate()
json.dump({'results': R, 'fps': FPS}, open('results_phase3.json', 'w'), indent=1)
print(sum(1 for r in R if r[1]), '/', len(R), 'passed')
