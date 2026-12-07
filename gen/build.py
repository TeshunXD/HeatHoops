# HEAT HOOPS 2K - project generator (Phase 1: menu shell on the Phase 0 foundation).
# Builds a NEW project from scratch. The old .sb3 is never read or patched.
# Usage: python3 gen/build.py out/Heat_Hoops_2K_Phase1.sb3
import json, hashlib, zipfile, os, sys, itertools, base64, math, struct, io, wave
OUT = sys.argv[1] if len(sys.argv) > 1 else 'Heat_Hoops_2K_Phase1.sb3'
HERE = os.path.dirname(os.path.abspath(__file__))
CORE = open(os.path.join(HERE, '..', 'ext', 'hh2k_core.js')).read()
MENU = open(os.path.join(HERE, '..', 'ext', 'hh2k_menu.js')).read()
assert '//@@MENU@@' in CORE
EXT_SRC = CORE.replace('//@@MENU@@', MENU)
EXT_URL = 'data:application/javascript;base64,' + base64.b64encode(EXT_SRC.encode()).decode()

# ======================= DATA FILES (one per system) =======================
# Menus: id|title|kind|items|back.  items = "LABEL>action;..."  actions: go:<screen>, soon:<phase>, profile:<n>, resume, quit
#        list screens use "opt:<key>" items (rows of DATA options). Tab screens list their tab screen ids.
MENUS = [
 ('splash', 'JOCKSTAR GAMES', 'splash', '', ''),
 ('title', 'HEAT HOOPS 2K', 'title', '', ''),
 ('profiles', 'SELECT PROFILE', 'profiles', 'PROFILE 1>profile:1;PROFILE 2>profile:2;PROFILE 3>profile:3', 'title'),
 ('home', 'HOME', 'tabs', 'tab_play;tab_career;tab_team;tab_nba;tab_online;tab_features;tab_settings', 'profiles'),
 ('tab_play', 'PLAY NOW', 'grid', 'PLAY NOW>soon:4;BLACKTOP>soon:4;CPU VS CPU>soon:4;FREE SHOOT>soon:3;TEAM SELECT>soon:4;GAME OPTIONS>soon:4', 'home'),
 ('tab_career', 'MyCAREER', 'grid', 'MyCAREER>soon:6;MyPLAYER BUILDER>soon:6;THE CITY>soon:6;MyCOURT>soon:6;CAREER HISTORY>soon:6', 'home'),
 ('tab_team', 'MyTEAM', 'grid', 'MyTEAM>soon:8;PACKS>soon:8;LINEUP>soon:8;DOMINATION>soon:8;CHALLENGES>soon:8;COLLECTION>soon:8', 'home'),
 ('tab_nba', 'MyNBA', 'grid', 'MyNBA SEASON>soon:8;STANDINGS>soon:8;TRADES>soon:8;DRAFT>soon:8;PLAYOFFS>soon:8;STATS LEADERS>soon:8', 'home'),
 ('tab_online', 'ONLINE', 'grid', 'THE PARK>soon:7;THE REC>soon:7;3v3 QUEUE>soon:7;5v5 QUEUE>soon:7', 'home'),
 ('tab_features', 'FEATURES', 'grid', 'PRACTICE>soon:3;PLAYER CARDS>soon:5;ROSTERS>soon:4;BADGES>soon:5;CREDITS>soon:9', 'home'),
 ('tab_settings', 'SETTINGS', 'grid', 'CONTROLS>go:set_controls;GAMEPLAY>go:set_gameplay;CAMERA>go:set_camera;AUDIO>go:set_audio;ACCESSIBILITY>go:set_access', 'home'),
 ('set_controls', 'CONTROLS', 'remap', '', 'home'),
 ('set_gameplay', 'GAMEPLAY', 'list', 'opt:difficulty;opt:quarter;opt:shot_meter;opt:meter_style', 'home'),
 ('set_camera', 'CAMERA', 'list', 'opt:camera', 'home'),
 ('set_audio', 'AUDIO', 'list', 'opt:vol_master;opt:vol_music;opt:vol_sfx;opt:vol_comm', 'home'),
 ('set_access', 'ACCESSIBILITY', 'list', 'opt:reduced_motion', 'home'),
 ('pause', 'OPTIONS', 'pause', 'RESUME>resume;GAMEPLAY>go:set_gameplay;CONTROLS>go:set_controls;AUDIO>go:set_audio;QUIT TO TITLE>quit', ''),
 ('soon', 'COMING SOON', 'soon', '', ''),
]
VOL = ';'.join(str(i * 10) for i in range(11))
OPTIONS = [  # key|label|values|default index
 ('difficulty', 'DIFFICULTY', 'ROOKIE;PRO;ALL-STAR;SUPERSTAR;HALL OF FAME', 1),
 ('quarter', 'QUARTER LENGTH', '3 MIN;5 MIN;8 MIN;10 MIN;12 MIN', 1),
 ('shot_meter', 'SHOT METER', 'ON;OFF', 0),
 ('meter_style', 'SHOT METER STYLE', 'VERTICAL;ARC;ARROW', 0),
 ('camera', 'CAMERA PRESET', '2K BROADCAST;2K;DRIVE (TOP-DOWN)', 0),
 ('vol_master', 'MASTER VOLUME', VOL, 8), ('vol_music', 'MUSIC VOLUME', VOL, 7),
 ('vol_sfx', 'EFFECTS VOLUME', VOL, 8), ('vol_comm', 'COMMENTARY VOLUME', VOL, 8),
 ('reduced_motion', 'REDUCED MOTION', 'OFF;ON', 0),
]
ACTIONS = ['MOVE_UP','MOVE_DOWN','MOVE_LEFT','MOVE_RIGHT','SPRINT','SHOOT','PASS','LOB','BOUNCE','DRIB_UP','DRIB_DOWN',
           'DRIB_LEFT','DRIB_RIGHT','POST_UP','CALL_PLAY','ICON_PASS','PAUSE','MENU_UP','MENU_DOWN','MENU_LEFT','MENU_RIGHT',
           'CONFIRM','BACK','TAB_LEFT','TAB_RIGHT']
