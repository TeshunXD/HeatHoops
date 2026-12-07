# HEAT HOOPS 2K - Phase 0 project generator. Builds a NEW project (old .sb3 used only as reference).
import json, hashlib, zipfile, os, sys, itertools
OUT = sys.argv[1] if len(sys.argv) > 1 else 'Heat_Hoops_2K_Phase0.sb3'
HERE = os.path.dirname(os.path.abspath(__file__))
EXT_SRC = open(os.path.join(HERE, '..', 'ext', 'hh2k_core.js')).read()
import base64
EXT_URL = 'data:application/javascript;base64,' + base64.b64encode(EXT_SRC.encode()).decode()
ACTIONS = ['MOVE_UP','MOVE_DOWN','MOVE_LEFT','MOVE_RIGHT','SPRINT','SHOOT','PASS','LOB','BOUNCE','DRIB_UP','DRIB_DOWN',
           'DRIB_LEFT','DRIB_RIGHT','POST_UP','CALL_PLAY','ICON_PASS','PAUSE','MENU_UP','MENU_DOWN','MENU_LEFT','MENU_RIGHT',
           'CONFIRM','BACK','TAB_LEFT','TAB_RIGHT']
LABEL = {'MOVE_UP':'MOVE UP  ·  W / L-STICK','MOVE_DOWN':'MOVE DOWN  ·  S / L-STICK','MOVE_LEFT':'MOVE LEFT  ·  A / L-STICK',
 'MOVE_RIGHT':'MOVE RIGHT  ·  D / L-STICK','SPRINT':'SPRINT  ·  SHIFT / RT','SHOOT':'SHOOT  ·  SPACE / X','PASS':'PASS  ·  E / A',
 'LOB':'LOB PASS  ·  V / Y','BOUNCE':'BOUNCE PASS  ·  F / B','DRIB_UP':'DRIBBLE UP  ·  ↑ / R-STICK','DRIB_DOWN':'DRIBBLE DOWN  ·  ↓ / R-STICK',
 'DRIB_LEFT':'DRIBBLE LEFT  ·  ← / R-STICK','DRIB_RIGHT':'DRIBBLE RIGHT  ·  → / R-STICK','POST_UP':'POST UP  ·  C / LT',
 'CALL_PLAY':'CALL PLAY  ·  Q, TAB / LB','ICON_PASS':'ICON PASS  ·  1-5 / RB','PAUSE':'PAUSE  ·  ESC / START',
 'MENU_UP':'menu up','MENU_DOWN':'menu down','MENU_LEFT':'menu left','MENU_RIGHT':'menu right','CONFIRM':'menu CONFIRM  ·  ENTER / A',
 'BACK':'menu BACK  ·  BACKSPACE / B','TAB_LEFT':'menu TAB LEFT  ·  Q / LB','TAB_RIGHT':'menu TAB RIGHT  ·  E / RB'}

assets = {}
def add_asset(data, ext):
    if isinstance(data, str): data = data.encode()
    md5 = hashlib.md5(data).hexdigest(); assets[md5 + '.' + ext] = data; return md5
FONT = 'Sans Serif'
def svg_text(name, text, size, color='#ffffff', align='mid', weight='bold', w=None, h=None):
    h = h or int(size * 1.4); w = w or max(8, int(len(text) * size * 0.62) + 8)
    x = {'mid': w / 2, 'start': 0}[align]; anchor = {'mid': 'middle', 'start': 'start'}[align]
    t = text.replace('&', '&amp;').replace('<', '&lt;')
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
         f'<text x="{x}" y="{h*0.74:.1f}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{t}</text></svg>')
    md5 = add_asset(s, 'svg')
    return {'name': name, 'dataFormat': 'svg', 'assetId': md5, 'md5ext': md5 + '.svg',
            'rotationCenterX': x, 'rotationCenterY': h / 2}

