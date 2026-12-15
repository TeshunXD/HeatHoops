# HEAT HOOPS 2K - UI restyle: 2K26-style "Options / Features" screen (menu kind 'cols', id 'options').
# Runs on test/index.html (--build rebuilds + packages first). Writes test/results_ui_options.json + test/shots/ui_opts_*.png.
import json, time, subprocess, sys, os
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
os.chdir(HERE)
if '--build' in sys.argv or not os.path.exists('index.html'):
    SB3 = os.path.join(ROOT, 'out', 'Heat_Hoops_2K_Phase4.sb3')
    subprocess.run([sys.executable, os.path.join(ROOT, 'gen', 'build.py'), SB3], check=True)
    subprocess.run(['node', os.path.join(HERE, 'pack.js'), SB3, os.path.join(HERE, 'index.html')], check=True)
CHROME = os.environ.get('CHROME_PATH') or next((c for c in ['/opt/pw-browsers/chromium', '/usr/bin/google-chrome'] if os.path.exists(c)), None)
os.makedirs('shots', exist_ok=True)
PORT = 8771
srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
R = []
def check(name, ok, detail=''):
    R.append((name, bool(ok), str(detail))); print(('PASS ' if ok else 'FAIL ') + name, detail)
M = '__HH2K.menu'
def top(page): return page.evaluate(M + '.stack.slice(-1)[0]')
def mem(page, k): return page.evaluate(f"({M}.mem['options']||{{}})['{k}']")
def tap(page, code, wait=120):
    f0 = page.evaluate(f"""(()=>{{const f={M}.frameId;
        document.dispatchEvent(new KeyboardEvent('keydown',{{code:'{code}',bubbles:true}}));
        document.dispatchEvent(new KeyboardEvent('keyup',{{code:'{code}',bubbles:true}})); return f;}})()""")
    # Headless Chrome sometimes runs no VM frame for 100-400 ms (rAF keeps going): also wait until a VM frame has run
    # after the press, so the check reads the frame that handled it (see run_phase1.py after_frame).
    page.wait_for_timeout(wait); page.wait_for_function(f"{M}.frameId > {f0}", timeout=10000)
    return f0, page.evaluate(M + '.lastActFrame'), page.evaluate(M + '.actDrawnFrame')
def keys(page): return page.evaluate(f"{M}.draw().map(d=>{M}.costumeKey(d[0]))")
def shot(page, name): page.screenshot(path=f'shots/{name}.png')
try:
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        page = b.new_context(viewport={'width': 640, 'height': 480}).new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(f'http://localhost:{PORT}/index.html'); page.evaluate("localStorage.clear()"); page.reload()
        page.wait_for_function('window.__HH2K && __HH2K.menu && __HH2K.menu.stack.length', timeout=60000)
        page.wait_for_timeout(300)
        page.wait_for_function(M + ".stack.slice(-1)[0]=='title'", timeout=60000); page.wait_for_timeout(200)   # warm-up + 1.8 s splash
        tap(page, 'Enter', 200); tap(page, 'Enter', 200)    # title -> profiles -> home
        check('reached Home', top(page) == 'home', top(page))
        page.evaluate(f"{M}.mem['home'].tab=6"); tap(page, 'KeyQ'); tap(page, 'KeyE')
        f0, fa, fd = tap(page, 'Enter')
        check('SETTINGS tab confirm opens Options / Features', top(page) == 'options', top(page))
        check('opens on the same frame as the press (drawn that frame)', fa == fd and fa >= f0, (f0, fa, fd))
        check('backdrop 7 (cols art)', page.evaluate(M + '.backdrop') == 7)
        k = keys(page)
        # build.py bakes the 3 column heads and 11 items into one costume per selected item (load time: costume count)
        check('3 column heads + 11 items: one baked stamp', [x for x in k if x and x.startswith('cols:')] == ['cols:s:Controls'], [x for x in k if x and x.startswith('cols:')])
        check('one selected (yellow) item: Controls', [x for x in k if x and x.startswith('cols:s:')] == ['cols:s:Controls'])
        page.wait_for_timeout(150); shot(page, 'ui_opts_01_options')
        for _ in range(6): tap(page, 'ArrowDown', 60)
        check('down clamps at the last row of the column', mem(page, 'focus') == 4)
        tap(page, 'ArrowRight')
        check('right -> ROSTER column, row clamped', mem(page, 'col') == 1 and mem(page, 'focus') == 1, (mem(page, 'col'), mem(page, 'focus')))
        page.wait_for_timeout(150); shot(page, 'ui_opts_02_roster')
        tap(page, 'ArrowUp'); tap(page, 'ArrowRight'); tap(page, 'ArrowDown'); tap(page, 'ArrowDown')
        check('FEATURES column, row 2', mem(page, 'col') == 2 and mem(page, 'focus') == 2)
        tap(page, 'ArrowRight'); check('right at the last column stays', mem(page, 'col') == 2)
        page.wait_for_timeout(150); shot(page, 'ui_opts_03_features')
        check('selected item is Badges', [x for x in keys(page) if x and x.startswith('cols:s:')] == ['cols:s:Badges'])
        tap(page, 'Enter'); check('Badges -> Coming soon', top(page) == 'soon')
        tap(page, 'Backspace'); check('back returns to Options / Features', top(page) == 'options')
        tap(page, 'ArrowUp'); tap(page, 'ArrowUp'); tap(page, 'Enter')
        check('Practice -> court', top(page) == 'court'); page.wait_for_timeout(300)
        tap(page, 'Escape', 200); check('practice pause opens', top(page) == 'gpause', top(page))
        page.evaluate("__HH2K.menu.mem['gpause'] && (__HH2K.menu.mem['gpause'].focus=3)"); tap(page, 'Enter', 300)   # QUIT PRACTICE ('leave' pops to Home)
        check('quit practice lands on Home', top(page) == 'home', top(page))
        page.evaluate("__HH2K.menu.mem['options'].col=1; __HH2K.menu.mem['options'].focus=0")
        tap(page, 'Enter', 200); tap(page, 'Enter', 200)
        check('View Rosters -> rosters', top(page) == 'rosters', top(page)); tap(page, 'Backspace')
        tap(page, 'ArrowLeft'); tap(page, 'ArrowDown'); tap(page, 'Enter')
        check('Options col: Gameplay -> set_gameplay', top(page) == 'set_gameplay', top(page))
        tap(page, 'Backspace'); tap(page, 'Backspace')
        check('back from Options / Features -> Home', top(page) == 'home', top(page))
        check('no missing labels', page.evaluate(M + '.missing') == [], page.evaluate(M + '.missing'))
        check('no page errors', not errs, errs[:3])
        b.close()
finally:
    srv.terminate()
json.dump([{'name': n, 'ok': o, 'detail': d} for n, o, d in R], open('results_ui_options.json', 'w'), indent=1)
print(f'{sum(o for _, o, _ in R)}/{len(R)} passed')