CONTROL_LABELS = {'MOVE_UP':'MOVE UP','MOVE_DOWN':'MOVE DOWN','MOVE_LEFT':'MOVE LEFT','MOVE_RIGHT':'MOVE RIGHT','SPRINT':'SPRINT',
 'SHOOT':'SHOOT / STEAL','PASS':'PASS','LOB':'LOB PASS','BOUNCE':'BOUNCE PASS','DRIB_UP':'DRIBBLE MOVE UP','DRIB_DOWN':'DRIBBLE MOVE DOWN',
 'DRIB_LEFT':'DRIBBLE MOVE LEFT','DRIB_RIGHT':'DRIBBLE MOVE RIGHT','POST_UP':'POST UP / INTENSE D','CALL_PLAY':'CALL PLAY',
 'ICON_PASS':'ICON PASS','PAUSE':'PAUSE / OPTIONS','MENU_UP':'MENU UP','MENU_DOWN':'MENU DOWN','MENU_LEFT':'MENU LEFT',
 'MENU_RIGHT':'MENU RIGHT','CONFIRM':'MENU SELECT','BACK':'MENU BACK','TAB_LEFT':'MENU TAB LEFT','TAB_RIGHT':'MENU TAB RIGHT'}
DATA = {
 'court': ['#v1|value|note', 'px_per_ft|10|fixed 1:1 art scale (Phase 2 may tune; art + rules both read this)', 'length_ft|94|', 'width_ft|50|',
           'hoop_from_baseline_ft|5.25|rim centre', 'rim_radius_ft|0.75|', 'backboard_from_baseline_ft|4|', 'three_arc_ft|23.75|',
           'three_corner_ft|22|', 'three_corner_len_ft|14|from baseline', 'key_width_ft|16|', 'ft_line_from_baseline_ft|19|',
           'restricted_radius_ft|4|', 'center_circle_radius_ft|6|'],
 'teams': ['#v1|city|name|abbr|color1|color2|conf'], 'players': ['#v1|team|first|last|pos|ovr|height_in'],
 'badges': ['#v1|name|category|tiers'], 'anims': ['#v1|costume_base|frames|fps'],
 'menus': ['#v2|title|kind|items|back'] + ['|'.join(r) for r in MENUS],
 'options': ['#v1|label|values|default'] + ['%s|%s|%s|%d' % r for r in OPTIONS],
 'controls': ['#v1|label'] + ['%s|%s' % (a, CONTROL_LABELS[a]) for a in ACTIONS],
 'venues': ['#v1|name|floor_costume|crowd'],
}

