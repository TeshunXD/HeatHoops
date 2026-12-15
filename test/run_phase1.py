# HEAT HOOPS 2K - Phase 1 (menu shell) tests. Real TurboWarp runtime: packaged HTML in headless Chromium.
# Run after run_tests.py (which builds + packages test/index.html), or alone: it packages if index.html is missing.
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
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8766'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
URL = 'http://localhost:8766/index.html'
R = []; FPS = {}
def check(name, ok, detail=''):
    R.append((name, bool(ok), str(detail))); print(('PASS ' if ok else 'FAIL ') + name, detail)
PAD = """
window.__pad = {connected:false, id:'Xbox Wireless Controller (STANDARD GAMEPAD)', buttons:Array.from({length:17},()=>({pressed:false,value:0})), axes:[0,0,0,0]};
navigator.getGamepads = () => [window.__pad.connected ? window.__pad : null];
"""
M = '__HH2K.menu'
def top(page): return page.evaluate(M + '.stack.slice(-1)[0]')
def stack(page): return page.evaluate(M + '.stack')
def mem(page, sid, k='focus'): return page.evaluate(f"({M}.mem['{sid}']||{{}})['{k}']")
def after_frame(page, f0):
    """Wait until the VM has run a frame after frame f0. Headless Chrome sometimes runs no VM frame (setInterval task)
    for 100-400 ms while rAF keeps going (measured on idle Home, both before and after the UI restyle, with every
    VM step < 4 ms), so a fixed wall-clock wait can read the screen before the frame that handles the press ran."""
    page.wait_for_function(f"{M}.frameId > {f0}", timeout=10000)
def tap(page, code, wait=120):
    """keydown + keyup inside one task (a tap shorter than a frame). Returns (frame at press, frame the screen changed, frame it was drawn)."""
    f0 = page.evaluate(f"""(()=>{{const f={M}.frameId;
        document.dispatchEvent(new KeyboardEvent('keydown',{{code:'{code}',bubbles:true}}));
        document.dispatchEvent(new KeyboardEvent('keyup',{{code:'{code}',bubbles:true}})); return f;}})()""")
    page.wait_for_timeout(wait); after_frame(page, f0)
    return f0, page.evaluate(M + '.lastActFrame'), page.evaluate(M + '.actDrawnFrame')
def pad_tap(page, btn, wait=120):
    # Gamepads are polled once per VM frame (no events): hold the button until a frame has sampled it.
    f = page.evaluate(f"__pad.connected=true; __pad.buttons[{btn}].pressed=true; __pad.buttons[{btn}].value=1; {M}.frameId")
    page.wait_for_timeout(60); after_frame(page, f)
    f = page.evaluate(f"__pad.buttons[{btn}].pressed=false; __pad.buttons[{btn}].value=0; {M}.frameId")
    page.wait_for_timeout(wait); after_frame(page, f)
def keys_on_screen(page): return page.evaluate(f"{M}.draw().map(d=>{M}.costumeKey(d[0]))")
def fps_of(page, name, ms=1200):
    page.wait_for_timeout(ms)
    f = page.evaluate('({fps:__HH2K.fps, avg:__HH2K.avgMs, worst:__HH2K.worstMs})'); FPS[name] = f; return f
