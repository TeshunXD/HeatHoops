# HEAT HOOPS 2K - UI QA tool. Visits every screen, saves 640x480 screenshots, runs layout checks on the draw list.
# Usage: python3 test/run_ui.py [--build] [--html PATH]
#   default: test/index.html (packaged first if missing); --build rebuilds + repackages; --html uses another package.
# Output: test/shots/ui_qa_<NN>_<screen>.png, test/results_ui.json, test/ui_qa.md (auto section; a 'Visual review'
# section already in ui_qa.md is kept).
# Navigation uses the engine's test hooks (__HH2K.menu: stack, mem, SCREENS, draw, costumeKey; .match: sel, MT,
# endPeriod) plus key taps through the action map, and skips screens that do not exist in SCREENS, so it survives
# layout changes (home tiles -> hero list, 'options' 3-column screen, ...).
# Checks per screen (draw list [DC,DX,DY,DD] + HUD costume size / rotation centre from the VM):
#   OOB   - a stamp's bounds leave 640x480 (full-screen backdrops, rotated and in-game world stamps excluded)
#   OVL   - two text-label stamps overlap by > 2 px in both axes
#   EDGE  - a text label within 6 px of the screen edge
import json, time, subprocess, sys, os, re
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
os.chdir(HERE)
HTML = os.path.join(HERE, 'index.html')
if '--html' in sys.argv: HTML = os.path.abspath(os.path.join(ROOT, sys.argv[sys.argv.index('--html') + 1])) if not os.path.isabs(sys.argv[sys.argv.index('--html') + 1]) else sys.argv[sys.argv.index('--html') + 1]
if '--build' in sys.argv or not os.path.exists(HTML):
    SB3 = os.path.join(ROOT, 'out', 'Heat_Hoops_2K_Phase4.sb3')
    subprocess.run([sys.executable, os.path.join(ROOT, 'gen', 'build.py'), SB3], check=True)
    subprocess.run(['node', os.path.join(HERE, 'pack.js'), SB3, HTML], check=True)
CHROME = os.environ.get('CHROME_PATH') or next((c for c in ['/opt/pw-browsers/chromium', '/usr/bin/google-chrome'] if os.path.exists(c)), None)
os.makedirs('shots', exist_ok=True)
PORT = 8793
srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--directory', os.path.dirname(HTML)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
URL = f'http://localhost:{PORT}/{os.path.basename(HTML)}'
M = '__HH2K.menu'; X = M + '.match'

# Classification of costume keys (prefix before ':' or the whole key)
GLYPH = re.compile(r'^(gl:.|k:.*|p:.*|[a-z]{1,3}[0-9./\-]|m[0-9.]|sd|hd/)$')   # per-glyph/digit/key-cap stamps: kerned on purpose
# Text labels: known label prefixes, plus any unknown prefix whose payload looks like UPPERCASE text (new screens).
TEXT = {'ar', 'banner', 'big', 'bn', 'cellmsg', 'colh', 'fbc', 'fbt', 'feat', 'hint', 'hl', 'mid', 'mvn', 'per', 'pn', 'pos', 'pr',
        'ps', 'res', 'row', 'rs', 'subm', 'tab', 'tabd', 'tag', 'tag2', 'tc', 'th', 'tl', 'tn', 'ttl', 'ttl2', 'val', 'ver', 'vs'}
SHAPES = {'tile', 'frame', 'dim', 'court', 'ring', 'ball', 'ballsh', 'hoop', 'mstrip', 'panel', 'ul', 'rowbg', 'rowframe', 'srow',
          'srowframe', 'cellframe', 'prow', 'prowframe', 'prof', 'nmbg', 'nmp', 'hplate', 'tmt', 'sb', 'bx', 'stats', 'scr', 'lg', 'pj', 'pl', 'pb', 'ph',
          'p', 'k', 'ma', 'mv', 'stam', 'enb', 'sbt', 'vsl', 'vsr', 'plsh', 'dot', 'arrL', 'arrR', 'fbs'}
DEV = {'ml', 'mstrip'}   # frame meter overlay (F3 / dev): reported once, not per screen
def is_text_key(key, pre):
    if pre in DEV or GLYPH.match(key): return False
    if pre == 'gl': return len(key) > 4
    if pre in TEXT: return True
    if pre in SHAPES: return False
    tail = key.split(':', 1)[1] if ':' in key else ''
    return len(tail) >= 2 and tail.upper() == tail and any(ch.isalpha() for ch in tail)
BACKDROP = {'panel', 'court', 'dim', 'banner', 'hstrip', 'mstrip', 'scr', 'feat', 'stats', 'bx', 'frame', 'hl', 'rowbg', 'nmbg'}