costumes = []
for d in '0123456789': costumes.append(svg_text('d' + d, d, 20, '#7CFC8A', 'mid', w=12, h=28))      # 1..10
costumes.append(svg_text('dot', '.', 20, '#7CFC8A', 'mid', w=12, h=28))                           # 11
FIX = [('lbl_fps', 'FPS', 18, '#7CFC8A', 'start'), ('lbl_ms', 'MS AVG', 18, '#7CFC8A', 'start'), ('lbl_max', 'MS WORST', 18, '#7CFC8A', 'start'),
       ('lbl_title', 'HEAT HOOPS 2K  ·  PHASE 0 FOUNDATION', 26, '#ffffff', 'mid'), ('lbl_keyboard', 'INPUT: KEYBOARD', 20, '#9ad0ff', 'mid'),
       ('lbl_controller', 'INPUT: CONTROLLER', 20, '#ffb347', 'mid'), ('lbl_none', '(press any key or button)', 20, '#777777', 'mid'),
       ('lbl_hint', 'F3 meter   ·   F4 rebind SHOOT   ·   F2 reset controls', 16, '#8a8a8a', 'mid'),
       ('lbl_rebind', 'REBIND SHOOT: press a key or button', 20, '#ff5a5a', 'mid'), ('lbl_pressing', 'PRESSING', 16, '#bbbbbb', 'mid'),
       ('lbl_boots', 'BOOTS', 18, '#7CFC8A', 'start'), ('lbl_save_ok', 'SAVE OK', 18, '#7CFC8A', 'start'), ('lbl_save_bad', 'SAVE OFF', 18, '#ff5a5a', 'start')]
for n, t, s, c, a in FIX: costumes.append(svg_text(n, t, s, c, a))                              # 12..24
ACT_BASE = len(costumes)  # costume # = ACT_BASE + heldIndex
for a in ACTIONS: costumes.append(svg_text('a_' + a, LABEL[a], 24 if not a.startswith(('MENU', 'CONFIRM', 'BACK', 'TAB')) else 18,
                                           '#ffffff' if not a.startswith(('MENU', 'CONFIRM', 'BACK', 'TAB')) else '#9ad0ff', 'mid'))
CI = {c['name']: i + 1 for i, c in enumerate(costumes)}

# ---------------- block builder ----------------
ids = itertools.count(1)
blocks = {}
def nid(): return 'b%d' % next(ids)
def num(v): return [1, [4, str(v)]]
def txt(v): return [1, [10, str(v)]]
def put(b, parent):
    if b is None: return None
    if isinstance(b, list):  # chain of stack blocks
        first = prev = None
        for x in b:
            i = put(x, parent if prev is None else prev)
            if prev: blocks[prev]['next'] = i
            else: first = i
            prev = i
        return first
    return b(parent)
def blk(op, inputs=None, fields=None, shadow=False, mutation=None):
    def make(parent):
        i = nid(); B = {'opcode': op, 'next': None, 'parent': parent, 'inputs': {}, 'fields': fields or {}, 'shadow': shadow, 'topLevel': False}
        blocks[i] = B
        for k, v in (inputs or {}).items():
            if callable(v): ci = v(i); B['inputs'][k] = [3 if not blocks[ci]['shadow'] else 1, ci] if k not in ('SUBSTACK', 'SUBSTACK2', 'CONDITION') else [2, ci]
            elif isinstance(v, list) and v and callable(v[0]): ci = put(v, i); B['inputs'][k] = [2, ci]
            else: B['inputs'][k] = v
        if mutation: B['mutation'] = mutation
        return i
    return make
def reporter_in(r, default=num(0)):
    # reporter dropped into a number slot: [3, reporterId, shadow]
    def make(parent):
        return r(parent)
    return make
def top(chain, x=0, y=0):
    i = put(chain, None); blocks[i]['topLevel'] = True; blocks[i]['x'] = x; blocks[i]['y'] = y; return i
def ext(op, inputs=None, menu=None):
    ins = dict(inputs or {})
    if menu:
        def m(parent):
            i = nid(); blocks[i] = {'opcode': 'hh2kcore_menu_acts', 'next': None, 'parent': parent, 'inputs': {}, 'fields': {'acts': [menu, None]}, 'shadow': True, 'topLevel': False}; return i
        ins['A'] = m
    return blk('hh2kcore_' + op, ins)
def slot(r):  # wrap reporter in a numeric slot input with shadow
    return ('SLOT', r)
def mk_inputs(d):
    out = {}
    for k, v in d.items(): out[k] = v
    return out

# helper: input that is a reporter but keeps a number shadow
def rin(r):
    def make(parent): return r(parent)
    make._reporter = True
    return make