# ======================= ART (all vector, authored at shown size, 1:1) =======================
assets = {}
def add_asset(data, ext):
    if isinstance(data, str): data = data.encode()
    md5 = hashlib.md5(data).hexdigest(); assets[md5 + '.' + ext] = data; return md5
FONT = 'Sans Serif'   # Scratch's bundled font, so packaged HTML and the editor render the same glyphs
def esc(t): return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
# Text is measured with the real font Scratch draws it with (Noto Sans, extracted from the TurboWarp
# renderer bundle; SIL Open Font License), so layout widths match what is shown.
from PIL import ImageFont
_FONTS = {}
FONT_FILE = os.path.join(HERE, 'fonts', 'scratch-sans-serif.woff2')
def text_w(text, size):
    f = _FONTS.get(size) or _FONTS.setdefault(size, ImageFont.truetype(FONT_FILE, size))
    return int(math.ceil(f.getlength(text) * 1.04))   # +4% for the browser's synthetic bold
costumes = []; KEYS = set()
def costume(key, svg_body, w, h, cx, cy):
    """Register a costume. Name = key@width so the extension learns widths at load without the renderer."""
    assert key not in KEYS, key
    KEYS.add(key)
    s = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{svg_body}</svg>'
    md5 = add_asset(s, 'svg')
    costumes.append({'name': f'{key}@{w}', 'dataFormat': 'svg', 'assetId': md5, 'md5ext': md5 + '.svg', 'rotationCenterX': cx, 'rotationCenterY': cy})
# Text styles: key prefix -> (font px, colour, align, weight, italic)
STY = {
 'tab': (14, '#ffffff', 'mid', 'bold'), 'tabd': (14, '#8b93a7', 'mid', 'bold'),
 'th': (30, '#ffffff', 'start', 'bold'), 'tl': (16, '#ffffff', 'start', 'bold'), 'feat': (12, '#ff7a1a', 'start', 'bold'),  # th/tl shrink to fit (FIT)
 'row': (18, '#ffffff', 'start', 'bold'), 'rs': (15, '#ffffff', 'start', 'bold'), 'val': (18, '#ffffff', 'mid', 'bold'),
 'colh': (12, '#8b93a7', 'mid', 'bold'), 'cellmsg': (12, '#ff7a1a', 'mid', 'bold'),
 'hint': (14, '#d5d9e3', 'start', 'bold'), 'ttl': (24, '#ffffff', 'start', 'bold'), 'ttl2': (24, '#ffffff', 'mid', 'bold'),
 'big': (34, '#ffffff', 'mid', 'bold'), 'mid': (20, '#c7ccd8', 'mid', 'bold'), 'subm': (14, '#ff7a1a', 'mid', 'bold'),
 'pn': (24, '#ffffff', 'mid', 'bold'), 'pr': (18, '#ffffff', 'mid', 'bold'), 'ps': (26, '#ffffff', 'mid', 'bold'),
 'ver': (11, '#6d7488', 'end', 'bold'), 'ml': (12, '#7CFC8A', 'start', 'bold'),
}
FIT = {'th': 268, 'tl': 124, 'big': 400, 'pn': 160}   # max text width in px; the font steps down until it fits
def T(style, text):
    key = style + ':' + text
    if key in KEYS: return
    size, col, align, weight = STY[style]
    while style in FIT and size > 10 and text_w(text, size) > FIT[style]: size -= 1
    w = text_w(text, size) + 6; h = int(size * 1.45)
    x, anchor, cx = {'mid': (w / 2, 'middle', w / 2), 'start': (3, 'start', 3), 'end': (w - 3, 'end', w - 3)}[align]
    body = (f'<text x="{x}" y="{h * 0.73:.1f}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{col}" text-anchor="{anchor}">{esc(text)}</text>')
    costume(key, body, w, h, cx, h / 2)

def rect(key, w, h, fill, stroke=None, sw=0, rx=4, extra='', opacity=1):
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    i = sw / 2
    costume(key, f'<rect x="{i}" y="{i}" width="{w - sw}" height="{h - sw}" rx="{rx}" fill="{fill}" fill-opacity="{opacity}"{st}/>{extra}', w, h, w / 2, h / 2)