def ev(page, js): return page.evaluate(js)
def top(page): return ev(page, M + '.stack.slice(-1)[0]')
def tap(page, code, wait=150):
    ev(page, f"document.dispatchEvent(new KeyboardEvent('keydown',{{code:'{code}',bubbles:true}}));document.dispatchEvent(new KeyboardEvent('keyup',{{code:'{code}',bubbles:true}}))")
    page.wait_for_timeout(wait)
def press_to(page, code, screen, tries=4):
    for _ in range(tries):
        if top(page) == screen: return True
        tap(page, code, 300)
    return top(page) == screen
def setmem(page, sid, k, v): ev(page, f"({M}.mem['{sid}'] = {M}.mem['{sid}'] || {{}})['{k}'] = {json.dumps(v)}")

SHOTS = []; ISSUES = {}; NOTES = []
def snap(page, name, wait=250):
    page.wait_for_timeout(wait)
    n = len(SHOTS) + 1; fn = f'shots/ui_qa_{n:02d}_{name}.png'
    page.screenshot(path=fn)
    scr = top(page); kind = ev(page, f"({M}.SCREENS['{scr}']||{{}}).kind || ''")
    over_game = ev(page, f"{M}.stack.some(s => ({M}.SCREENS[s]||{{}}).kind === 'game')")
    iss = check_layout(page, 'game' if over_game else kind)
    SHOTS.append({'n': n, 'name': name, 'screen': scr, 'kind': kind, 'png': 'test/' + fn, 'issues': iss})
    print(f'{n:02d} {name:22s} [{scr}] {len(iss)} issues')

def check_layout(page, kind):
    data = ev(page, """(()=>{const m=__HH2K.menu, t=vm.runtime.targets.find(t=>t.sprite&&t.sprite.name==='HUD');
      const cs=t.sprite.costumes, sz=t.size/100, K={};
      for(const k in m.costumeKey) ;
      return {sz, list: m.draw().map(d=>{const c=cs[d[0]-1]; return [c?c.name:'?', d[1], d[2], d[3], c?c.size[0]:0, c?c.size[1]:0, c?c.rotationCenterX/(c.bitmapResolution||1):0, c?c.rotationCenterY/(c.bitmapResolution||1):0];})};})()""")
    sz = data['sz']; boxes = []
    names = [it[0].rsplit('@', 1)[0] for it in data['list']]
    cut = max([i for i, k in enumerate(names) if k == 'dim'] or [-1]) + 1   # overlay screens: only what is drawn over the dim layer
    data['list'] = data['list'][cut:]
    in_game = kind in ('game',)
    for name, x, y, d, w, h, rx, ry in data['list']:
        at = name.rfind('@'); key = name if at < 0 else name[:at]
        pre = key.split(':')[0] if ':' in key else key
        is_text = is_text_key(key, pre)
        l = 320 + x - rx * sz; t = 240 - y - ry * sz; r = l + w * sz; b = t + h * sz
        boxes.append(dict(key=key, pre=pre, text=is_text, rot=abs(d - 90) > 0.5, l=l, t=t, r=r, b=b, w=w * sz, h=h * sz))
    iss = []
    for bx in boxes:
        if bx['pre'] in DEV: continue
        if bx['rot'] or bx['pre'] in BACKDROP or (bx['w'] >= 600 and bx['h'] >= 400): continue
        if in_game and not bx['text']: continue
        if bx['l'] < -1 or bx['t'] < -1 or bx['r'] > 641 or bx['b'] > 481:
            iss.append(f"OOB {bx['key']} bounds ({bx['l']:.0f},{bx['t']:.0f})-({bx['r']:.0f},{bx['b']:.0f})")
        elif bx['text'] and (bx['l'] < 6 or bx['t'] < 6 or bx['r'] > 634 or bx['b'] > 474):
            iss.append(f"EDGE {bx['key']} within 6px of edge ({bx['l']:.0f},{bx['t']:.0f})-({bx['r']:.0f},{bx['b']:.0f})")
    tx = [b for b in boxes if b['text'] and not b['rot']]
    seen = set()
    for i in range(len(tx)):
        for j in range(i + 1, len(tx)):
            a, c = tx[i], tx[j]
            ox = min(a['r'], c['r']) - max(a['l'], c['l']); oy = min(a['b'], c['b']) - max(a['t'], c['t'])
            if ox > 2 and oy > 2:
                if a['key'] == c['key'] and abs(a['l'] - c['l']) < 1 and abs(a['t'] - c['t']) < 1: continue   # same stamp twice (glow pass)
                sig = (a['key'], c['key'])
                if sig in seen: continue
                seen.add(sig); iss.append(f"OVL {a['key']} x {c['key']} by {ox:.0f}x{oy:.0f}px")
    return iss

def has(page, sid): return ev(page, f"!!{M}.SCREENS['{sid}']")
def items(page, sid): return ev(page, f"({M}.SCREENS['{sid}']||{{items:[]}}).items.map(i=>[i.label,i.action||'',i.opt||''])")