# override blk input handling for reporters-with-shadow
def blk2(op, inputs=None, fields=None, mutation=None):
    def make(parent):
        i = nid(); B = {'opcode': op, 'next': None, 'parent': parent, 'inputs': {}, 'fields': fields or {}, 'shadow': False, 'topLevel': False}
        blocks[i] = B
        for k, v in (inputs or {}).items():
            if isinstance(v, tuple) and v[0] == 'N':      # number literal
                B['inputs'][k] = [1, [4, str(v[1])]]
            elif isinstance(v, tuple) and v[0] == 'T':    # text literal
                B['inputs'][k] = [1, [10, str(v[1])]]
            elif isinstance(v, tuple) and v[0] == 'R':    # reporter over a number shadow
                ci = v[1](i); B['inputs'][k] = [3, ci, [4, '0']]
            elif isinstance(v, tuple) and v[0] == 'B':    # boolean
                ci = v[1](i); B['inputs'][k] = [2, ci]
            elif isinstance(v, tuple) and v[0] == 'S':    # substack
                ci = put(v[1], i); B['inputs'][k] = [2, ci]
            elif isinstance(v, tuple) and v[0] == 'M':    # menu shadow
                ci = v[1](i); B['inputs'][k] = [1, ci]
        if mutation: B['mutation'] = mutation
        return i
    return make
N_ = lambda v: ('N', v); T_ = lambda v: ('T', v); R_ = lambda r: ('R', r); B_ = lambda b: ('B', b); S_ = lambda s: ('S', s)
def H(op, **kw):
    ins = {}
    for k, v in kw.items(): ins[k] = v
    return blk2('hh2kcore_' + op, ins)
def costume_menu(parent_val):
    def make(parent):
        i = nid(); blocks[i] = {'opcode': 'looks_costume', 'next': None, 'parent': parent, 'inputs': {}, 'fields': {'COSTUME': [parent_val, None]}, 'shadow': True, 'topLevel': False}; return i
    return make
def switch_n(nr):  # switch costume to a number (reporter or literal)
    def make(parent):
        i = nid(); B = {'opcode': 'looks_switchcostumeto', 'next': None, 'parent': parent, 'inputs': {}, 'fields': {}, 'shadow': False, 'topLevel': False}
        blocks[i] = B; sh = costume_menu('d0')(i)
        if isinstance(nr, int):
            # literal number cannot go into costume menu; use operator_add 0 + n
            r = blk2('operator_add', {'NUM1': N_(nr), 'NUM2': N_(0)})(i)
        else: r = nr(i)
        B['inputs']['COSTUME'] = [3, r, sh]; return i
    return make
def goto(x, y): return blk2('motion_gotoxy', {'X': x if isinstance(x, tuple) else N_(x), 'Y': y if isinstance(y, tuple) else N_(y)})
stamp = blk2('pen_stamp')
def add(a, b): return blk2('operator_add', {'NUM1': a, 'NUM2': b})
def sub(a, b): return blk2('operator_subtract', {'NUM1': a, 'NUM2': b})
def mul(a, b): return blk2('operator_multiply', {'NUM1': a, 'NUM2': b})
def eq(a, b): return blk2('operator_equals', {'OPERAND1': a, 'OPERAND2': b})
def var(name): return blk2('data_variable', fields={'VARIABLE': [name, VID[name]]})
def setv(name, v): return blk2('data_setvariableto', {'VALUE': v if isinstance(v, tuple) else T_(v)}, fields={'VARIABLE': [name, VID[name]]})
def changev(name, v): return blk2('data_changevariableby', {'VALUE': v}, fields={'VARIABLE': [name, VID[name]]})
def IF(c, s): return blk2('control_if', {'CONDITION': B_(c), 'SUBSTACK': S_(s)})
def IFELSE(c, s, s2): return blk2('control_if_else', {'CONDITION': B_(c), 'SUBSTACK': S_(s), 'SUBSTACK2': S_(s2)})
def REPEAT(n, s): return blk2('control_repeat', {'TIMES': n, 'SUBSTACK': S_(s)})

VID = {'hh i': 'v_i', 'hh s': 'v_s', 'hh j': 'v_j', 'hh x': 'v_x', 'hh ch': 'v_ch'}
# procedures
def proc_call(code, args, argids, warp=True):
    mut = {'tagName': 'mutation', 'children': [], 'proccode': code, 'argumentids': json.dumps(argids), 'warp': json.dumps(warp)}
    ins = {argids[k]: v for k, v in enumerate(args)}
    return blk2('procedures_call', ins, mutation=mut)