# ---- key chips (keyboard) and button chips (controller) ----
KEYNAMES = {'Space': 'SPACE', 'Enter': 'ENTER', 'NumpadEnter': 'ENTER', 'Backspace': 'BKSP', 'Tab': 'TAB', 'Escape': 'ESC',
 'ShiftLeft': 'SHIFT', 'ShiftRight': 'R SHIFT', 'ControlLeft': 'CTRL', 'ControlRight': 'R CTRL', 'AltLeft': 'ALT', 'AltRight': 'R ALT',
 'MetaLeft': 'META', 'MetaRight': 'META', 'CapsLock': 'CAPS', 'Minus': '-', 'Equal': '=', 'BracketLeft': '[', 'BracketRight': ']',
 'Backslash': '\\', 'Semicolon': ';', 'Quote': "'", 'Backquote': '`', 'Comma': ',', 'Period': '.', 'Slash': '/',
 'Insert': 'INS', 'Delete': 'DEL', 'Home': 'HOME', 'End': 'END', 'PageUp': 'PG UP', 'PageDown': 'PG DN', 'ContextMenu': 'MENU',
 'NumpadAdd': 'NUM +', 'NumpadSubtract': 'NUM -', 'NumpadMultiply': 'NUM *', 'NumpadDivide': 'NUM /', 'NumpadDecimal': 'NUM .',
 'IntlBackslash': '\\', '?': '?', '-': '—'}
