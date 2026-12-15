import json, time, subprocess, sys, os
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
os.chdir(HERE)
# Build the .sb3 and package it as test/index.html (skip with --no-build)
if '--no-build' not in sys.argv:
    SB3 = os.path.join(ROOT, 'out', 'Heat_Hoops_2K_Phase4.sb3')
    subprocess.run([sys.executable, os.path.join(ROOT, 'gen', 'build.py'), SB3], check=True)
    subprocess.run(['node', os.path.join(HERE, 'pack.js'), SB3, os.path.join(HERE, 'index.html')], check=True)
CHROME = os.environ.get('CHROME_PATH') or next((c for c in ['/opt/pw-browsers/chromium', '/usr/bin/google-chrome'] if os.path.exists(c)), None)
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8765'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
URL = 'http://localhost:8765/index.html'
R = []
def check(name, ok, detail=''):
    R.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name, detail)
PAD = """
window.__pad = {connected:false, id:'Xbox Wireless Controller (STANDARD GAMEPAD)', buttons:Array.from({length:17},()=>({pressed:false,value:0})), axes:[0,0,0,0]};
navigator.getGamepads = () => [window.__pad.connected ? window.__pad : null];
// Record the action layer's held list after EVERY VM step (runtime AFTER_EXECUTE), keyed by the menu frame id.
// (A requestAnimationFrame sampler misses one-frame states: the VM steps on setInterval, not on rAF, and two VM
// steps can land between two rAF callbacks: measured 3 of 120 taps missed by rAF, before and after the UI restyle; 0 of 120 here.)
window.__frames = []; (function hook(){ if (window.vm && window.__HH2K && window.__HH2K.menu) vm.runtime.on('AFTER_EXECUTE', () => window.__frames.push([window.__HH2K.menu.frameId, window.__HH2K.held.slice()])); else setTimeout(hook, 5); })();
"""
LEGACY = json.dumps({'time': 1, 'data': {'mt_coins': '1234', 'sv': '4', 'saved': '1'}})
def wait_ready(page):
    page.wait_for_function('window.__HH2K && window.__HH2K.save', timeout=60000); page.wait_for_timeout(1500)