def proc_def(code, argnames, argids, body, x, y):
    def proto(parent):
        i = nid(); B = {'opcode': 'procedures_prototype', 'next': None, 'parent': parent, 'inputs': {}, 'fields': {}, 'shadow': True, 'topLevel': False,
                        'mutation': {'tagName': 'mutation', 'children': [], 'proccode': code, 'argumentids': json.dumps(argids), 'argumentnames': json.dumps(argnames),
                                     'argumentdefaults': json.dumps(['' for _ in argids]), 'warp': 'true'}}
        blocks[i] = B
        for an, aid in zip(argnames, argids):
            j = nid(); blocks[j] = {'opcode': 'argument_reporter_string_number', 'next': None, 'parent': i, 'inputs': {}, 'fields': {'VALUE': [an, None]}, 'shadow': True, 'topLevel': False}
            B['inputs'][aid] = [1, j]
        return i
    def d(parent):
        i = nid(); blocks[i] = {'opcode': 'procedures_definition', 'next': None, 'parent': None, 'inputs': {}, 'fields': {}, 'shadow': False, 'topLevel': True, 'x': x, 'y': y}
        p = proto(i); blocks[i]['inputs']['custom_block'] = [1, p]; return i
    i = d(None)
    first = put(body, i); blocks[i]['next'] = first
def arg(name): return blk2('argument_reporter_string_number', fields={'VALUE': [name, None]})

# draw number: n at x,y (left aligned, 12 px per char)
NUMCODE = 'hh num %s x %s y %s'; NUMARGS = ['a_n', 'a_x', 'a_y']
proc_def(NUMCODE, ['n', 'x', 'y'], NUMARGS, [
    setv('hh s', R_(arg('n'))), setv('hh j', N_(1)), setv('hh x', R_(arg('x'))),
    REPEAT(R_(blk2('operator_length', {'STRING': R_(var('hh s'))})), [
        setv('hh ch', R_(blk2('operator_letter_of', {'LETTER': R_(var('hh j')), 'STRING': R_(var('hh s'))}))),
        IFELSE(eq(R_(var('hh ch')), T_('.')), [switch_n(CI['dot'])], [switch_n(add(R_(var('hh ch')), N_(1)))]),
        goto(R_(var('hh x')), R_(arg('y'))), stamp,
        changev('hh x', N_(12)), changev('hh j', N_(1)),
    ]),
], 420, 0)
def drawnum(r, x, y): return proc_call(NUMCODE, [R_(r), N_(x), N_(y)], NUMARGS)

REDRAW = 'hh redraw'
proc_def(REDRAW, [], [], [
    blk2('pen_clear'),
    IF(H('meterOn'), [
        switch_n(CI['lbl_fps']), goto(-310, 222), stamp, drawnum(H('fps'), -264, 222),
        switch_n(CI['lbl_ms']), goto(-200, 222), stamp, drawnum(H('avgMs'), -116, 222),
        switch_n(CI['lbl_max']), goto(-44, 222), stamp, drawnum(H('worstMs'), 66, 222),
        switch_n(CI['lbl_boots']), goto(134, 222), stamp, drawnum(H('saveGet', S=T_('system'), K=T_('boots')), 204, 222),
        IFELSE(H('saveOk'), [switch_n(CI['lbl_save_ok'])], [switch_n(CI['lbl_save_bad'])]), goto(246, 222), stamp,
    ]),
    switch_n(CI['lbl_title']), goto(0, 160), stamp,
    switch_n(add(N_(CI['lbl_keyboard']), R_(H('device')))), goto(0, 118), stamp,
    switch_n(CI['lbl_pressing']), goto(0, 84), stamp,
    IFELSE(eq(R_(H('heldCount')), N_(0)), [switch_n(CI['lbl_none']), goto(0, 52), stamp], [
        setv('hh i', N_(1)),
        REPEAT(R_(H('heldCount')), [
            switch_n(add(N_(ACT_BASE), R_(H('heldIndex', I=R_(var('hh i')))))),
            goto(0, R_(sub(N_(52), R_(mul(R_(sub(R_(var('hh i')), N_(1))), N_(30)))))), stamp,
            changev('hh i', N_(1)),
        ]),
    ]),
    IF(H('rebinding'), [switch_n(CI['lbl_rebind']), goto(0, -170), stamp]),
    switch_n(CI['lbl_hint']), goto(0, -218), stamp,
], 420, 600)

top([blk2('event_whenflagclicked'), blk2('looks_hide'), blk2('looks_setsizeto', {'SIZE': N_(100)}), blk2('looks_gotofrontback', fields={'FRONT_BACK': ['front', None]}),
     H('init'), blk2('control_forever', {'SUBSTACK': S_([H('tick'), IF(H('hudDirty'), [proc_call(REDRAW, [], [])])])})], 0, 0)