def to_home(page):
    for _ in range(14):
        t = top(page)
        if t == 'home': return True
        if t == 'match': tap(page, 'Escape', 300)
        elif t == 'endgame': setmem(page, 'endgame', 'focus', len(items(page, 'endgame')) - 1); tap(page, 'Enter', 300)
        elif t == 'mpause':
            its = items(page, 'mpause'); setmem(page, 'mpause', 'focus', next((i for i, it in enumerate(its) if it[1] == 'leave'), len(its) - 1)); tap(page, 'Enter', 300)
        elif t == 'gpause':
            its = items(page, 'gpause'); setmem(page, 'gpause', 'focus', next((i for i, it in enumerate(its) if it[1] == 'leave'), len(its) - 1)); tap(page, 'Enter', 300)
        elif t == 'court': tap(page, 'Escape', 300)
        else: tap(page, 'Backspace', 200)
    return top(page) == 'home'

def tabs(page): return [it[0] for it in items(page, 'home')]
def to_tab(page, ti, scr, focus):
    n = len(tabs(page))
    for _ in range(4):
        setmem(page, 'home', 'tab', (ti + 1) % n if ti + 1 < n else ti); setmem(page, scr, 'focus', focus)
        if ti + 1 < n: tap(page, 'KeyQ', 250)
        else: tap(page, 'KeyE', 250); tap(page, 'KeyQ', 250)   # last tab: no wrap guaranteed, step right then left
        if ev(page, f"{M}.mem['home'].tab") == ti: return True
    setmem(page, 'home', 'tab', ti); tap(page, 'ArrowDown', 120); setmem(page, scr, 'focus', focus); tap(page, 'ArrowUp', 120); setmem(page, scr, 'focus', focus)
    return ev(page, f"{M}.mem['home'].tab") == ti

def find_action(page, action):
    """Return (tab index, tab screen, item index) of the first home tab item with this action."""
    for ti, tsid in enumerate(tabs(page)):
        for ii, it in enumerate(items(page, tsid)):
            if it[1] == action: return ti, tsid, ii
    return None

