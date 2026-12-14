# HEAT HOOPS 2K - Phase 2 (court + movement) tests. Real TurboWarp runtime: packaged HTML in headless Chromium.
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
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8768'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    ctx = b.new_context(viewport={'width': 640, 'height': 480})
    ctx.add_init_script(PAD)
    page = ctx.new_page(); errs = []
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and '404' not in m.text else None)
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto('http://localhost:8768/index.html'); ev(page, "localStorage.clear()"); page.reload()
    page.wait_for_function('window.__HH2K && __HH2K.menu && __HH2K.menu.stack.length', timeout=20000)
    page.wait_for_timeout(300)

    # ---- get to the court the way a player does: Press Start > profile > FEATURES > PRACTICE ----
    tap(page, 'Enter'); tap(page, 'Enter'); tap(page, 'Enter')
    for _ in range(5): tap(page, 'KeyE')
    check('FEATURES tab, PRACTICE tile focused', ev(page, f"{M}.mem.home.tab") == 5 and ev(page, f"({M}.mem.tab_features||{{focus:0}}).focus") == 0)
    tap(page, 'Enter')                                   # open the FEATURES sub-menu (PRACTICE is item 0)
    tap(page, 'Enter', 400)
    check('PRACTICE opens the court', top(page) == 'court', ev(page, M + '.stack'))
    keys = ev(page, f"{M}.draw().map(d=>{M}.costumeKey(d[0]))")
    check('court drawn as ONE stamp, first in the list', keys[0] == 'court' and keys.count('court') == 1, keys[:3])
    np_ = sum(1 for k in keys if k.startswith('pl:'))
    check('10 players + ball on court', len(ev(page, GM + '.P')) == 10 and 'ball' in keys and np_ >= 8, f'{np_} players on screen')
    check('no missing art', ev(page, M + '.missing') == [], ev(page, M + '.missing'))
    shot(page, 'p2_01_court_start')
    FPS['court idle (10 players)'] = fps_of(page, 'idle')

    # ---- one geometry file: the engine's numbers ARE the DATA court rows, and the art draws them ----
    data = ev(page, "Object.fromEntries(Object.entries(__HH2K.DATA.court.rows).map(([k,v])=>[k,v.value]))")
    ct = ev(page, GM + '.CT')
    same = all(abs(float(data[k]) - ct[k]) < 1e-9 for k in data if not k.startswith('spot_'))
    check('engine geometry == DATA court rows', same and ct['hoopX'] == 47 - 5.25, f"hoopX {ct['hoopX']}, 3pt {ct['three_arc_ft']}")
    ev(page, f"{GM}.lockCam(0,0)"); place(page, -20, -15); page.wait_for_timeout(200)
    img = pixels(page)
    c_top = near_white(img, 320, 240 - 6 * 10)                     # centre circle top: (0, +6 ft)
    hc = 47 - 5.25; a = math.radians(150); px, py = hc + 23.75 * math.cos(a), 23.75 * math.sin(a)
    ev(page, f"{GM}.lockCam(150,0)"); page.wait_for_timeout(200); img2 = pixels(page)
    arc = near_white(img2, 320 + px * 10 - 150, 240 - py * 10)        # 3pt arc point at 150 deg from the rim
    wood = near_white(img2, 320 + (px - 1.5) * 10 - 150, 240 - py * 10, 0)
    ftl = near_white(img2, 320 + (47 - 19) * 10 - 150, 240 - 3 * 10)  # FT line at 19 ft from the baseline
    check('pixels: centre circle, 3pt arc and FT line are drawn exactly where the rules put them', c_top > 225 and arc > 225 and ftl > 225 and wood < 200,
          f'line brightness {c_top}/{arc}/{ftl}, floor 1.5 ft inside the arc {wood}')
    shot(page, 'p2_02_right_basket')
    ev(page, f"{GM}.lockCam(-310,0)"); page.wait_for_timeout(200); shot(page, 'p2_03_left_basket')
    check('only on-screen players are stamped', ev(page, GM + '.drawn') < 10, f"{ev(page, GM + '.drawn')} of 10 drawn with the camera on the far end")
    ev(page, f"{GM}.lockCam(0,170)"); page.wait_for_timeout(200); shot(page, 'p2_04_sideline_apron')
    ev(page, f"{GM}.lockCam(null)")
    check('fixed 1:1 scale: the renderer sprite stays at 100% (art is never scaled)', ev(page, M + ".hudSize()") == 100)

    # ---- y-sorted renderer ----
    place(page, 30, 0); page.wait_for_timeout(150)
    ys = ev(page, f"""(()=>{{const d={M}.draw(), out=[]; const P={GM}.P, ppf=10, cy={GM}.cam[1]; for(const e of d){{const k={M}.costumeKey(e[0]); if(k.startsWith('pl:')) out.push(e[2]);}} return out}})()""")
    check('players stamped far-to-near (sorted by y, top of screen first)', all(ys[i] >= ys[i + 1] for i in range(len(ys) - 1)), ys)

    # ---- movement ----
    place(page, 0, -10); page.wait_for_timeout(150)
    # same frame: keydown is dispatched right after a VM frame; the very next frame must already move
    r = ev(page, f"""new Promise(res=>{{requestAnimationFrame(()=>{{const f={M}.frameId; document.dispatchEvent(new KeyboardEvent('keydown',{{code:'KeyD',bubbles:true}}));
        requestAnimationFrame(()=>res([f,{M}.frameId,{GM}.user.vx]));}});}})""")
    check('movement answers on the first frame after the key', r[1] == r[0] + 1 and r[2] > 0, f'frame {r[0]}->{r[1]}, vx {r[2]:.2f} ft/s')
    page.wait_for_timeout(100); s1 = user(page)['sp']
    page.wait_for_timeout(1000); s2 = user(page)['sp']
    walk, sprint, bm = 10.5, 17.5, 0.92
    check('momentum: speed builds up (not instant)', 2 < s1 < 0.85 * walk * bm, f'{s1:.1f} ft/s after ~0.12 s')
    check('walk top speed (with ball) reached', abs(s2 - walk * bm) < 0.3, f'{s2:.2f} ft/s (expect {walk * bm:.2f})')
    key(page, 'KeyD', False); key(page, 'KeyA', True); page.wait_for_timeout(70); u = user(page)
    check('momentum: reversing slows through zero first', u['vx'] > 0, f"vx {u['vx']:.2f} ft/s 70 ms after reversing")
    page.wait_for_timeout(700); u = user(page); key(page, 'KeyA', False)
    check('...then runs the other way at walk speed', u['vx'] < -0.95 * walk * bm, f"vx {u['vx']:.2f}")
    page.wait_for_timeout(500)
    check('stops when the stick is released (decel)', user(page)['sp'] < 0.1)
    place(page, -40, 0); ev(page, f"{GM}.setStamina(100)")
    key(page, 'ShiftLeft', True); key(page, 'KeyD', True); page.wait_for_timeout(1500)
    u = user(page); st = ev(page, GM + '.stamina'); spr = ev(page, GM + '.sprinting')
    check('sprint top speed', abs(u['sp'] - sprint * bm) < 0.4 and spr, f"{u['sp']:.2f} ft/s (expect {sprint * bm:.2f})")
    check('sprinting drains stamina', 78 < st < 90, f'{st:.1f} after ~1.5 s')
    shot(page, 'p2_05_sprint_stamina')
    FPS['court sprinting'] = fps_of(page, 'sprint', 700)
    key(page, 'ShiftLeft', False); key(page, 'KeyD', False)
    s0 = ev(page, GM + '.stamina'); page.wait_for_timeout(500); s05 = ev(page, GM + '.stamina'); page.wait_for_timeout(1200); s17 = ev(page, GM + '.stamina')
    check('stamina waits 0.8 s, then refills', abs(s05 - s0) < 0.5 and s17 > s05 + 3, f'{s0:.1f} -> {s05:.1f} (0.5 s) -> {s17:.1f} (1.7 s)')
    place(page, -40, -10); ev(page, f"{GM}.setStamina(4)")
    key(page, 'ShiftLeft', True); key(page, 'KeyD', True); page.wait_for_timeout(1200)
    u = user(page); g = ev(page, GM + '.gassed')
    check('empty stamina = gassed: no sprint, walk speed only', g and abs(u['sp'] - walk * bm) < 0.4, f"gassed {g}, {u['sp']:.2f} ft/s")
    key(page, 'ShiftLeft', False); key(page, 'KeyD', False)
    ev(page, f"{GM}.setStamina(29)"); page.wait_for_timeout(1200)
    check('gassed clears once stamina is back to 30', not ev(page, GM + '.gassed'), ev(page, GM + '.stamina'))
    ev(page, f"{GM}.setStamina(100)")

    # ---- bounds / out of bounds ----
    place(page, 44, -10); key(page, 'KeyD', True); page.wait_for_timeout(1200); u = user(page); key(page, 'KeyD', False)
    check('players can step onto the apron but stop before the seats', abs(u['x'] - (47 + 8 - 1.4)) < 0.05, f"x {u['x']:.2f} (limit {47 + 8 - 1.4})")
    check('past the baseline = OUT OF BOUNDS (rule + banner)', ev(page, GM + '.oob') and 'banner:OUT OF BOUNDS' in ev(page, f"{M}.draw().map(d=>{M}.costumeKey(d[0]))"))
    shot(page, 'p2_06_out_of_bounds')
    place(page, 46.0, -10); page.wait_for_timeout(100)
    check('inside the line = in bounds', not ev(page, GM + '.oob'))

    # ---- bodies ----
    a1 = ev(page, f"(()=>{{const p={GM}.P[5];return [p.x,p.y]}})()")
    place(page, a1[0] - 6, a1[1]); key(page, 'KeyD', True)
    mind = 99
    for _ in range(15):
        page.wait_for_timeout(60); u = user(page); mind = min(mind, math.hypot(u['x'] - a1[0], u['y'] - a1[1]))
    key(page, 'KeyD', False)
    check('players cannot run through each other', mind > 2 * 1.4 - 0.05, f'closest {mind:.2f} ft (bodies {2 * 1.4} ft)')

    # ---- dribble ----
    place(page, 0, -12); page.wait_for_timeout(200)
    zs = []
    for _ in range(40): zs.append(ev(page, GM + '.ball.z')); page.wait_for_timeout(25)
    check('ball dribbles between the floor and the hand', min(zs) < 0.4 and max(zs) > 2.6, f'z {min(zs):.2f}..{max(zs):.2f} ft')
    ph0 = ev(page, GM + '.ball.phase'); page.wait_for_timeout(1000); idle_hz = ev(page, GM + '.ball.phase') - ph0
    key(page, 'ShiftLeft', True); key(page, 'KeyD', True); page.wait_for_timeout(600)
    ph0 = ev(page, GM + '.ball.phase'); page.wait_for_timeout(1000); run_hz = ev(page, GM + '.ball.phase') - ph0
    key(page, 'ShiftLeft', False); key(page, 'KeyD', False)
    check('dribble is faster when sprinting', abs(idle_hz - 1.7) < 0.2 and run_hz > idle_hz + 0.6, f'{idle_hz:.2f} -> {run_hz:.2f} bounces/s')
    u = user(page); bx, by = ev(page, f"[{GM}.ball.x,{GM}.ball.y]")
    check('ball stays at the dribble hand', 1.0 < math.hypot(bx - u['x'], by - u['y']) < 2.0)

    # ---- camera ----
    place(page, -30, 0); page.wait_for_timeout(1500); c0 = ev(page, GM + '.cam')
    check('camera follows the player with a lead toward the basket', -300 + 40 < c0[0] < -300 + 100, f'cam x {c0[0]:.0f} px for player at {-300} px')
    place(page, 50, 33); page.wait_for_timeout(2500); c1 = ev(page, GM + '.cam')
    check('camera stops at the arena edge', abs(c1[0] - (63 * 10 - 320)) < 1 and abs(c1[1] - (41 * 10 - 240)) < 1, c1)
    # DRIVE preset: centred on the player
    ev(page, f"__HH2K.save.sections.settings.data.camera=2"); place(page, 0, 0); page.wait_for_timeout(1500); c2 = ev(page, GM + '.cam')
    check('DRIVE camera preset centres on the player (presets never zoom)', abs(c2[0]) < 3 and abs(c2[1]) < 3, c2)
    ev(page, f"__HH2K.save.sections.settings.data.camera=0")

    # ---- controller: analog stick ----
    place(page, -40, -12)
    ev(page, "__pad.connected=true; __pad.axes[0]=0.625"); page.wait_for_timeout(900); u = user(page)
    exp = walk * bm * (0.625 - 0.25) / 0.75
    check('half stick tilt = half speed (analog)', abs(u['sp'] - exp) < 0.4, f"{u['sp']:.2f} ft/s (expect {exp:.2f})")
    ev(page, "__pad.axes[0]=1; __pad.buttons[7].pressed=true; __pad.buttons[7].value=1"); page.wait_for_timeout(1200); u = user(page)
    check('full stick + RT = sprint', abs(u['sp'] - sprint * bm) < 0.5, f"{u['sp']:.2f}")
    ev(page, "__pad.axes[0]=0; __pad.buttons[7].pressed=false; __pad.buttons[7].value=0"); page.wait_for_timeout(300)
    ks = ev(page, f"{M}.draw().map(d=>{M}.costumeKey(d[0]))")
    check('in-game hints show controller buttons (one L-STICK chip)', ks.count('p:ls') == 1 and 'p:7' in ks and 'p:9' in ks, [k for k in ks if k.startswith(('p:', 'k:'))])
    ev(page, "__pad.connected=false"); tap(page, 'KeyW', 300)

    # ---- pause ----
    tap(page, 'Escape'); check('Esc pauses the game', top(page) == 'gpause')
    ux = user(page)['x']; page.wait_for_timeout(300)
    check('the game is frozen while paused', user(page)['x'] == ux)
    page.wait_for_timeout(100); shot(page, 'p2_07_pause')
    tap(page, 'Backspace'); check('Backspace resumes', top(page) == 'court')
    tap(page, 'Escape'); tap(page, 'ArrowDown'); tap(page, 'ArrowDown'); tap(page, 'Enter')
    check('PAUSED > CAMERA opens the camera setting', top(page) == 'set_camera')
    tap(page, 'Backspace'); tap(page, 'Backspace'); check('back to the game', top(page) == 'court')

    # ---- costs + frame rate ----
    key(page, 'ShiftLeft', True); key(page, 'KeyD', True); key(page, 'KeyW', True)
    page.wait_for_timeout(500)
    ev(page, M + '.resetDrawWorst()')
    FPS['court sprint + camera moving'] = fps_of(page, 'move', 1500)
    dw = ev(page, M + '.drawWorstAll')
    key(page, 'ShiftLeft', False); key(page, 'KeyD', False); key(page, 'KeyW', False)
    bench = ev(page, GM + '.costBench()')   # 1000 calls; ms total = us per call
    check('game update cost < 50 us per frame', bench < 50, f'{bench:.2f} us per call (1000-call benchmark; the browser timer is too coarse for one call)')
    check('redraw (all stamps) worst < 4 ms while playing', dw < 4, f'{dw:.2f} ms, {ev(page, M + ".drawCount")} stamps')
    for k, v in FPS.items():
        check(f'60 FPS: {k} (headless)', 57 <= v['fps'] <= 65 and v['worst'] < 34, v)

    tap(page, 'Escape'); ev(page, f"{M}.mem.gpause.focus=3"); tap(page, 'ArrowDown'); tap(page, 'ArrowUp'); tap(page, 'Enter')
    check('QUIT PRACTICE returns to Home', top(page) == 'home', ev(page, M + '.stack'))
    tap(page, 'Enter'); tap(page, 'Enter', 400)                   # FEATURES sub-menu > PRACTICE
    u = user(page)
    check('re-entering starts fresh at the PG spot', abs(u['x'] - 16) < 0.01 and abs(u['y']) < 0.01 and ev(page, GM + '.stamina') == 100)
    check('no page errors', not errs, '; '.join(errs[:3]))
    b.close()
srv.terminate()
json.dump({'results': R, 'fps': FPS}, open('results_phase2.json', 'w'), indent=1)
print(sum(1 for r in R if r[1]), '/', len(R), 'passed')