HUD_BLOCKS = blocks
# Fallback note as a comment
HUD_COMMENT = {'c1': {'blockId': None, 'x': 0, 'y': 400, 'width': 380, 'height': 160, 'minimized': False,
    'text': 'HUD = the ONLY renderer on this screen (pen stamps from one hidden sprite).\nRedraw happens only when "hud changed?" is true (dirty flag), so a static screen costs ~0.\nAll text is pre-rendered SVG costumes at shown size; numbers use digit costumes.\nCostume numbers are constants (no name lookups).'}}

# ---------------- stage + data files ----------------
bg = add_asset('<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480" viewBox="0 0 640 480"><rect width="640" height="480" fill="#000"/></svg>', 'svg')
DATA = {
 'court': ['#v1|value|note', 'px_per_ft|10|fixed 1:1 art scale (Phase 2 may tune; art + rules both read this)', 'length_ft|94|', 'width_ft|50|',
           'hoop_from_baseline_ft|5.25|rim centre', 'rim_radius_ft|0.75|', 'backboard_from_baseline_ft|4|', 'three_arc_ft|23.75|',
           'three_corner_ft|22|', 'three_corner_len_ft|14|from baseline', 'key_width_ft|16|', 'ft_line_from_baseline_ft|19|',
           'restricted_radius_ft|4|', 'center_circle_radius_ft|6|'],
 'teams': ['#v1|city|name|abbr|color1|color2|conf'], 'players': ['#v1|team|first|last|pos|ovr|height_in'],
 'badges': ['#v1|name|category|tiers'], 'anims': ['#v1|costume_base|frames|fps'],
 'menus': ['#v1|title|tiles|action|back', 'home|HOME|PLAY NOW;MyCAREER;MyTEAM;MyNBA;ONLINE;FEATURES;SETTINGS|tabs|'],
 'venues': ['#v1|name|floor_costume|crowd'],
}
stage_lists = {'l_' + k: ['DATA ' + k, v] for k, v in DATA.items()}
twconfig = {'framerate': 60, 'runtimeOptions': {'maxClones': 300, 'miscLimits': True, 'fencing': True}, 'interpolation': False, 'turbo': False, 'hq': True, 'width': 640, 'height': 480}
stage = {'isStage': True, 'name': 'Stage', 'variables': {}, 'lists': stage_lists, 'broadcasts': {}, 'blocks': {},
         'comments': {'tw': {'blockId': None, 'x': 0, 'y': 0, 'width': 350, 'height': 170, 'minimized': False,
            'text': 'Configuration for https://turbowarp.org/\nYou can move, resize, and minimize this comment, but don\'t edit it by hand. This comment can be deleted to remove the stored settings.\n' + json.dumps(twconfig) + ' // _twconfig_'}},
         'currentCostume': 0, 'costumes': [{'name': 'black', 'dataFormat': 'svg', 'assetId': bg, 'md5ext': bg + '.svg', 'rotationCenterX': 320, 'rotationCenterY': 240}],
         'sounds': [], 'volume': 100, 'layerOrder': 0, 'tempo': 60, 'videoTransparency': 50, 'videoState': 'on', 'textToSpeechLanguage': None}
hud = {'isStage': False, 'name': 'HUD', 'variables': {v: [k, 0] for k, v in VID.items()}, 'lists': {}, 'broadcasts': {}, 'blocks': HUD_BLOCKS,
       'comments': HUD_COMMENT, 'currentCostume': 0, 'costumes': costumes, 'sounds': [], 'volume': 100, 'layerOrder': 1, 'visible': False,
       'x': 0, 'y': 0, 'size': 100, 'direction': 90, 'draggable': False, 'rotationStyle': 'all around'}
project = {'targets': [stage, hud], 'monitors': [], 'extensions': ['pen', 'hh2kcore'], 'extensionURLs': {'hh2kcore': EXT_URL},
           'meta': {'semver': '3.0.0', 'vm': '0.2.0', 'agent': 'Heat Hoops 2K builder (Phase 0)'}}
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('project.json', json.dumps(project))
    for k, v in assets.items(): z.writestr(k, v)
print('wrote', OUT, os.path.getsize(OUT), 'bytes', len(costumes), 'costumes', 'ACT_BASE', ACT_BASE)