def shot(page, name): page.screenshot(path=f'shots/{name}.png')
def canvas_xy(page, sx, sy):
    r = page.evaluate("(()=>{const b=document.querySelector('canvas').getBoundingClientRect();return [b.left,b.top,b.width,b.height]})()")
    return r[0] + (sx + 320) * r[2] / 640, r[1] + (240 - sy) * r[3] / 480

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'])
    ctx = b.new_context(viewport={'width': 640, 'height': 480})
    ctx.add_init_script(PAD)
    page = ctx.new_page(); errs = []
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and '404' not in m.text else None)
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL); page.evaluate("localStorage.clear()"); page.reload()
    page.wait_for_function('window.__HH2K && __HH2K.menu && __HH2K.menu.stack.length', timeout=60000)
    page.wait_for_timeout(300)

    # ---- splash -> title ----
    page.wait_for_function(f'!{M}.warmingUp && {M}.backdrop == 2', timeout=60000)  # after the boot warm-up: 1.2-1.5 s headless, up to ~10 s when the first frames stall
    check('boots into the Jockstar Games splash', top(page) == 'splash' and page.evaluate(M + '.backdrop') == 2)
    shot(page, '01_splash')
    page.wait_for_function(f"{M}.stack[0]==='title'", timeout=4000)
    check('splash advances to Press Start by itself (< 2 s)', top(page) == 'title')
    page.wait_for_timeout(200); shot(page, '02_title')
    FPS['title'] = fps_of(page, 'title')

    # ---- press start: same-frame response ----
    f0, fa, fd = tap(page, 'Enter')
    check('Enter on Press Start opens profile select', top(page) == 'profiles', stack(page))
    check('same-frame: press handled on the first VM frame after the key, and drawn in that frame', fa == f0 + 1 and fd == fa, f'pressed before frame {f0 + 1}, handled {fa}, drawn {fd}')
    shot(page, '03_profiles')
    FPS['profiles'] = fps_of(page, 'profiles')
    tap(page, 'ArrowRight'); check('profile focus moves right', mem(page, 'profiles') == 1)
    tap(page, 'ArrowLeft'); tap(page, 'ArrowLeft'); check('profile focus wraps left', mem(page, 'profiles') == 2)
    tap(page, 'ArrowRight')
    f0, fa, fd = tap(page, 'Enter')
    check('select PROFILE 1 -> Home', top(page) == 'home' and fa == f0 + 1 and fd == fa, f'{stack(page)} frames {f0 + 1}/{fa}/{fd}')
    prof = page.evaluate("__HH2K.save.sections.profiles.data")
    stored = page.evaluate("localStorage.getItem('HeatHoops2K-Save')")
    check('profile created in the shared save and written', prof.get('active') == 1 and bool(prof.get('p1')) and '\\"active\\":1' in stored, prof)
    page.wait_for_timeout(200); shot(page, '04_home_playnow')

    # ---- tabs + grid ----
    t0 = mem(page, 'home', 'tab'); fE = tap(page, 'KeyE'); check('E / RB -> next tab', mem(page, 'home', 'tab') == 1, f"{t0} -> {mem(page, 'home', 'tab')} frames {fE} now {page.evaluate(M + '.frameId')} tab {mem(page, 'home', 'tab')}")
    page.wait_for_timeout(200); shot(page, '05_home_mycareer')
    tap(page, 'KeyQ'); tap(page, 'KeyQ'); check('Q / LB wraps to the last tab (SETTINGS)', mem(page, 'home', 'tab') == 6)
    tap(page, 'KeyE')
    check('back on PLAY NOW', mem(page, 'home', 'tab') == 0)
    # 2K26 home: confirm on a tab opens its sub-menu (vertical list on a coloured panel)
    f0, fa, fd = tap(page, 'Enter')
    check('Enter on a tab opens its sub-menu, same frame', top(page) == 'tab_play' and fa == f0 + 1 and fd == fa, f'{stack(page)} frames {f0 + 1}/{fa}/{fd}')
    tap(page, 'ArrowDown'); check('down moves to the next item', mem(page, 'tab_play') == 1)
    tap(page, 'ArrowDown'); tap(page, 'ArrowDown'); check('down again moves on', mem(page, 'tab_play') == 3, mem(page, 'tab_play'))
    tap(page, 'ArrowDown'); tap(page, 'ArrowDown'); tap(page, 'ArrowDown')
    check('down past the last item wraps to the first', mem(page, 'tab_play') == 0, mem(page, 'tab_play'))
    tap(page, 'ArrowUp'); check('up from the first item wraps to the last', mem(page, 'tab_play') == 5, mem(page, 'tab_play'))
    page.evaluate(f"{M}.mem['tab_play'].focus=0"); tap(page, 'ArrowDown'); tap(page, 'ArrowUp')
    # hold repeat: 300 ms then every 90 ms
    page.evaluate(f"{M}.mem['tab_play'].focus=0")
    page.evaluate("window.__mv=0; window.__lf=__HH2K.menu.mem['tab_play'].focus; (function l(){const f=__HH2K.menu.mem['tab_play'].focus; if(f!==window.__lf){window.__mv++;window.__lf=f;} if(!window.__stopmv) requestAnimationFrame(l);})()")
    page.keyboard.down('ArrowDown'); t = time.time(); page.wait_for_timeout(1000); page.keyboard.up('ArrowDown'); held_ms = (time.time() - t) * 1000
    page.wait_for_timeout(100); mv = page.evaluate('window.__stopmv=true; window.__mv')
    expect = 1 + int((held_ms - 300) // 90)
    check('holding a direction repeats after 300 ms, then every 90 ms', abs(mv - expect) <= 1, f'{mv} moves in {held_ms:.0f} ms (expected about {expect})')
    page.evaluate(f"{M}.mem['tab_play'].focus=0"); tap(page, 'ArrowDown')
    FPS['hub'] = fps_of(page, 'hub')

    # ---- coming soon + back + remembered selection ----
    tap(page, 'Enter')
    check('a placeholder tile opens Coming Soon', top(page) == 'soon' and page.evaluate(M + '.top.label') == 'BLACKTOP', page.evaluate(M + '.top'))
    page.wait_for_timeout(100); shot(page, '06_coming_soon')
    FPS['soon'] = fps_of(page, 'soon')
    f0, fa, fd = tap(page, 'Backspace')
    check('Backspace goes back to the sub-menu, same frame', top(page) == 'tab_play' and fa == f0 + 1 and fd == fa, f'frames {f0 + 1}/{fa}/{fd}')
    check('the sub-menu remembers the selected item', mem(page, 'tab_play') == 1)
    f0, fa, fd = tap(page, 'Backspace')
    check('Backspace in the sub-menu returns Home on the same tab, same frame', top(page) == 'home' and mem(page, 'home', 'tab') == 0 and fa == f0 + 1 and fd == fa, f'frames {f0 + 1}/{fa}/{fd}')
    FPS['home'] = fps_of(page, 'home')
    tap(page, 'KeyE'); tap(page, 'KeyE'); tap(page, 'Backspace'); tap(page, 'Enter')
    check('Home remembers the tab after leaving to profiles and back', top(page) == 'home' and mem(page, 'home', 'tab') == 2, (stack(page), mem(page, 'home', 'tab')))
    tap(page, 'KeyQ'); tap(page, 'KeyQ')

    # ---- pause / options ----
    tap(page, 'Escape'); check('Esc opens the Options menu over Home', top(page) == 'pause')
    page.wait_for_timeout(150); shot(page, '07_pause')
    FPS['pause'] = fps_of(page, 'pause')
    tap(page, 'Backspace'); check('Backspace closes Options', top(page) == 'home')
    tap(page, 'Escape'); tap(page, 'Escape'); check('Esc closes Options too', top(page) == 'home')

    # ---- settings lists ----
    tap(page, 'KeyQ'); check('SETTINGS tab', mem(page, 'home', 'tab') == 6)
    page.wait_for_timeout(150); shot(page, '08_home_settings')
    # SETTINGS tab -> 2K26 Options / Features screen ('options', kind 'cols'); its OPTIONS column holds the lists
    tap(page, 'Enter'); check('SETTINGS opens Options / Features', top(page) == 'options')
    tap(page, 'ArrowDown'); tap(page, 'Enter')
    check('GAMEPLAY settings opens', top(page) == 'set_gameplay')
    before = page.evaluate(f"{M}.optIndex('difficulty')")
    tap(page, 'ArrowRight')
    after = page.evaluate(f"{M}.optIndex('difficulty')")
    check('right changes DIFFICULTY and saves it', after == before + 1 and page.evaluate("__HH2K.save.sections.settings.data.difficulty") == after, f'{before} -> {after}')
    tap(page, 'ArrowDown'); tap(page, 'ArrowLeft')
    check('left changes QUARTER LENGTH', page.evaluate(f"{M}.optIndex('quarter')") == 0)
    page.wait_for_timeout(150); shot(page, '09_settings_gameplay')
    FPS['list'] = fps_of(page, 'list')
    tap(page, 'Backspace'); tap(page, 'ArrowDown'); tap(page, 'ArrowDown'); tap(page, 'Enter')
    check('AUDIO settings opens', top(page) == 'set_audio')
    for _ in range(3): tap(page, 'ArrowLeft')
    check('volume slider steps down by 10', page.evaluate(f"{M}.optIndex('vol_master')") == 5)
    shot(page, '10_settings_audio')
    tap(page, 'Backspace'); tap(page, 'ArrowDown'); tap(page, 'Enter')
    check('ACCESSIBILITY settings opens', top(page) == 'set_access')
    tap(page, 'Enter'); check('REDUCED MOTION toggles on', page.evaluate(f"{M}.optIndex('reduced_motion')") == 1)
    tap(page, 'Backspace'); tap(page, 'Backspace')
    page.evaluate(f"{M}.mem['home'].tab=0"); tap(page, 'Enter'); tap(page, 'ArrowDown')
    hb = lambda: [d[1:3] for d in page.evaluate(M + '.draw()') if page.evaluate(f"{M}.costumeKey({d[0]})") == 'hbar']
    fr0 = hb(); page.wait_for_timeout(500); fr1 = hb()
    check('reduced motion: the focus marker jumps straight to the item (no slide)', fr0 and fr0 == fr1, (fr0, fr1))
    tap(page, 'Backspace'); page.evaluate(f"{M}.mem['home'].tab=6"); tap(page, 'Enter')
    page.evaluate(f"{M}.mem['options'].focus=4; {M}.mem['options'].col=0"); tap(page, 'Enter'); tap(page, 'Enter'); tap(page, 'Backspace'); tap(page, 'Backspace')
    check('reduced motion back off', page.evaluate(f"{M}.optIndex('reduced_motion')") == 0)

    # ---- control remap ----
    tap(page, 'Enter')
    page.evaluate(f"{M}.mem['options'].focus=0; {M}.mem['options'].col=0"); tap(page, 'Enter', 200)
    tap(page, 'Enter'); check('CONTROLS (remap) opens', top(page) == 'set_controls')
    page.wait_for_timeout(150); shot(page, '11_controls')
    FPS['remap'] = fps_of(page, 'remap')
    for _ in range(5): tap(page, 'ArrowDown')
    check('focus on SHOOT row', mem(page, 'set_controls') == 5)
    tap(page, 'Enter'); check('Enter starts listening for a key', page.evaluate(M + '.rebinding') == 5)
    page.wait_for_timeout(50); shot(page, '12_controls_listening')
    tap(page, 'KeyJ')
    check('next key becomes the SHOOT key', page.evaluate("__HH2K.binding(5)")[0] == 'KeyJ' and page.evaluate(M + '.rebinding') == -1, page.evaluate("__HH2K.binding(5)"))
    check('the bound key does not also trigger the menu', top(page) == 'set_controls' and mem(page, 'set_controls') == 5)
    tap(page, 'ArrowRight'); check('right moves to the CONTROLLER column', mem(page, 'set_controls', 'col') == 1)
    tap(page, 'Enter'); pad_tap(page, 3)
    check('controller column: next button (Y) becomes SHOOT', 'B3' in page.evaluate("__HH2K.binding(5)") and page.evaluate("__HH2K.binding(5)")[0] == 'KeyJ', page.evaluate("__HH2K.binding(5)"))
    tap(page, 'ArrowLeft'); page.evaluate("__pad.connected=false"); page.wait_for_timeout(50)
    tap(page, 'Enter'); page.wait_for_timeout(5400)
    check('listening cancels after 5 s with no input, binding kept', page.evaluate(M + '.rebinding') == -1 and page.evaluate("__HH2K.binding(5)")[0] == 'KeyJ')
    for _ in range(25): tap(page, 'ArrowDown', 30)
    page.wait_for_timeout(100)
    check('list scrolls to the RESET row', mem(page, 'set_controls') == 25 and mem(page, 'set_controls', 'scroll') == 17, (mem(page, 'set_controls'), mem(page, 'set_controls', 'scroll')))
    shot(page, '13_controls_scrolled')
    tap(page, 'Enter'); check('RESET ALL restores defaults', page.evaluate("__HH2K.binding(5)") == ['Space', 'B2'])
    page.evaluate(f"{M}.mem['set_controls'].focus=0; {M}.mem['set_controls'].scroll=0")

    # ---- Backspace always goes back, every level, down to the title ----
    trail = [top(page)]
    for _ in range(7):
        tap(page, 'Backspace'); trail.append(top(page))
    check('Backspace walks back every level: Controls -> Options -> Home -> Profiles -> Title', trail[:5] == ['set_controls', 'options', 'home', 'profiles', 'title'], trail)
    check('Backspace on the title (root) stays on the title', trail[-1] == 'title' and stack(page) == ['title'])

    # ---- controller only ----
    page.evaluate(f"{M}.mem['home'].tab=0; {M}.mem['tab_play'].focus=0")
    page.evaluate("__pad.connected=true"); pad_tap(page, 0)
    check('controller A on Press Start', top(page) == 'profiles')
    pad_tap(page, 0); check('controller A picks a profile', top(page) == 'home')
    page.wait_for_timeout(100)
    ks = keys_on_screen(page)
    check('hint bar switches to controller buttons', 'p:0' in ks and 'p:1' in ks and 'k:Enter' not in ks, [k for k in ks if k.startswith(('p:', 'k:'))])
    shot(page, '14_home_controller')
    pad_tap(page, 5); check('RB -> next tab', mem(page, 'home', 'tab') == 1)
    pad_tap(page, 4)
    pad_tap(page, 0); check('A opens the tab sub-menu', top(page) == 'tab_play', top(page))
    pad_tap(page, 13); check('d-pad down moves focus', mem(page, 'tab_play') == 1, mem(page, 'tab_play'))
    f = page.evaluate(f"__pad.axes[1]=1; {M}.frameId"); page.wait_for_timeout(60); after_frame(page, f)
    f = page.evaluate(f"__pad.axes[1]=0; {M}.frameId"); page.wait_for_timeout(100); after_frame(page, f)
    check('left stick down moves focus', mem(page, 'tab_play') == 2, mem(page, 'tab_play'))
    pad_tap(page, 9); check('Start opens Options', top(page) == 'pause')
    pad_tap(page, 1); check('B closes Options', top(page) == 'tab_play')
    pad_tap(page, 0); check('A opens an item (CPU VS CPU -> team select)', top(page) == 'teamsel_cpu', top(page))
    pad_tap(page, 1); check('B goes back', top(page) == 'tab_play')
    pad_tap(page, 1); check('B again returns Home', top(page) == 'home')
    tap(page, 'KeyE'); tap(page, 'KeyQ')
    ks = keys_on_screen(page)
    check('hint bar switches back to keyboard keys', 'k:Enter' in ks and 'p:0' not in ks)
    page.evaluate("__pad.connected=false")

    # ---- mouse ----
    page.evaluate(f"{M}.mem['tab_play'].focus=0"); tap(page, 'KeyE'); tap(page, 'KeyQ')
    x, y = canvas_xy(page, -200, 0)                            # the hero block (title / pill)
    page.mouse.click(x, y); page.wait_for_timeout(120)
    check('mouse click on the hero opens the sub-menu', top(page) == 'tab_play', top(page))
    x, y = canvas_xy(page, -250, 126 - 30)                     # item 1 (BLACKTOP)
    page.mouse.move(x, y); page.wait_for_timeout(120)
    check('mouse hover moves the focus', mem(page, 'tab_play') == 1, mem(page, 'tab_play'))
    page.mouse.click(x, y); page.wait_for_timeout(120)
    check('mouse click opens the tile', top(page) == 'soon' and page.evaluate(M + '.top.label') == 'BLACKTOP')
    bx = [d for d in page.evaluate(M + '.draw()') if page.evaluate(f"{M}.costumeKey({d[0]})") == 'hint:BACK'][0][1]
    x, y = canvas_xy(page, bx + 10, -222); page.mouse.click(x, y); page.wait_for_timeout(120)
    check('clicking the BACK hint goes back', top(page) == 'tab_play')
    tap(page, 'Backspace')

    # ---- costs ----
    check('redraw (stamping) worst case across every screen visited < 4 ms', page.evaluate(M + '.drawWorstAll') < 4, f"{page.evaluate(M + '.drawWorstAll'):.2f} ms worst; one-time warm-up under the splash {page.evaluate(M + '.warmMs'):.0f} ms")
    page.wait_for_timeout(300)
    cost = page.evaluate(M + '.menuUpdateCost()')
    check('menu update cost < 20 us per frame', cost < 20, f'{cost:.2f} us per call')
    rc = page.evaluate(M + '.renderCost()')
    check('draw-list build < 0.3 ms', rc < 0.3, f'{rc * 1000:.1f} us for {page.evaluate(M + ".drawCount")} stamps')
    page.wait_for_timeout(1500)

    # ---- frame rate on every screen ----
    for k, v in FPS.items():
        check(f'60 FPS on {k} (headless)', 57 <= v['fps'] <= 65 and v['worst'] < 34, v)

    # ---- persistence ----
    page.reload(); page.wait_for_function('window.__HH2K && __HH2K.menu && __HH2K.menu.stack.length', timeout=60000); page.wait_for_timeout(300)
    check('settings survive a reload', page.evaluate(f"{M}.optIndex('difficulty')") == after and page.evaluate(f"{M}.optIndex('vol_master')") == 5)
    check('profile survives a reload', page.evaluate("__HH2K.save.sections.profiles.data.active") == 1)
    tap(page, 'Enter'); page.wait_for_timeout(100); tap(page, 'Enter'); page.wait_for_timeout(100)
    ks = keys_on_screen(page)
    check('profile 1 shows CONTINUE + LAST USED after reload', 'subm:CONTINUE' in ks and 'subm:LAST USED' in ks)
    shot(page, '15_profiles_after_reload')
    check('every label the engine asked for was pre-rendered (no missing costumes)', page.evaluate(M + '.missing') == [], page.evaluate(M + '.missing'))
    check('no page errors', not errs, '; '.join(errs[:3]))
    b.close()
srv.terminate()
json.dump({'results': R, 'fps': FPS}, open('results_phase1.json', 'w'), indent=1)
print(sum(1 for r in R if r[1]), '/', len(R), 'passed')