def open_action(page, action, want, extra_wait=300):
    to_home(page); loc = find_action(page, action)
    if not loc: NOTES.append(f'no home item with action {action}'); return False
    to_tab(page, *loc); setmem(page, loc[1], 'focus', loc[2])
    ok = press_to(page, 'Enter', want)
    if not ok: NOTES.append(f'could not open {want} via {action} (top={top(page)})')
    page.wait_for_timeout(extra_wait); return ok

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    page = b.new_page(viewport={'width': 640, 'height': 480}); errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL); page.evaluate("localStorage.clear()"); page.reload()
    page.wait_for_function(f'window.__HH2K && {M} && {M}.stack.length', timeout=120000)
    snap(page, 'splash', 100)
    page.wait_for_function(f"{M}.warmMs > 0", timeout=60000)
    press_to(page, 'Enter', 'title'); snap(page, 'title')
    press_to(page, 'Enter', 'profiles'); snap(page, 'profiles')
    press_to(page, 'Enter', 'home')
    # home, every tab
    for ti, tsid in enumerate(tabs(page)):
        to_tab(page, ti, tsid, 0); snap(page, 'home_' + tsid.replace('tab_', ''))
        if len(items(page, tsid)) > 1:
            to_tab(page, ti, tsid, len(items(page, tsid)) - 1); snap(page, 'home_' + tsid.replace('tab_', '') + '_last')
    # every go: target reachable from home that is a menu (list/remap/options/other non-game screens)
    done = set()
    for ti, tsid in enumerate(tabs(page)):
        for ii, it in enumerate(items(page, tsid)):
            a = it[1]
            if not a.startswith('go:'): continue
            tgt = a[3:]
            if tgt in done or tgt in ('court', 'teamsel', 'teamsel_cpu', 'rosters') or not has(page, tgt): continue
            done.add(tgt)
            if open_action(page, a, tgt):
                snap(page, tgt)
                kind = ev(page, f"{M}.SCREENS['{tgt}'].kind")
                if kind == 'remap':
                    tap(page, 'Enter', 200)
                    if ev(page, M + '.rebinding') >= 0:
                        snap(page, tgt + '_listening', 100); page.wait_for_timeout(5400)
                    # controller column
                    tap(page, 'ArrowRight', 150); snap(page, tgt + '_pad'); tap(page, 'ArrowLeft', 150)
                    for _ in range(40): tap(page, 'ArrowDown', 40)
                    page.wait_for_timeout(150); snap(page, tgt + '_bottom')
                    setmem(page, tgt, 'focus', 0); setmem(page, tgt, 'scroll', 0)
    # options screen (new 3-column settings) if not reached above
    if has(page, 'options') and 'options' not in done:
        to_home(page); tap(page, 'Escape', 300)
        if top(page) != 'options':
            to_home(page)
        else: snap(page, 'options')
    # soon
    loc = None
    for ti, tsid in enumerate(tabs(page)):
        for ii, it in enumerate(items(page, tsid)):
            if it[1].startswith('soon:') and not loc: loc = it[1]
    if loc and open_action(page, loc, 'soon'): snap(page, 'soon')
    # system pause (OPTIONS from home)
    to_home(page); tap(page, 'Escape', 300)
    if top(page) in ('pause', 'options'): snap(page, top(page) + '_from_home')
    # practice court + gpause
    for a in ('go:court',):
        if open_action(page, a, 'court', 800):
            snap(page, 'court_practice')
            tap(page, 'Escape', 300)
            if top(page) == 'gpause': snap(page, 'gpause')
    # rosters (both directions)
    if has(page, 'rosters') and open_action(page, 'go:rosters', 'rosters'):
        snap(page, 'rosters'); tap(page, 'ArrowRight', 200); snap(page, 'rosters_next')
    # team select (user + cpu), versus, match, mpause, subs, box both, endgame
    if has(page, 'teamsel_cpu') and open_action(page, 'go:teamsel_cpu', 'teamsel_cpu'): snap(page, 'teamsel_cpu')
    if open_action(page, 'go:teamsel', 'teamsel'):
        snap(page, 'teamsel'); ev(page, f"{X}.sel(2,3,false)"); page.wait_for_timeout(150); snap(page, 'teamsel_picked')
        if press_to(page, 'Enter', 'versus'):
            snap(page, 'versus')
            press_to(page, 'Enter', 'match')
            try: page.wait_for_function(f"{X}.MT.state === 'live'", timeout=15000)
            except Exception: NOTES.append('match did not reach live play in 15 s')
            page.wait_for_timeout(1500); snap(page, 'match_live')
            tap(page, 'Escape', 300)
            if top(page) == 'mpause':
                snap(page, 'mpause')
                for tgt in ('subs', 'box'):
                    its = items(page, 'mpause'); fi = next((i for i, it in enumerate(its) if it[1] == 'go:' + tgt), -1)
                    if fi < 0: continue
                    setmem(page, 'mpause', 'focus', fi)
                    if press_to(page, 'Enter', tgt):
                        snap(page, tgt)
                        if tgt == 'box': tap(page, 'ArrowRight', 200); snap(page, 'box_away')
                        tap(page, 'Backspace', 300)
                        if top(page) != 'mpause': tap(page, 'Escape', 300)
                if top(page) == 'mpause': tap(page, 'Escape', 300)
            ev(page, f"{X}.MT.period = 4; {X}.MT.score[0] = 61; {X}.MT.score[1] = 55"); ev(page, f"{X}.endPeriod()")
            try:
                page.wait_for_function(f"{M}.stack.slice(-1)[0] === 'endgame'", timeout=12000); snap(page, 'endgame', 400)
            except Exception: NOTES.append('endgame not reached')
    missing = ev(page, M + '.missing')
    b.close()
srv.kill()

res = {'shots': SHOTS, 'notes': NOTES, 'page_errors': errs, 'missing_labels': missing,
       'total_issues': sum(len(s['issues']) for s in SHOTS)}
json.dump(res, open('results_ui.json', 'w'), indent=1)
auto = ['# UI QA report', '', f'Generated by `python3 test/run_ui.py` on {time.strftime("%Y-%m-%d %H:%M")}. '
        f'{len(SHOTS)} screens, {res["total_issues"]} automated layout issues. '
        'Checks: OOB (stamp leaves 640x480), OVL (text labels overlap > 2 px), EDGE (text within 6 px of edge).', '']
if NOTES: auto += ['Navigation notes: ' + '; '.join(NOTES), '']
if errs: auto += ['Page errors: ' + '; '.join(errs[:5]), '']
if missing: auto += ['Missing labels: ' + ', '.join(missing), '']
auto += ['## Automated checks', '']
for s in SHOTS:
    auto.append(f"### {s['n']:02d} {s['name']} (screen `{s['screen']}`, kind `{s['kind']}`) - `{s['png']}`")
    auto += [f'- {i}' for i in s['issues']] or ['- no issues']
    auto.append('')
old = open('ui_qa.md').read() if os.path.exists('ui_qa.md') else ''
vis = old[old.index('## Visual review'):] if '## Visual review' in old else '## Visual review\n\n(not yet reviewed)\n'
open('ui_qa.md', 'w').write('\n'.join(auto) + '\n' + vis)
print('wrote results_ui.json, ui_qa.md;', res['total_issues'], 'issues;', 'notes:', NOTES, 'errors:', errs[:3])