for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ': KEYNAMES['Key' + c] = c
for d in '0123456789': KEYNAMES['Digit' + d] = d; KEYNAMES['Numpad' + d] = 'NUM ' + d
for f in range(1, 13): KEYNAMES[f'F{f}'] = f'F{f}'
ARROW = {'ArrowUp': 0, 'ArrowRight': 90, 'ArrowDown': 180, 'ArrowLeft': 270}
def tri(cx, cy, r, deg, fill):
    pts = []
    for a in (0, 140, 220):
        t = math.radians(a + deg); pts.append(f'{cx + r * math.sin(t):.1f},{cy - r * math.cos(t):.1f}')
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"/>'
def key_chip(code):
    h = 22
    if code in ARROW:
        w = 22; inner = tri(11, 11, 6, ARROW[code], '#11151f')
    else:
        label = KEYNAMES[code]; w = max(22, text_w(label, 12) + 12)
        inner = f'<text x="{w / 2}" y="15.5" font-family="{FONT}" font-size="12" font-weight="bold" fill="#11151f" text-anchor="middle">{esc(label)}</text>'
    costume('k:' + code, f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="4" fill="#e8ebf2" stroke="#9aa3b5"/>' + inner, w, h, w / 2, h / 2)
for code in list(KEYNAMES) + list(ARROW): key_chip(code)
FACE = {0: ('A', '#2fb34a'), 1: ('B', '#d8202a'), 2: ('X', '#2a6fdb'), 3: ('Y', '#e0b400')}
SHOULDER = {4: 'LB', 5: 'RB', 6: 'LT', 7: 'RT', 8: 'VIEW', 9: 'MENU', 10: 'LS', 11: 'RS', 16: 'HOME', 'ls': 'L-STICK', 'rs': 'R-STICK', '-': '—'}
for b, (l, col) in FACE.items():
    costume(f'p:{b}', f'<circle cx="11" cy="11" r="10.5" fill="{col}"/><text x="11" y="15.5" font-family="{FONT}" font-size="13" font-weight="bold" fill="#fff" text-anchor="middle">{l}</text>', 22, 22, 11, 11)
for b, l in SHOULDER.items():
    w = max(26, text_w(l, 11) + 14)
    costume(f'p:{b}', f'<rect x="0" y="0" width="{w}" height="22" rx="11" fill="#2a3142" stroke="#8b93a7"/><text x="{w / 2}" y="15" font-family="{FONT}" font-size="11" font-weight="bold" fill="#fff" text-anchor="middle">{l}</text>', w, 22, w / 2, 11)
for b, deg in ((12, 0), (13, 180), (14, 270), (15, 90)):   # d-pad: cross with the pressed arm lit
    arms = ''.join(f'<rect x="8" y="1" width="6" height="8" fill="{"#ffffff" if d == deg else "#5b6478"}" transform="rotate({d} 11 11)"/>' for d in (0, 90, 180, 270))
    costume(f'p:{b}', f'<circle cx="11" cy="11" r="10.5" fill="#2a3142"/>{arms}<rect x="8" y="8" width="6" height="6" fill="#5b6478"/>', 22, 22, 11, 11)

# ---- panels, tiles, frames ----
TAB_COLORS = ['#d8202a', '#ff7a1a', '#2a6fdb', '#2fb34a', '#9b4dff', '#00b3b3', '#8b93a7']
def tile(key, w, h, accent, hero):
    stripe = 6 if hero else 4
    court = ''
    if hero:  # simple original court-line motif, drawn at size
        court = (f'<circle cx="{w * 0.72}" cy="{h * 0.42}" r="{h * 0.34}" fill="none" stroke="#ffffff" stroke-opacity="0.07" stroke-width="3"/>'
                 f'<line x1="{w * 0.72}" y1="0" x2="{w * 0.72}" y2="{h}" stroke="#ffffff" stroke-opacity="0.07" stroke-width="3"/>')
    body = (f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#252c3d"/><stop offset="1" stop-color="#151a26"/></linearGradient></defs>'
            f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="url(#g)"/>{court}'
            f'<rect x="0" y="{h - stripe}" width="{w}" height="{stripe}" fill="{accent}"/>')
    costume(key, body, w, h, w / 2, h / 2)
for i, c in enumerate(TAB_COLORS):
    tile(f'tile:hero:{i}', 298, 244, c, True); tile(f'tile:small:{i}', 145, 118, c, False)
def frame(key, w, h, rx=8):
    pad = 4; W_, H_ = w + pad * 2, h + pad * 2
    costume(key, f'<rect x="1.5" y="1.5" width="{W_ - 3}" height="{H_ - 3}" rx="{rx}" fill="none" stroke="#ffffff" stroke-width="3"/>', W_, H_, W_ / 2, H_ / 2)
frame('frame:hero', 298, 244); frame('frame:small', 145, 118); frame('frame:prof', 180, 240)
rect('prof:bg', 180, 240, '#1c2232', extra=f'<rect x="0" y="232" width="180" height="8" fill="#d8202a"/><circle cx="90" cy="184" r="30" fill="#2a3142"/><circle cx="90" cy="169" r="12" fill="#5b6478"/><path d="M69 207 a21 17 0 0 1 42 0 z" fill="#5b6478"/>', rx=6)
rect('rowbg', 560, 34, '#1a2030', rx=4); rect('rowbg:f', 560, 34, '#2a3142', rx=4, extra='<rect x="0" y="0" width="5" height="34" fill="#d8202a"/>')
frame('rowframe', 560, 34, 6); frame('cellframe', 110, 26, 6)
rect('prow', 260, 38, '#1a2030', rx=4); frame('prowframe', 260, 38, 6)
rect('panel:soon', 440, 220, '#151a26', '#2a3142', 2, rx=8, extra='<rect x="1" y="1" width="438" height="6" fill="#d8202a"/>')
rect('panel:pause', 320, 344, '#151a26', '#2a3142', 2, rx=8, extra='<rect x="1" y="1" width="318" height="6" fill="#d8202a"/>')
rect('dim', 640, 480, '#000000', rx=0, opacity=0.62)
rect('mstrip', 640, 18, '#000000', rx=0, opacity=0.75)
costume('arrL', tri(9, 11, 8, 270, '#ff7a1a'), 18, 22, 9, 11)
costume('arrR', tri(9, 11, 8, 90, '#ff7a1a'), 18, 22, 9, 11)
costume('scr:up', tri(9, 9, 7, 0, '#8b93a7'), 18, 18, 9, 9)
costume('scr:down', tri(9, 9, 7, 180, '#8b93a7'), 18, 18, 9, 9)
for d in '0123456789':
    costume('m' + d, f'<text x="4" y="12.5" font-family="{FONT}" font-size="12" font-weight="bold" fill="#7CFC8A" text-anchor="middle">{d}</text>', 8, 17, 4, 8.5)
costume('m.', f'<text x="4" y="12.5" font-family="{FONT}" font-size="12" font-weight="bold" fill="#7CFC8A" text-anchor="middle">.</text>', 8, 17, 4, 8.5)

# ---- every label the engine can draw, pre-rendered from the SAME data rows the engine reads ----
SCR = {m[0]: m for m in MENUS}
OPT = {o[0]: o for o in OPTIONS}
def items(mid): return [x for x in SCR[mid][3].split(';') if x]
for mid, title, kind, its, back in MENUS:
    if kind in ('profiles', 'list', 'remap', 'soon'): T('ttl', title)
    if kind == 'tabs':
        for tid in its.split(';'):
            t = SCR[tid][1]; T('tab', t); T('tabd', t)
            uw = text_w(t, 14) + 6
            costume('ul:' + t, f'<rect x="0" y="0" width="{uw}" height="4" rx="2" fill="#d8202a"/>', uw, 4, uw / 2, 2)
            for n, it in enumerate(items(tid)):
                lab = it.split('>')[0]; T('th' if n == 0 else 'tl', lab)
                if '>soon:' in it: T('big', lab); T('subm', 'ARRIVES IN PHASE ' + it.split('>soon:')[1])
    if kind == 'profiles':
        for it in items(mid): T('pn', it.split('>')[0])
    if kind == 'list':
        for it in items(mid):
            k = it[4:]; T('row', OPT[k][1])
            for v in OPT[k][2].split(';'): T('val', v)
    if kind == 'pause':
        T('ttl2', title)
        for it in items(mid): T('pr', it.split('>')[0])
for a in ACTIONS: T('rs', CONTROL_LABELS[a])
for t in ['RESET ALL TO DEFAULTS']: T('rs', t)
for t in ['ACTION', 'KEYBOARD', 'CONTROLLER']: T('colh', t)
for t in ['PRESS A KEY', 'PRESS A BUTTON']: T('cellmsg', t)
for t in ['SELECT', 'BACK', 'TABS', 'OPTIONS', 'MOVE', 'CHANGE', 'REBIND', 'COLUMN', 'RESUME', 'WAITING FOR INPUT  ·  5 S TO CANCEL']: T('hint', t)
for t in ['NEW PROFILE', 'CONTINUE', 'LAST USED']: T('subm', t)
T('mid', 'COMING SOON'); T('ps', 'PRESS'); T('feat', 'FEATURED'); T('ver', 'PHASE 1  ·  MENU SHELL')
for t in ['FPS', 'MS', 'WORST', 'DRAW MS', 'STAMPS', 'BOOTS', 'SAVE OK', 'SAVE OFF']: T('ml', t)
CI = {c['name'].rsplit('@', 1)[0]: i + 1 for i, c in enumerate(costumes)}

# ---- stage backdrops (static art lives in the backdrop, never re-stamped) ----
def backdrop(name, body):
    s = f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480" viewBox="0 0 640 480">{body}</svg>'
    md5 = add_asset(s, 'svg')
    return {'name': name, 'dataFormat': 'svg', 'assetId': md5, 'md5ext': md5 + '.svg', 'rotationCenterX': 320, 'rotationCenterY': 240}
STAR = ' '.join(f'{320 + (34 if i % 2 == 0 else 14) * math.sin(math.radians(i * 36)):.1f},{200 - (34 if i % 2 == 0 else 14) * math.cos(math.radians(i * 36)):.1f}' for i in range(10))
splash_bd = backdrop('splash', f'<rect width="640" height="480" fill="#000"/><polygon points="{STAR}" fill="#ff7a1a"/>'
    f'<text x="320" y="282" font-family="{FONT}" font-size="40" font-weight="bold" fill="#fff" text-anchor="middle" letter-spacing="6">JOCKSTAR</text>'
    f'<text x="320" y="314" font-family="{FONT}" font-size="18" font-weight="bold" fill="#8b93a7" text-anchor="middle" letter-spacing="10">GAMES</text>')
BALL = ('<g transform="translate(320 168)"><circle r="62" fill="#ff7a1a"/>'
        '<path d="M-62 0 H62 M0 -62 V62" stroke="#11151f" stroke-width="4"/>'
        '<path d="M-44 -44 Q-12 0 -44 44 M44 -44 Q12 0 44 44" stroke="#11151f" stroke-width="4" fill="none"/>'
        '<path d="M-30 -58 Q-8 -96 18 -70 Q30 -104 46 -66 Q66 -88 58 -40" fill="#d8202a" opacity="0.95"/></g>')
title_bd = backdrop('title', '<defs><radialGradient id="r" cx="0.5" cy="0.38" r="0.7"><stop offset="0" stop-color="#3a1014"/><stop offset="1" stop-color="#07080c"/></radialGradient></defs>'
    f'<rect width="640" height="480" fill="url(#r)"/>{BALL}'
    f'<text x="320" y="300" font-family="{FONT}" font-size="62" font-weight="bold" font-style="italic" fill="#fff" text-anchor="middle">HEAT HOOPS</text>'
    '<rect x="270" y="314" width="100" height="44" rx="6" fill="#d8202a"/>'
    f'<text x="320" y="348" font-family="{FONT}" font-size="34" font-weight="bold" font-style="italic" fill="#fff" text-anchor="middle">2K</text>')
shell_bd = backdrop('shell', '<rect width="640" height="480" fill="#0d1017"/>'
    '<g stroke="#ffffff" stroke-opacity="0.035" stroke-width="3" fill="none"><circle cx="320" cy="250" r="120"/><line x1="320" y1="56" x2="320" y2="444"/><path d="M0 120 H150 V380 H0"/><path d="M640 120 H490 V380 H640"/></g>'
    '<rect x="0" y="0" width="640" height="56" fill="#141925"/><rect x="0" y="56" width="640" height="2" fill="#d8202a"/>'
    '<rect x="0" y="444" width="640" height="36" fill="#141925"/><rect x="0" y="444" width="640" height="1" fill="#2a3142"/>')
black_bd = backdrop('black', '<rect width="640" height="480" fill="#000"/>')
BACKDROPS = [black_bd, splash_bd, title_bd, shell_bd]   # numbers 1..4 = BG values in hh2k_menu.js

# ---- sounds: one move, one select, one back (synthesised, tiny) ----
def tone(name, parts, rate=22050):
    buf = io.BytesIO(); wv = wave.open(buf, 'wb'); wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(rate)
    frames = bytearray()
    for f, ms, vol in parts:
        n = int(rate * ms / 1000)
        for i in range(n):
            env = min(1, i / (rate * 0.002)) * (1 - i / n) ** 1.5
            frames += struct.pack('<h', int(32767 * vol * env * math.sin(2 * math.pi * f * i / rate)))
    wv.writeframes(bytes(frames)); wv.close()
    data = buf.getvalue(); md5 = add_asset(data, 'wav')
    return {'name': name, 'assetId': md5, 'dataFormat': 'wav', 'format': '', 'rate': rate, 'sampleCount': len(frames) // 2, 'md5ext': md5 + '.wav'}
SOUNDS = [tone('move', [(1400, 28, 0.25)]), tone('select', [(880, 45, 0.3), (1320, 70, 0.3)]), tone('back', [(660, 45, 0.28), (440, 70, 0.28)])]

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

VID = {'hh i': 'v_i', 'hh s': 'v_s'}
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

def menu_input(op, shadow_op, field, default, r):
    """Block whose dropdown input gets a reporter (number) dropped over its menu shadow."""
    def make(parent):
        i = nid(); B = {'opcode': op, 'next': None, 'parent': parent, 'inputs': {}, 'fields': {}, 'shadow': False, 'topLevel': False}
        blocks[i] = B
        sh = nid(); blocks[sh] = {'opcode': shadow_op, 'next': None, 'parent': i, 'inputs': {}, 'fields': {field: [default, None]}, 'shadow': True, 'topLevel': False}
        B['inputs'][{'looks_switchcostumeto': 'COSTUME', 'looks_switchbackdropto': 'BACKDROP', 'sound_play': 'SOUND_MENU'}[op]] = [3, r(i), sh]
        return i
    return make

# The ONLY renderer: stamp the draw list built by the menu engine, in one warp pass, only when it changed.
REDRAW = 'hh redraw'
proc_def(REDRAW, [], [], [
    H('redrawBegin'),
    blk2('pen_clear'),
    menu_input('looks_switchbackdropto', 'looks_backdrops', 'BACKDROP', 'black', H('backdrop')),
    setv('hh i', N_(1)),
    REPEAT(R_(H('drawCount')), [
        menu_input('looks_switchcostumeto', 'looks_costume', 'COSTUME', costumes[0]['name'], H('drawC', I=R_(var('hh i')))),
        goto(R_(H('drawX', I=R_(var('hh i')))), R_(H('drawY', I=R_(var('hh i'))))),
        stamp,
        changev('hh i', N_(1)),
    ]),
    IF(H('warming'), [blk2('pen_clear')]),   # warm-up frame: textures are now built; wipe them before the frame is shown
    H('redrawEnd'),
], 460, 0)
top([blk2('event_whenflagclicked'), blk2('looks_hide'), blk2('looks_setsizeto', {'SIZE': N_(100)}),
     blk2('looks_gotofrontback', fields={'FRONT_BACK': ['front', None]}), H('init'),
     blk2('control_forever', {'SUBSTACK': S_([
         H('tick'),
         IF(H('hudDirty'), [proc_call(REDRAW, [], [])]),
         setv('hh s', R_(H('sfx'))),
         IF(blk2('operator_gt', {'OPERAND1': R_(var('hh s')), 'OPERAND2': N_(0)}), [
             blk2('sound_setvolumeto', {'VOLUME': R_(H('sfxVol'))}),
             menu_input('sound_play', 'sound_sounds_menu', 'SOUND_MENU', 'move', var('hh s')),
         ]),
     ])})], 0, 0)
HUD_COMMENT = {'c1': {'blockId': None, 'x': 0, 'y': 420, 'width': 420, 'height': 200, 'minimized': False,
    'text': 'HUD = the ONLY renderer (pen stamps from this one hidden sprite).\n'
            'Each frame: "frame tick" samples input and runs the menu engine (ext/hh2k_menu.js).\n'
            'If anything changed, "hud changed?" builds a draw list and this sprite stamps it in ONE warp pass.\n'
            'A static screen costs nothing. All text is pre-rendered SVG at shown size; costume numbers come from the draw list (no name lookups).\n'
            'Costume names are key@width; the engine reads widths once at load.'}}

# ---------------- stage + project ----------------
stage_lists = {'l_' + k: ['DATA ' + k, v] for k, v in DATA.items()}
twconfig = {'framerate': 60, 'runtimeOptions': {'maxClones': 300, 'miscLimits': True, 'fencing': True}, 'interpolation': False, 'turbo': False, 'hq': True, 'width': 640, 'height': 480}
stage = {'isStage': True, 'name': 'Stage', 'variables': {}, 'lists': stage_lists, 'broadcasts': {}, 'blocks': {},
         'comments': {'tw': {'blockId': None, 'x': 0, 'y': 0, 'width': 350, 'height': 170, 'minimized': False,
            'text': 'Configuration for https://turbowarp.org/\nYou can move, resize, and minimize this comment, but don\'t edit it by hand. This comment can be deleted to remove the stored settings.\n' + json.dumps(twconfig) + ' // _twconfig_'}},
         'currentCostume': 0, 'costumes': BACKDROPS,
         'sounds': [], 'volume': 100, 'layerOrder': 0, 'tempo': 60, 'videoTransparency': 50, 'videoState': 'on', 'textToSpeechLanguage': None}
hud = {'isStage': False, 'name': 'HUD', 'variables': {v: [k, 0] for k, v in VID.items()}, 'lists': {}, 'broadcasts': {}, 'blocks': blocks,
       'comments': HUD_COMMENT, 'currentCostume': 0, 'costumes': costumes, 'sounds': SOUNDS, 'volume': 100, 'layerOrder': 1, 'visible': False,
       'x': 0, 'y': 0, 'size': 100, 'direction': 90, 'draggable': False, 'rotationStyle': 'all around'}
project = {'targets': [stage, hud], 'monitors': [], 'extensions': ['pen', 'hh2kcore'], 'extensionURLs': {'hh2kcore': EXT_URL},
           'meta': {'semver': '3.0.0', 'vm': '0.2.0', 'agent': 'Heat Hoops 2K builder (Phase 1)'}}
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('project.json', json.dumps(project))
    for k, v in assets.items(): z.writestr(k, v)
print('wrote', OUT, os.path.getsize(OUT), 'bytes', len(costumes), 'costumes', len(BACKDROPS), 'backdrops', len(SOUNDS), 'sounds')