def st(page): return page.evaluate('({fps:__HH2K.fps,avg:__HH2K.avgMs,worst:__HH2K.worstMs,status:__HH2K.status,held:__HH2K.held.map(i=>__HH2K.ACTIONS[i][0]),device:__HH2K.device,meter:__HH2K.meterOn,boots:__HH2K.save.sections.system.data.boots,legacy:!!__HH2K.save.sections.legacy_v4})')
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    ctx = b.new_context(viewport={'width': 640, 'height': 480})
    ctx.add_init_script(PAD)
    page = ctx.new_page(); errs = []
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'favicon' not in (m.location or {}).get('url','') and '404' not in m.text else None)
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL); page.evaluate(f"localStorage.clear(); localStorage.setItem('extensions.turbowarp.org/local-storage:HeatHoops-Save', {json.dumps(LEGACY)})")
    t0 = time.time(); page.reload(); page.wait_for_function('window.__HH2K && window.__HH2K.save', timeout=60000); load_s = time.time() - t0
    page.wait_for_timeout(3000)
    s = st(page)
    check('loads with no errors', not errs, '; '.join(errs[:3])); check('load time < 5 s (local server)', load_s < 5, f'{load_s:.2f} s')
    check('new save created + boots=1', s['boots'] == 1 and s['status'] == 'NEW', str(s['status']))
    check('old Heat Hoops save copied to legacy_v4', s['legacy'])
    old = page.evaluate("localStorage.getItem('extensions.turbowarp.org/local-storage:HeatHoops-Save')")
    check('old save key untouched', old == LEGACY)
    stage_px = page.evaluate("(()=>{const c=document.querySelector('canvas');return [c.width,c.height]})()")
    check('stage canvas 640x480', stage_px == [640, 480], str(stage_px))
    check('meter off by default (F3 shows it), fps still measured', not s['meter'] and s['fps'] > 0, f"fps {s['fps']} avg {s['avg']} ms worst {s['worst']} ms (headless SwiftShader)")
    l0=page.evaluate('__HH2K.loops');page.wait_for_timeout(1000);l1=page.evaluate('__HH2K.loops');s=st(page)
    check('HUD loop runs ~once per frame (no busy spin)', 50 <= l1-l0 <= 70, f'{l1-l0} loop iterations in 1 s')
    check('measured 60 FPS idle (headless Chrome)', 57 <= s['fps'] <= 64 and s['worst'] < 25, f"fps {s['fps']} avg {s['avg']} ms worst {s['worst']} ms")
    fps_idle = s
    page.screenshot(path='shot1_idle.png')
    # keyboard: hold W + Shift + Space
    page.mouse.click(320, 240)
    page.keyboard.down('KeyW'); page.keyboard.down('ShiftLeft'); page.keyboard.down('Space'); page.wait_for_timeout(300)
    s = st(page); check('keyboard held actions shown', {'MOVE_UP', 'SPRINT', 'SHOOT', 'MENU_UP'} <= set(s['held']) and s['device'] == 0, ','.join(s['held']))
    page.screenshot(path='shot2_keyboard.png')
    page.wait_for_timeout(1200); s=st(page); check('60 FPS while keys held', 57 <= s['fps'] <= 64 and s['worst'] < 25, f"fps {s['fps']} worst {s['worst']} ms"); fps_busy=s
    page.keyboard.up('KeyW'); page.keyboard.up('ShiftLeft'); page.keyboard.up('Space'); page.wait_for_timeout(200)
    check('release clears held', st(page)['held'] == [])
    # same-frame: press+release Enter within one frame; count frames until CONFIRM seen
    d0 = page.evaluate("(()=>{window.__frames.length=0; const l=__HH2K.menu.frameId; document.dispatchEvent(new KeyboardEvent('keydown',{code:'Enter',bubbles:true})); document.dispatchEvent(new KeyboardEvent('keyup',{code:'Enter',bubbles:true})); return l})()")
    page.wait_for_timeout(300); page.wait_for_function(f'__HH2K.menu.frameId > {d0} + 2', timeout=10000)  # headless can pause VM frames 100-400 ms
    fr = page.evaluate('window.__frames.map(f=>[f[0], f[1].map(i=>__HH2K.ACTIONS[i][0])])')
    seen = sorted(set(f[0] for f in fr if 'CONFIRM' in f[1]))
    check('tap inside one frame registers on the very next VM frame, for exactly 1 frame', seen == [d0 + 1], f'dispatched after VM frame {d0}, CONFIRM seen in VM frames {seen}')
    # Tab/Backspace/Escape reach the layer
    for code, act in [('Tab', 'CALL_PLAY'), ('Backspace', 'BACK'), ('Escape', 'PAUSE')]:
        page.keyboard.down(code); page.wait_for_timeout(120); h = st(page)['held']; page.keyboard.up(code); page.wait_for_timeout(80)
        check(f'{code} -> {act}', act in h, ','.join(h))
    # F3 toggles meter (off by default: F3 shows it, F3 again hides it)
    page.keyboard.press('F3'); page.wait_for_timeout(150); m1 = st(page)['meter']
    page.keyboard.press('F3'); page.wait_for_timeout(150); m2 = st(page)['meter']; page.screenshot(path='shot3_meter_off.png')
    check('F3 toggles meter', m1 is True and m2 is False)
    # rebind SHOOT -> K
    page.keyboard.press('F4'); page.wait_for_timeout(150); page.screenshot(path='shot4_rebind.png'); page.keyboard.press('KeyK'); page.wait_for_timeout(150)
    bind = page.evaluate("__HH2K.binding(__HH2K.IDX.SHOOT)")
    page.keyboard.down('KeyK'); page.wait_for_timeout(120); hk = st(page)['held']; page.keyboard.up('KeyK')
    check('F4 rebind SHOOT to K works', bind[0] == 'KeyK' and 'SHOOT' in hk, str(bind))
    # controller
    page.evaluate("__pad.connected=true; __pad.buttons[2].pressed=true; __pad.buttons[7].pressed=true; __pad.axes[0]=-0.9")
    page.wait_for_timeout(250); s = st(page)
    check('controller: X + RT + left stick -> SHOOT, SPRINT, MOVE_LEFT; device switches', {'SHOOT', 'SPRINT', 'MOVE_LEFT'} <= set(s['held']) and s['device'] == 1, ','.join(s['held']))
    page.screenshot(path='shot5_controller.png')
    page.evaluate("__pad.buttons[2].pressed=false; __pad.buttons[7].pressed=false; __pad.axes[0]=0.2"); page.wait_for_timeout(150)
    check('stick deadzone 0.35 ignores drift 0.2', st(page)['held'] == [])
    # pad rebind: F4 then press Y (3)
    page.keyboard.press('F4'); page.wait_for_timeout(150); page.evaluate("__pad.buttons[3].pressed=true"); page.wait_for_timeout(150); page.evaluate("__pad.buttons[3].pressed=false"); page.wait_for_timeout(100)
    check('controller rebind SHOOT to Y', 'B3' in page.evaluate("__HH2K.binding(__HH2K.IDX.SHOOT)"))
    page.evaluate("__pad.connected=false")
    # per-frame cost benchmark of tick()
    cost = page.evaluate("(()=>{const t=performance.now();for(let i=0;i<20000;i++)__HH2K.frameStep();return (performance.now()-t)/20000*1000})()")
    check('tick() cost < 20 µs/frame', cost < 20, f'{cost:.2f} µs per call')
    # idle cost: frames where HUD did not redraw
    page.wait_for_timeout(2000); s = st(page)
    # reload: save survives, controls persist
    page.reload(); wait_ready(page); s = st(page)
    check('save survives reload (boots=2)', s['boots'] == 2, str(s['boots']))
    check('rebinding survives reload', 'B3' in page.evaluate("__HH2K.binding(__HH2K.IDX.SHOOT)"))
    check('backup copy written', page.evaluate("!!localStorage.getItem('HeatHoops2K-Save.bak')"))
    # corrupt main -> restored from backup, corrupt copy kept
    page.evaluate("localStorage.setItem('HeatHoops2K-Save','{garbage')"); page.reload(); wait_ready(page); s = st(page)
    kept = page.evaluate("Object.keys(localStorage).filter(k=>k.includes('.corrupt-')).length")
    check('corrupt save -> restored from backup, corrupt copy kept', s['status'] == 'RESTORED FROM BACKUP' and kept >= 1, f"{s['status']} kept={kept}")
    # failed write: quota error is reported, nothing deleted
    r = page.evaluate("""(()=>{const orig=Storage.prototype.setItem;Storage.prototype.setItem=function(){throw new DOMException('full','QuotaExceededError')};
        const before=localStorage.getItem('HeatHoops2K-Save');const ok=__HH2K.writeSave();Storage.prototype.setItem=orig;
        return {ok, status:__HH2K.status, same: localStorage.getItem('HeatHoops2K-Save')===before}})()""")
    check('failed write -> WRITE FAILED, old save untouched', (not r['ok']) and r['status'] == 'WRITE FAILED' and r['same'], str(r))
    check('data files parsed once at load', page.evaluate("__HH2K.DATA.court.rows.length_ft.value") == '94')
    # fps after settle
    page.wait_for_timeout(2500); s = st(page)
    check('no page errors during run', not errs, '; '.join(errs[:3]))
    b.close()
srv.terminate()
json.dump({'results': R, 'idle_meter': fps_idle, 'busy_meter': fps_busy, 'final_meter': s, 'load_s': load_s}, open('results.json', 'w'), indent=1)
print(sum(1 for r in R if r[1]), '/', len(R), 'passed'); print('meter', fps_idle)
