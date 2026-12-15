# HEAT HOOPS 2K - project generator (Phase 2: court + movement, on the Phase 0/1 foundation).
# Builds a NEW project from scratch. The old .sb3 is never read or patched.
# Usage: python3 gen/build.py out/Heat_Hoops_2K_Phase4.sb3
import json, hashlib, zipfile, os, sys, itertools, base64, math, struct, io, wave
OUT = sys.argv[1] if len(sys.argv) > 1 else 'Heat_Hoops_2K_Phase4.sb3'
HERE = os.path.dirname(os.path.abspath(__file__))
CORE = open(os.path.join(HERE, '..', 'ext', 'hh2k_core.js')).read()
MENU = open(os.path.join(HERE, '..', 'ext', 'hh2k_menu.js')).read()
GAME = open(os.path.join(HERE, '..', 'ext', 'hh2k_game.js')).read()
assert '//@@MENU@@' in CORE and '//@@GAME@@' in CORE
SHOOT = open(os.path.join(HERE, '..', 'ext', 'hh2k_shoot.js')).read()
MATCH = open(os.path.join(HERE, '..', 'ext', 'hh2k_match.js')).read()
assert '//@@MATCH@@' in CORE
EXT_SRC = CORE.replace('//@@MENU@@', MENU).replace('//@@GAME@@', GAME).replace('//@@SHOOT@@', SHOOT).replace('//@@MATCH@@', MATCH)
sys.path.insert(0, HERE)
import teams as TM
LEAGUE_T, LEAGUE_P = TM.build_league()
EXT_URL = 'data:application/javascript;base64,' + base64.b64encode(EXT_SRC.encode()).decode()

# ======================= DATA FILES (one per system) =======================
# Menus: id|title|kind|items|back.  items = "LABEL>action;..."  actions: go:<screen>, soon:<phase>, profile:<n>, resume, quit
#        list screens use "opt:<key>" items (rows of DATA options). Tab screens list their tab screen ids.
MENUS = [
 ('splash', 'JOCKSTAR GAMES', 'splash', '', ''),
 ('title', 'HEAT HOOPS 2K', 'title', '', ''),
 ('profiles', 'SELECT PROFILE', 'profiles', 'PROFILE 1>profile:1;PROFILE 2>profile:2;PROFILE 3>profile:3', 'title'),
 ('home', 'HOME', 'tabs', 'tab_play;tab_career;tab_team;tab_nba;tab_online;tab_features;tab_settings', 'profiles'),
 ('tab_play', 'PLAY NOW', 'hub', 'PLAY NOW>go:teamsel;BLACKTOP>soon:7;CPU VS CPU>go:teamsel_cpu;FREE SHOOT>go:court;TEAM SELECT>go:teamsel;GAME OPTIONS>go:set_gameplay', 'home'),
 ('tab_career', 'MyCAREER', 'hub', 'MyCAREER>soon:6;MyPLAYER BUILDER>soon:6;THE CITY>soon:6;MyCOURT>soon:6;CAREER HISTORY>soon:6', 'home'),
 ('tab_team', 'MyTEAM', 'hub', 'MyTEAM>soon:8;PACKS>soon:8;LINEUP>soon:8;DOMINATION>soon:8;CHALLENGES>soon:8;COLLECTION>soon:8', 'home'),
 ('tab_nba', 'MyNBA', 'hub', 'MyNBA SEASON>soon:8;STANDINGS>soon:8;TRADES>soon:8;DRAFT>soon:8;PLAYOFFS>soon:8;STATS LEADERS>soon:8', 'home'),
 ('tab_online', 'ONLINE', 'hub', 'THE PARK>soon:7;THE REC>soon:7;3v3 QUEUE>soon:7;5v5 QUEUE>soon:7', 'home'),
 ('tab_features', 'FEATURES', 'hub', 'PRACTICE>go:court;PLAYER CARDS>soon:5;ROSTERS>go:rosters;BADGES>soon:5;CREDITS>soon:9', 'home'),
 ('tab_settings', 'SETTINGS', 'grid', 'OPTIONS / FEATURES>go:options', 'home'),
 ('options', 'Options / Features', 'cols', '#Options;Controls>go:set_controls;Gameplay>go:set_gameplay;Camera>go:set_camera;Audio>go:set_audio;Accessibility>go:set_access;#Roster;View Rosters>go:rosters;Team Select>go:teamsel;#Features;Practice>go:court;Player Cards>soon:5;Badges>soon:5;Credits>soon:9', 'home'),
 ('set_controls', 'CONTROLS', 'remap', '', 'home'),
 ('set_gameplay', 'GAMEPLAY', 'list', 'opt:difficulty;opt:quarter;opt:shot_meter;opt:meter_style;opt:auto_subs', 'home'),
 ('set_camera', 'CAMERA', 'list', 'opt:camera', 'home'),
 ('set_audio', 'AUDIO', 'list', 'opt:vol_master;opt:vol_music;opt:vol_sfx;opt:vol_comm', 'home'),
 ('set_access', 'ACCESSIBILITY', 'list', 'opt:reduced_motion', 'home'),
 ('pause', 'OPTIONS', 'pause', 'RESUME>resume;GAMEPLAY>go:set_gameplay;CONTROLS>go:set_controls;AUDIO>go:set_audio;QUIT TO TITLE>quit', ''),
 ('soon', 'COMING SOON', 'soon', '', ''),
 ('court', 'PRACTICE', 'game', '', 'home'),
 ('gpause', 'PAUSED', 'pause', 'RESUME>resume;CONTROLS>go:set_controls;CAMERA>go:set_camera;QUIT PRACTICE>leave', ''),
 # Phase 4: 5v5 game
 ('teamsel', 'SELECT TEAMS', 'teamsel', '', 'home'),
 ('teamsel_cpu', 'CPU VS CPU', 'teamsel', '', 'home'),
 ('versus', 'VERSUS', 'versus', '', 'home'),
 ('match', 'PLAY NOW', 'game', '', 'home'),
 ('mpause', 'PAUSED', 'pause', 'RESUME>resume;SUBSTITUTIONS>go:subs;BOX SCORE>go:box;CONTROLS>go:set_controls;QUIT GAME>leave', ''),
 ('subs', 'SUBSTITUTIONS', 'subs', '', 'home'),
 ('box', 'BOX SCORE', 'box', '', 'home'),
 ('endgame', 'FINAL', 'endgame', 'BOX SCORE>go:box;REMATCH>rematch;QUIT TO HOME>leave', 'home'),
 ('rosters', 'ROSTERS', 'rosters', '', 'home'),
]
# Court geometry: ONE file. gen/build.py draws the court from these numbers and the game engine reads the
# same rows (bounds, lines, hoops). Feet; origin = centre court; +x toward the right basket.
COURT = [
 ('px_per_ft', 10, 'fixed 1:1 art scale: art + rules both read this'), ('length_ft', 94, ''), ('width_ft', 50, ''),
 ('hoop_from_baseline_ft', 5.25, 'rim centre'), ('rim_radius_ft', 0.75, ''), ('backboard_from_baseline_ft', 4, ''),
 ('backboard_width_ft', 6, ''), ('three_arc_ft', 23.75, 'from rim centre'), ('three_corner_ft', 22, 'from the long axis'),
 ('three_corner_len_ft', 14, 'from baseline'), ('key_width_ft', 16, ''), ('ft_line_from_baseline_ft', 19, ''),
 ('ft_circle_radius_ft', 6, ''), ('restricted_radius_ft', 4, ''), ('center_circle_radius_ft', 6, ''), ('center_inner_radius_ft', 2, ''),
 ('apron_ft', 8, 'floor outside the lines players may step on'), ('arena_margin_ft', 16, 'apron + seats: camera limit'),
 ('line_px', 2, 'line thickness on screen'),
 # starting spots (x,y): home attacks the right basket
 ('spot_h1', '16,0', 'PG'), ('spot_h2', '26,17', 'SG'), ('spot_h3', '40,-21', 'SF'), ('spot_h4', '33,-9', 'PF'), ('spot_h5', '37,7', 'C'),
 ('spot_a1', '19,1', ''), ('spot_a2', '28,13', ''), ('spot_a3', '38,-17', ''), ('spot_a4', '35,-6', ''), ('spot_a5', '38.5,4.5', ''),
]
MOVEMENT = [   # 2K-style movement tuning (feet, seconds). Phase 5 scales these by player ratings.
 ('walk_fts', 10.5, 'top speed without sprint'), ('sprint_fts', 17.5, 'top sprint speed'), ('ball_mult', 0.92, 'speed with the ball'),
 ('accel', 30, 'ft/s2 speeding up'), ('sprint_accel', 22, 'ft/s2 speeding up while sprinting (heavier)'), ('decel', 45, 'ft/s2 stopping / reversing'),
 ('turn_dps', 900, 'facing turn rate'), ('sprint_turn_dps', 420, 'facing turn rate when sprinting (wider cuts)'),
 ('stamina_drain', 12, 'per second of sprint'), ('stamina_regen', 9, 'per second'), ('stamina_regen_delay', 0.8, 's after sprint stops'),
 ('tired_below', 30, 'sprint slows below this stamina'), ('gassed_recover', 30, 'after hitting 0 no sprint until this'),
 ('player_radius', 1.4, 'body circle (matches the 1.4x art)'), ('stride_ft', 1.6, 'ft per run-cycle frame'),
 ('dribble_hz_idle', 1.7, 'bounces per second standing'), ('dribble_hz_sprint', 2.8, 'bounces per second at full sprint'),
 ('dribble_height', 3.0, 'ft, hand height'), ('hand_forward_ft', 1.0, ''), ('hand_side_ft', 1.3, 'dribble hand to the right'),
 ('stick_deadzone', 0.25, 'radial, analog move'),
]
# Every shot type (Phase 3). meter_ms = time to fill; green_ms = half-width of the green window at 75 rating;
# base = make chance for a non-green release (x rating x coverage x timing); rating = which player rating drives it.
SHOTS = [
 ('jumper', 560, 45, 0.50, 'JUMPER', 'auto'), ('pullup', 520, 38, 0.44, 'PULL-UP', 'auto'), ('stepback', 560, 34, 0.40, 'STEP-BACK', 'auto'),
 ('fade', 560, 34, 0.42, 'FADEAWAY', 'mid'), ('layup', 420, 60, 0.62, 'LAYUP', 'layup'), ('euro', 440, 55, 0.58, 'EURO STEP', 'layup'),
 ('reverse', 440, 50, 0.55, 'REVERSE LAYUP', 'layup'), ('floater', 480, 40, 0.48, 'FLOATER', 'close'),
 ('dunk', 0, 0, 0.90, 'DUNK', 'dunk'), ('standdunk', 0, 0, 0.85, 'STANDING DUNK', 'dunk'), ('oop', 0, 0, 0.80, 'ALLEY-OOP', 'dunk'),
 ('ft', 700, 55, 0.70, 'FREE THROW', 'ft'),
 # cfg_* rows: shared rules (value in the meter_ms column)
 ('cfg_target', 0.86, 0, 0, 'green window centre as a share of the fill', ''), ('cfg_pumpfake_ms', 120, 0, 0, 'release sooner = pump fake', ''),
 ('cfg_good_x', 2.2, 0, 0, 'GOOD = within this many windows', ''), ('cfg_slight_x', 4, 0, 0, 'SLIGHTLY early/late = within this many', ''),
 ('cfg_slight_p', 0.55, 0, 0, 'make % multiplier when slightly off', ''), ('cfg_very_p', 0.15, 0, 0, 'make % multiplier when very off', ''),
 ('cfg_meteroff_bonus', 1.2, 0, 0, 'bigger window with the meter OFF', ''),
 ('cfg_cov_wide', 10, 0, 0, 'ft: wide open beyond', ''), ('cfg_cov_open', 6, 0, 0, 'ft: open beyond', ''), ('cfg_cov_light', 4, 0, 0, 'ft: lightly contested beyond', ''),
 ('cfg_cov_heavy', 2.5, 0, 0, 'ft: heavily contested beyond, smothered closer', ''),
 ('cfg_covp_0', 1.08, 0, 0, 'make % x wide open', ''), ('cfg_covp_1', 1.0, 0, 0, 'open', ''), ('cfg_covp_2', 0.85, 0, 0, 'lightly', ''), ('cfg_covp_3', 0.62, 0, 0, 'heavily', ''), ('cfg_covp_4', 0.40, 0, 0, 'smothered', ''),
 ('cfg_covw_0', 1.15, 0, 0, 'green window x wide open', ''), ('cfg_covw_1', 1.0, 0, 0, 'open', ''), ('cfg_covw_2', 0.8, 0, 0, 'lightly', ''), ('cfg_covw_3', 0.55, 0, 0, 'heavily', ''), ('cfg_covw_4', 0.35, 0, 0, 'smothered', ''),
]
MOVES = [   # right-stick dribble moves: ms = length at 75 handle, burst = ft/s of the move, stamina cost
 ('crossover', 380, 14, 2, 'CROSSOVER'), ('inout', 360, 10, 1.5, 'IN-AND-OUT'), ('btl', 420, 6, 1.5, 'BETWEEN THE LEGS'),
 ('btb', 420, 12, 2, 'BEHIND THE BACK'), ('hesi', 480, 14, 1.5, 'HESITATION'), ('spin', 520, 13, 3, 'SPIN MOVE'), ('stepback', 420, 16, 2.5, 'STEP-BACK'),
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
 ('auto_subs', 'AUTO SUBSTITUTIONS', 'ON;OFF', 0),
]
ACTIONS = ['MOVE_UP','MOVE_DOWN','MOVE_LEFT','MOVE_RIGHT','SPRINT','SHOOT','PASS','LOB','BOUNCE','DRIB_UP','DRIB_DOWN',
           'DRIB_LEFT','DRIB_RIGHT','POST_UP','CALL_PLAY','ICON_PASS','PAUSE','MENU_UP','MENU_DOWN','MENU_LEFT','MENU_RIGHT',
           'CONFIRM','BACK','TAB_LEFT','TAB_RIGHT']
CONTROL_LABELS = {'MOVE_UP':'MOVE UP','MOVE_DOWN':'MOVE DOWN','MOVE_LEFT':'MOVE LEFT','MOVE_RIGHT':'MOVE RIGHT','SPRINT':'SPRINT',
 'SHOOT':'SHOOT / STEAL','PASS':'PASS','LOB':'LOB PASS','BOUNCE':'BOUNCE PASS','DRIB_UP':'DRIBBLE MOVE UP','DRIB_DOWN':'DRIBBLE MOVE DOWN',
 'DRIB_LEFT':'DRIBBLE MOVE LEFT','DRIB_RIGHT':'DRIBBLE MOVE RIGHT','POST_UP':'POST UP / INTENSE D','CALL_PLAY':'CALL PLAY',
 'ICON_PASS':'ICON PASS','PAUSE':'PAUSE / OPTIONS','MENU_UP':'MENU UP','MENU_DOWN':'MENU DOWN','MENU_LEFT':'MENU LEFT',
 'MENU_RIGHT':'MENU RIGHT','CONFIRM':'MENU SELECT','BACK':'MENU BACK','TAB_LEFT':'MENU TAB LEFT','TAB_RIGHT':'MENU TAB RIGHT'}
# 5v5 rules + tuning (Phase 4). NBA numbers where the NBA has one; the rest is feel tuning.
RULES = [
 ('shot_clock', 24, 's'), ('shot_clock_oreb', 14, 's after an offensive rebound off the rim'), ('foul_reset', 14, 's: a defensive foul resets the shot clock to at least this'),
 ('backcourt_s', 8, 's to cross half court'), ('three_sec', 3, 's in the lane (offense; defense not guarding = technical)'), ('d3_guard', 6, 'ft: within this of an opponent = guarding'),
 ('bonus', 5, 'team fouls in a quarter before free throws'), ('bonus_ot', 4, 'team fouls in an overtime before free throws'), ('foul_out', 6, 'personal fouls'),
 ('ot_min', 5, 'overtime minutes (or the quarter length if shorter)'),
 ('pass_chest', 46, 'ft/s'), ('pass_bounce', 34, 'ft/s'), ('pass_lob', 28, 'ft/s'), ('lob_apex', 13, 'ft'),
 ('int_lane', 2.4, 'ft from the passing lane a defender can jump it'), ('int_base', 0.22, 'interception chance at the lane centre'),
 ('steal_base', 0.11, 'steal chance on a reach at equal ratings'), ('reach_foul', 0.22, 'foul chance on a failed reach'), ('ai_steal_try', 0.10, 'CPU reach per think when guarding the ball'),
 ('block_jumper', 0.035, 'base block chance on a contested jumper'), ('block_inside', 0.10, 'base block chance at the rim'),
 ('foul_inside', 0.11, 'shooting foul chance at the rim (heavily contested)'), ('foul_jumper', 0.03, 'shooting foul chance on a jumper'), ('charge_p', 0.12, 'charge on a full-speed collision'),
 ('ai_ft_sigma', 1.15, 'CPU free throw timing spread vs a jumper'),
 ('en_drain', 0.045, 'energy per s on court (12 min quarters; scaled)'), ('en_sprint', 0.12, 'extra energy per s sprinting'), ('en_rest', 0.09, 'energy per s on the bench'),
 ('en_break', 15, 'energy back between quarters'), ('en_half', 35, 'energy back at halftime'),
 ('sub_out', 60, 'auto-sub a player below this energy'), ('sub_in', 80, 'bench player ready at this energy'), ('sub_back', 90, 'starter returns at this energy'),
 ('made_s', 1.2, 's after a make before the throw-in'), ('dead_s', 1.6, 's whistle to setup'), ('inbound_s', 0.9, 's before the throw-in pass'),
 ('ft_s', 1.4, 's before each free throw'), ('break_s', 2.6, 's between periods'), ('final_s', 3.0, 's on FINAL before the end screen'),
]
# Home hero + sub-menu ("hub") copy: extra DATA menus fields (v3) keyed by screen id, appended to that row.
# tag = red "A | B | C" line (mixed case, drawn condensed like refs 6/7), desc = one-line hero text, color = sub-menu panel colour,
# idesc = one description per item, in the row's item order (';'-separated).
MENU_EXTRA = {
 'tab_play': ('Quick Play | CPU vs CPU | Free Shoot', 'Jump into a 5v5 game with any of the 30 teams.', '#8c8a10',
   'Pick two teams and tip off a full 5v5 game right now.;Street 3v3 on the blacktop. Winners stay on.;'
   'Sit back and watch two CPU teams play it out.;Shoot around on an empty court. No clock, no defense.;'
   'Choose the matchup: home and away, any two teams.;Difficulty, quarter length, shot meter and subs.'),
 'tab_career': ('Your Player | Your Story | Your City', 'Create a player and take him from rookie to legend.', '#1d4fb8',
   'Play your career game by game and build your legacy.;Build your player: position, height, ratings, style.;'
   'The open-world hub: courts, shops and the crowd.;Your own private court to run and practice on.;'
   'Every season, award and record of your career.'),
 'tab_team': ('Collect | Build | Compete', 'Open packs, collect cards and build a dream team.', '#1f8a3a',
   'Build a lineup from cards and play for rewards.;Open packs to add new player cards to your club.;'
   'Set your starting five and your rotation.;Beat every team in the league to earn stars.;'
   'Daily and weekly goals with card rewards.;Every card you own, sorted and searchable.'),
 'tab_nba': ('Run a Team | Trade | Draft | Win', 'Take control of a franchise and chase the title.', '#b0182c',
   'Run a team through a full season of games.;Where every team stands in the race.;'
   'Swap players with the other 29 teams.;Scout and pick the next class of rookies.;'
   'Sixteen teams, four rounds, one trophy.;The best players in every stat.'),
 'tab_online': ('The Park | The Rec | Ranked', 'Play with and against other players online.', '#6a2bb8',
   'Pick-up games on the street courts.;Organised 5v5 with a full team of players.;'
   'Quick 3v3 matchmaking.;Full 5v5 matchmaking.'),
 'tab_features': ('Practice | Rosters | Cards', 'Practice, browse the rosters and dig into the extras.', '#0f8f8f',
   'Free practice on the court: moves, shots, free throws.;Player cards with ratings and badges.;'
   'All 30 teams and their 300 players.;Every badge and what it does.;The people who made Heat Hoops 2K.'),
 'tab_settings': ('Controls | Gameplay | Audio', 'Set up the controls, the game and the sound your way.', '#4a5266',
   'Controls, gameplay, camera, audio, accessibility, rosters and more.'),
 # Pause menus (kind 'pause'): only idesc is used - one line per item for the detail block right of the red panel
 # (yellow title + this line + yellow pill). tag / desc / color stay empty.
 'pause': ('', '', '',
   'Close this menu and pick up where you left off.;Difficulty, quarter length, shot meter and subs.;'
   'Remap every action for keyboard and controller.;Master, music, effects and commentary volume.;'
   'Back to the title screen. Your save is kept.'),
 'gpause': ('', '', '',
   'Back on the court, right where you stopped.;Remap every action for keyboard and controller.;'
   'Choose the camera preset for the court.;Leave the court and return to Home.'),
 'mpause': ('', '', '',
   'Back to the game, right where you stopped.;Swap players in and out of your lineup.;'
   'Points, rebounds, assists and more for both teams.;Remap every action for keyboard and controller.;'
   'Leave this game and return to Home.'),
}
PFIELDS = ['team', 'slot', 'first', 'last', 'pos', 'num', 'ovr', 'close', 'mid', 'three', 'layup', 'dunk', 'ft', 'handle', 'pass', 'speed', 'def', 'steal', 'block', 'reb', 'height_in', 'skin', 'arch']
for _p in LEAGUE_P: _p['pass'] = _p['pass_']; _p['def'] = _p['defense']; _p['height_in'] = _p['height']; _p['last'] = _p['last'].upper()
PKEYS = PFIELDS
DATA = {
 'court': ['#v1|value|note'] + ['%s|%s|%s' % r for r in COURT],
 'movement': ['#v1|value|note'] + ['%s|%s|%s' % r for r in MOVEMENT],
 'teams': ['#v2|city|name|abbr|color1|color2|emblem|shape|arena|ovr'] +
          ['t%d|%s|%s|%s|%s|%s|%s|%s|%s|%d' % (t['id'], t['city'], t['name'], t['abbr'], t['c1'], t['c2'], t['emblem'], t['shape'], t['arena'], t['ovr']) for t in LEAGUE_T],
 'players': ['#v3|' + '|'.join(PFIELDS), 'prac1|-1|0|PRACTICE|PLAYER|PG|0|75|75|75|75|75|75|75|75|75|75|75|75|75|75|75|74|0|FLOOR GENERAL'] +
            [p['key'] + '|' + '|'.join(str(p[k]) for k in PKEYS) for p in LEAGUE_P],   # v3: 30 rosters + every rating the game reads
 'rules': ['#v1|value|note'] + ['%s|%s|%s' % r for r in RULES],
 'shots': ['#v1|meter_ms|green_ms|base|label|rating'] + ['%s|%s|%s|%s|%s|%s' % r for r in SHOTS],
 'moves': ['#v1|ms|burst|stamina|label'] + ['%s|%s|%s|%s|%s' % r for r in MOVES],
 'badges': ['#v1|name|category|tiers'], 'anims': ['#v1|costume_base|frames|fps'],
 'menus': ['#v3|title|kind|items|back|tag|desc|color|idesc'] + ['|'.join(r + MENU_EXTRA.get(r[0], ())) for r in MENUS],   # v3: + hero/sub-menu copy (older rows simply omit the new fields)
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
sys.path.insert(0, HERE)
import vtext
_FONTS = {}
FONT_FILE = os.path.join(HERE, 'fonts', 'scratch-sans-serif.woff2')
def text_w(text, size):
    f = _FONTS.get(size) or _FONTS.setdefault(size, ImageFont.truetype(FONT_FILE, size))
    return int(math.ceil(f.getlength(text) * 1.04))   # +4% for the browser's synthetic bold
costumes = []; KEYS = set()
SKIP = tuple(x for x in os.environ.get('HH_SKIP', '').split(',') if x)
def costume(key, svg_body, w, h, cx, cy):
    """Register a costume. Name = key@width so the extension learns widths at load without the renderer."""
    assert key not in KEYS, key
    KEYS.add(key)
    if SKIP and key.startswith(SKIP): return     # profiling aid: HH_SKIP=prefix1,prefix2 leaves groups out
    svg_body = vtext.outline(svg_body)           # text -> vector paths (no font inlined per costume)
    s = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{svg_body}</svg>'
    md5 = add_asset(s, 'svg')
    costumes.append({'name': f'{key}@{w}', 'dataFormat': 'svg', 'assetId': md5, 'md5ext': md5 + '.svg', 'rotationCenterX': cx, 'rotationCenterY': cy})
# Text styles: key prefix -> (font px, colour, align, weight, italic)
STY = {
 'tab': (14, '#ffffff', 'mid', 'bold'), 'tabd': (14, '#8b93a7', 'mid', 'bold'),
 'th': (30, '#ffffff', 'start', 'bold'), 'tl': (16, '#ffffff', 'start', 'bold'),  # th/tl shrink to fit (FIT)
 'row': (18, '#ffffff', 'start', 'bold'), 'rs': (15, '#ffffff', 'start', 'bold'), 'val': (18, '#ffffff', 'mid', 'bold'),
 'colh': (12, '#8b93a7', 'mid', 'bold'), 'cellmsg': (12, '#000000', 'mid', 'bold'),
 'hint': (12, '#c9ccd4', 'start', 'bold'),
 'rowk': (18, '#000000', 'start', 'bold'), 'valk': (18, '#000000', 'mid', 'bold'), 'rsk': (15, '#000000', 'start', 'bold'),  # black-on-yellow (selected row)
 'pl': (18, '#ffffff', 'start', 'bold'), 'ply': (18, '#EEF000', 'start', 'bold'),   # pause panel items
 'ttl': (24, '#ffffff', 'start', 'bold'), 'ttl2': (24, '#ffffff', 'mid', 'bold'),
 'big': (34, '#ffffff', 'mid', 'bold'), 'mid': (20, '#c7ccd8', 'mid', 'bold'), 'subm': (14, '#ff7a1a', 'mid', 'bold'),
 'pn': (24, '#ffffff', 'mid', 'bold'), 'pr': (18, '#ffffff', 'mid', 'bold'), 'ps': (18, '#ffffff', 'mid', 'bold'),
 'ver': (11, '#6d7488', 'end', 'bold'), 'ml': (10, '#7CFC8A', 'start', 'bold'),   # ml: frame meter (F3), compact top-right box
}
FIT = {'th': 268, 'tl': 124, 'big': 400, 'pn': 160}   # max text width in px; the font steps down until it fits
# Colour variants that share ONE costume (load time: every costume is one SVG image decode at load, ~4-5 ms each).
# alias style -> (base style, brightness). The engine stamps the base costume with Scratch's brightness effect
# (hh2k_menu.js TINT, same table): -100 maps every pixel's colour to black, +100 to white, alpha untouched, so
# white -> black (and yellow -> white) text is pixel-exact, anti-aliased edges included. Only styles that differ
# in colour alone (same size, weight, alignment) can share.
TINT = {'rowk': ('row', -100), 'valk': ('val', -100), 'rsk': ('rs', -100), 'prk': ('pr', -100)}
def label(style, text):
    """(svg body, w, h, cx, cy) of a text label (style from STY), without registering a costume. T() registers it;
    bake() places it inside a bigger costume at the exact spot it would be stamped."""
    size, col, align, weight = STY[style]
    while style in FIT and size > 10 and text_w(text, size) > FIT[style]: size -= 1
    w = text_w(text, size) + 6; h = int(size * 1.45)
    x, anchor, cx = {'mid': (w / 2, 'middle', w / 2), 'start': (3, 'start', 3), 'end': (w - 3, 'end', w - 3)}[align]
    body = (f'<text x="{x}" y="{h * 0.73:.1f}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{col}" text-anchor="{anchor}">{esc(text)}</text>')
    return body, w, h, cx, h / 2
def T(style, text):
    key = style + ':' + text
    if key in KEYS: return
    if style in TINT: KEYS.add(key); return       # drawn with the base style's costume + brightness (TINT)
    body, w, h, cx, cy = label(style, text)
    costume(key, body, w, h, cx, cy)
def _n(v): return ('%.3f' % v).rstrip('0').rstrip('.')
def bake(parts, X, Y, key):
    """Register ONE costume holding several stamps' art. parts = [(body, w, h, cx, cy, sx, sy[, clip])]: a part's
    rotation centre would have been stamped at stage (sx, sy) (after the engine's rounding); the new costume is
    stamped at stage (X, Y). Each part keeps its exact stage position; clip=True cuts it to its old w x h box (art
    that overflowed its own costume, e.g. a pill glow, was clipped there). Pixels match the separate stamps exactly
    when every part's costume edge sat on the same sub-pixel offset (labels with an odd height or a centred odd
    width sit on half pixels and were resampled): the merged costume takes that offset per axis. Where the parts
    disagree it takes whole pixels, and the half-pixel parts are drawn at their exact spot, crisp instead of
    resampled (a sub-pixel anti-aliasing difference). Returns the costume's (w, h, cx, cy)."""
    L = min(q[5] - q[3] for q in parts); R = max(q[5] - q[3] + q[1] for q in parts)
    Tp = max(q[6] + q[4] for q in parts); B = min(q[6] + q[4] - q[2] for q in parts)
    ox = {(q[5] - q[3]) % 1 for q in parts}; oy = {(q[6] + q[4]) % 1 for q in parts}
    fx = ox.pop() if len(ox) == 1 else 0; fy = oy.pop() if len(oy) == 1 else 0
    L = math.floor(L - fx) + fx; Tp = math.ceil(Tp - fy) + fy                    # costume edges on that offset
    W_, H_ = math.ceil(R - L), math.ceil(Tp - B)
    CX, CY = X - L, Tp - Y
    body = ''
    for i, (b, w, h, cx, cy, sx, sy, *clip) in enumerate(parts):
        tx, ty = _n(sx - cx - L), _n(Tp - sy - cy)
        g = f'<g transform="translate({tx} {ty})">{b}</g>'
        if clip and clip[0]:   # clip box in costume coordinates, on an untransformed group: Scratch's SVG loader pushes
            # group transforms down onto the shapes, which would leave a clip on a transformed group misplaced
            g = f'<clipPath id="bk{i}"><rect x="{tx}" y="{ty}" width="{w}" height="{h}"/></clipPath><g clip-path="url(#bk{i})">{g}</g>'
        body += g
    costume(key, body, W_, H_, CX, CY)
    return W_, H_, CX, CY
def at(style, text, sx, sy):
    """A label as a bake() part, its rotation centre stamped at stage (sx, sy)."""
    return label(style, text) + (sx, sy)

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
def frame(key, w, h, rx=8):
    pad = 4; W_, H_ = w + pad * 2, h + pad * 2
    costume(key, f'<rect x="1.5" y="1.5" width="{W_ - 3}" height="{H_ - 3}" rx="{rx}" fill="none" stroke="#ffffff" stroke-width="3"/>', W_, H_, W_ / 2, H_ / 2)
# Profile card (180x280, centre = rotation centre): avatar disc with a rim-lit head-and-shoulders silhouette in the
# upper half; the engine stamps name / status / LAST USED below it (PROF_* in hh2k_menu.js).
costume('prof:bg', '<defs><linearGradient id="cg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a2a33"/><stop offset="1" stop-color="#1a1a20"/></linearGradient>'
        '<radialGradient id="av" cx="0.5" cy="0.4" r="0.6"><stop offset="0" stop-color="#3c3c48"/><stop offset="1" stop-color="#202027"/></radialGradient></defs>'
        '<rect width="180" height="280" rx="3" fill="url(#cg)"/><rect width="180" height="1" fill="#ffffff" fill-opacity="0.18"/>'
        '<rect y="274" width="180" height="6" fill="#3a3a44"/>'
        '<circle cx="90" cy="88" r="50" fill="url(#av)" stroke="#4a4a56" stroke-width="2"/>'
        '<g transform="translate(90 88)"><circle cx="-1.2" cy="-14" r="17" fill="#ffffff" fill-opacity="0.55"/><circle cx="1.2" cy="-14" r="17" fill="#ff7a1a" fill-opacity="0.55"/>'
        '<circle cy="-14" r="16" fill="#121318"/>'
        '<path d="M-31 36 C-31 14 -18 6 0 6 C18 6 31 14 31 36 Z" fill="#121318" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.2"/></g>',
        180, 280, 90, 140)
costume('frame:profy', '<rect x="2" y="2" width="184" height="284" rx="3" fill="none" stroke="#EEF000" stroke-width="4"/>', 188, 288, 94, 144)
# 2K26 list look: rows are dark slabs; the selected row is a solid 2K-yellow slab (it slides) with black text.
rect('rowbg', 560, 34, '#26262e', rx=2); rect('rowbg:f', 560, 34, '#EEF000', rx=2)
rect('rowbg:s', 560, 30, '#26262e', rx=2); rect('rowbg:sf', 560, 30, '#EEF000', rx=2)   # remap rows (36 px pitch)
costume('cellframe', '<rect x="1.5" y="1.5" width="111" height="27" rx="5" fill="none" stroke="#000000" stroke-width="3"/>', 114, 30, 57, 15)
# pause: left vertical translucent panel (refs 2/3) + a sliding yellow marker beside the selected item
costume('panel:pause', '<defs><linearGradient id="pp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#a3121f" stop-opacity="0.92"/>'
        '<stop offset="1" stop-color="#4a0710" stop-opacity="0.92"/></linearGradient></defs><rect width="210" height="480" fill="url(#pp)"/>'
        '<rect x="208" width="2" height="480" fill="#ffffff" fill-opacity="0.12"/>', 210, 480, 0, 240)
rect('pmark', 4, 22, '#EEF000', rx=1)
rect('panel:soon', 440, 200, '#26262e', rx=2, extra='<rect x="0" y="0" width="440" height="5" fill="#EEF000"/>')
rect('dim', 640, 480, '#000000', rx=0, opacity=0.7)   # pause: the screen below stays visible but never competes with the menu
# pause: the red panel casts a soft dark band to its right, so the detail block (title / line / pill) never sits on
# bright court or hero text while the far right of the screen stays visible
costume('pshade', '<defs><linearGradient id="ps" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#000" stop-opacity="0.9"/>'
        '<stop offset="0.62" stop-color="#000" stop-opacity="0.82"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient></defs>'
        '<rect width="430" height="480" fill="url(#ps)"/>', 430, 480, 0, 240)
rect('blackout', 640, 480, '#000000', rx=0)   # covers the stage while each backdrop is warmed once at boot
rect('mstrip', 232, 30, '#000000', rx=4, opacity=0.55)   # frame meter (F3, off by default): two rows in the top-right corner
costume('arrL', tri(9, 11, 8, 270, '#000000'), 18, 22, 9, 11)     # only drawn on the yellow (selected) row
costume('arrR', tri(9, 11, 8, 90, '#000000'), 18, 22, 9, 11)
costume('arrRd', tri(9, 11, 7, 90, '#8b8b96'), 18, 22, 9, 11)     # 'opens a screen' arrow on dark rows
costume('tarrL', tri(9, 11, 8, 270, '#EEF000'), 18, 22, 9, 11); costume('tarrR', tri(9, 11, 8, 90, '#EEF000'), 18, 22, 9, 11)   # team select (dark cards)
costume('scr:up', tri(9, 9, 7, 0, '#8b93a7'), 18, 18, 9, 9)
costume('scr:down', tri(9, 9, 7, 180, '#8b93a7'), 18, 18, 9, 9)
for d in '0123456789':   # meter digits: 10 px, 6 px advance ('.' 4 px), stamped one by one
    costume('m' + d, f'<text x="3" y="10.5" font-family="{FONT}" font-size="10" font-weight="bold" fill="#7CFC8A" text-anchor="middle">{d}</text>', 6, 14, 3, 7)
costume('m.', f'<text x="2" y="10.5" font-family="{FONT}" font-size="10" font-weight="bold" fill="#7CFC8A" text-anchor="middle">.</text>', 4, 14, 2, 7)

# ---- 2K26 home hero + sub-menu ("hub") art (refs 2/5/6/7). One costume per hero / per item detail (text, tag
# line, pill and the panel-foot logo-text baked together), so a whole screen is a handful of stamps. Layout
# numbers are shared with hh2k_menu.js (HERO_* / HUB_* / DET_* / PILL_*): the engine stamps the confirm chip
# into the pill's slot. Left text edges shared by the 2K26 screens (px from the screen's left edge):
# EDGE_A = 24: logo, tab row (Q chip), Options title block; EDGE_B = 48: hero, sub-menu panel title + list,
# Options column 1, bottom hint chips.
YEL, RED = '#EEF000', '#E8334A'
EDGE_A, EDGE_B = 24, 48
def DISP(label):
    """2K26 menus use mixed case ('Play Now', 'MyCAREER', 'CPU vs CPU'). Display only: keys keep the data label."""
    out = []
    for w_ in label.split(' '):
        if w_.startswith('My') or w_ in ('CPU', 'NBA', 'HUD', '2K', '/') or any(c.isdigit() for c in w_): out.append(w_)
        elif w_ == 'VS': out.append('vs')
        else: out.append(w_[:1] + w_[1:].lower())
    return ' '.join(out)
def wrap(text, size, maxw):
    out, cur = [], ''
    for w_ in text.split(' '):
        t = (cur + ' ' + w_).strip()
        if cur and text_w(t, size) > maxw: out.append(cur); cur = w_
        else: cur = t
    return out + ([cur] if cur else [])
def ttext(x, y, size, fill, text, weight='bold', anchor='start', italic=False):
    it = ' font-style="italic"' if italic else ''
    return f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{it}>{esc(text)}</text>'
def htext(x, y, size, fill, text, heavy=0.0, cond=1.0, anchor='start'):
    """Display text: heavy = extra outline in px over the synthetic bold (2K's black weight); cond = horizontal
    scale (condensed, like the ref 6/7 tag line). Plain bold is one <text> (outlined by vtext); heavy text is emitted
    as ONE vector path whose stroke = bold + heavy (vtext would draw a same-colour outline path under an identical
    bold path: same pixels, twice the bytes)."""
    if heavy:
        d, _ = vtext.text_path_d(text, x if cond == 1.0 else 0, y if cond == 1.0 else 0, size, anchor)
        p = (f'<path d="{d}" fill="{fill}" stroke="{fill}" stroke-width="{vtext._fmt(heavy + vtext.bold_width(size))}"'
             ' stroke-linejoin="round"/>')
        return p if cond == 1.0 else f'<g transform="translate({x} {y}) scale({cond} 1)">{p}</g>'
    a = f'font-family="{FONT}" font-size="{size}" font-weight="bold" fill="{fill}" text-anchor="{anchor}"'
    if cond == 1.0: return f'<text x="{x}" y="{y}" {a}>{esc(text)}</text>'
    return f'<text x="0" y="0" {a} transform="translate({x} {y}) scale({cond} 1)">{esc(text)}</text>'
def hw(text, size, heavy=0.0, cond=1.0): return (text_w(text, size) + heavy) * cond
def adv(text, size, heavy=0.0, cond=1.0):
    """Drawn width of htext(): glyph advances (as vtext lays them out) + the bold/heavy outline, x cond."""
    return (vtext.text_path_d(text, 0, 0, size)[1] + vtext.bold_width(size) + heavy) * cond
# Pill "(chip) Enter X" (refs 2/5/6/7): rounded, lit top edge, darker lip, soft glow, dark label. The engine stamps
# the confirm chip centred in a CHIP_SLOT px slot at (PILL_CX, PILL_CY) from the pill's top-left: a compact 16 px tall
# chip ('pc:' + chip key: Enter / Space as small vector key-caps, pad A/B/X/Y as 16 px buttons) for the default confirm
# inputs. Any other binding uses its normal chip when it fits the slot, else the pill shows no chip (the hint bar has it).
def _cchip(key, w, inner, shape):
    costume('pc:' + key, shape + inner, w, 16, w / 2, 8)
_CAP = '<rect x="0.5" y="0.5" width="21" height="15" rx="3" fill="#f2f4f8" stroke="#8d96a8" stroke-width="0.8"/>'
_RET = '<path d="M15.5 3.5 V9 H8.5" fill="none" stroke="#11151f" stroke-width="1.6" stroke-linejoin="round"/><polygon points="5.5,9 9,6 9,12" fill="#11151f"/>'
for _code in ('Enter', 'NumpadEnter'): _cchip('k:' + _code, 22, _RET, _CAP)
_cchip('k:Space', 22, '<path d="M6 6.5 V10 H16 V6.5" fill="none" stroke="#11151f" stroke-width="1.6" stroke-linejoin="round"/>', _CAP)
for _b, (_l, _c) in FACE.items():
    _cchip(f'p:{_b}', 16, f'<text x="8" y="11.6" font-family="{FONT}" font-size="10" font-weight="bold" fill="#ffffff" text-anchor="middle">{_l}</text>',
           f'<circle cx="8" cy="8" r="7.5" fill="{_c}" stroke="#ffffff" stroke-opacity="0.55" stroke-width="0.8"/>')
CHIP_SLOT = 22
PILL_H, PILL_CX, PILL_CY = 24, 6 + CHIP_SLOT / 2, 11
PILL_STY = {RED: ('#f4586c', '#e2304a', '#a8172b', '#1c0408'), YEL: ('#f8ff4a', '#e3e600', '#8f9100', '#111111')}
def pill_svg(x, y, label, bg):
    top, bot, lip, fg = PILL_STY[bg]
    h = PILL_H; r = h / 2; w = 6 + CHIP_SLOT + 6 + text_w(label, 12) + 12
    svg = (f'<defs><linearGradient id="pg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bot}"/></linearGradient></defs>'
           f'<rect x="{x - 2}" y="{y - 1}" width="{w + 4}" height="{h + 4}" rx="{r + 2}" fill="{bg}" fill-opacity="0.16"/>'
           f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{lip}"/>'
           f'<rect x="{x}" y="{y}" width="{w}" height="{h - 2.5}" rx="{r - 1}" fill="url(#pg)"/>'
           f'<rect x="{x + r * 0.7:.1f}" y="{y + 1.4}" width="{w - r * 1.4:.1f}" height="1.1" rx="0.55" fill="#ffffff" fill-opacity="0.45"/>'
           + ttext(x + 6 + CHIP_SLOT + 6, y + 15, 12, fg, label))
    return svg, w
def tagline(x, y, tag, size=14, cond=0.8, heavy=0.7, gap=9):
    """Red condensed tag line 'A | B | C' (refs 6/7): heavy condensed segments joined by thin bars."""
    out, cx = '', x
    for i, sg in enumerate(s.strip() for s in tag.split('|')):
        if i:
            cx += gap; out += f'<rect x="{cx:.1f}" y="{y - size * 0.68:.1f}" width="1.5" height="{size * 0.78:.1f}" fill="{RED}"/>'; cx += 1.5 + gap
        out += htext(round(cx, 1), y, size, RED, sg, heavy=heavy, cond=cond); cx += adv(sg, size, heavy, cond)
    return out, cx - x
HERO_PILL, HERO_WRAP = 107, 290   # pill top below the hero origin (engine HERO_PILL); description wrap width (ref ~285 px)
def hero_art(tid):
    """Home hero (refs 6/7): heavy white title, red condensed tag line, white description (<= 2 lines), red
    'Enter X' pill at a fixed spot whatever the description length. Origin = top-left; title cap top 5 px below."""
    title = DISP(SCR[tid][1]); tag, desc = MENU_EXTRA[tid][0], MENU_EXTRA[tid][1]
    body = htext(1, 22, 24, '#ffffff', title, heavy=1.0)
    tl, tw_ = tagline(1, 44, tag)
    lines = wrap(desc, 12, HERO_WRAP)[:2]
    body += tl + ''.join(ttext(1, 64 + 17 * i, 12, '#ffffff', l, weight='normal') for i, l in enumerate(lines))
    pb, pw = pill_svg(0, HERO_PILL, 'Enter ' + title, RED)
    w = math.ceil(max(hw(title, 24, 1.0), tw_, max(text_w(l, 12) for l in lines), pw) + 6)
    costume('hero:' + tid, body + pb, w, HERO_PILL + PILL_H + 4, 0, 0)
# Sub-menu (refs 2/3/5): a translucent coloured panel (x 31..200, full height, dark strip on its left) with the
# mode logo-text at the top; the list (white, selected yellow + a sliding marker) at EDGE_B; the detail block
# (yellow title on the list's row grid, white text, yellow pill) straddles the panel edge like the refs; the
# selected item's logo-text sits at the panel foot (ref 2 'THE PLAYOFFS', ref 5 'QUICK PLAY'; our own names
# and styling). The logo-text is baked into the item's detail costume: no extra costume, no extra stamp.
HUB_PX0, HUB_PX1 = 31, 200
DET_SX, DET_OX, DET_PILL = 180, 150, 116     # detail left edge (screen px); content offset in the costume; pill top (ref 2: title to pill ~117 px)
DET_LOGO_R, DET_LOGO_Y = 186, 227            # logo-text right edge (screen px) / top below the detail origin
# Stage positions shared with hh2k_menu.js (asserted below): the sub-menu list (HUB_X/HUB_Y0/HUB_DY) and the detail
# costume's stamp point (DET_X/DET_Y). The list labels are baked into each item's detail costume (load time: one
# costume per selection instead of a white + a yellow label per item), at the exact spots they were stamped.
HUB_X, HUB_Y0, HUB_DY, DET_X, DET_Y = EDGE_B - 320, 116, 30, DET_SX - 320, 67
HUB_PANELS = {}   # tab id -> panel SVG; each becomes its own stage backdrop on top of the arena art
def _mix(c, k):
    c = c.lstrip('#'); return '#' + ''.join(f'{int(int(c[i:i + 2], 16) * k):02x}' for i in (0, 2, 4))
def _split2(t):
    """'PLAY NOW' -> ('PLAY', 'NOW'); 'MyCAREER' -> ('My', 'CAREER'); one word -> ('', word)."""
    ws = t.split(' ')
    if len(ws) > 1: return ' '.join(ws[:-1]), ws[-1]
    return ('My', t[2:]) if t.startswith('My') and len(t) > 2 else ('', t)
def hub_logo(x, y, title, maxw):
    """Panel-top mode logo-text (ref 5 'PLAY NOW', ref 3 'LEARN 2K'): heavy, slightly condensed, white + yellow."""
    a, b = _split2(title); sp = ' ' if ' ' in title else ''
    size = 26
    while size > 14 and adv(a + sp + b, size, 1.2, 0.92) > maxw: size -= 1
    out = htext(x, y, size, '#ffffff', a, heavy=1.2, cond=0.92) if a else ''
    bx = x + vtext.text_path_d(a + sp, 0, 0, size)[1] * 0.92   # the second part continues the line (same advance as one text)
    return out + htext(round(bx, 1), y, size, YEL if a else '#ffffff', b, heavy=1.2, cond=0.92)
def hub_art(tid):
    title, col = SCR[tid][1], MENU_EXTRA[tid][2]
    X0, X1 = HUB_PX0, HUB_PX1
    ball = (f'<g fill="none" stroke="#ffffff" stroke-opacity="0.07" stroke-width="2"><circle cx="128" cy="330" r="62"/>'
            f'<path d="M66 330 H190 M128 268 V392 M84 286 Q112 330 84 374 M172 286 Q144 330 172 374"/></g>')
    HUB_PANELS[tid] = (   # baked into a backdrop (static, never stamped)
        f'<defs><linearGradient id="hp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{col}" stop-opacity="0.95"/>'
        f'<stop offset="0.5" stop-color="{col}" stop-opacity="0.82"/><stop offset="1" stop-color="{_mix(col, 0.35)}" stop-opacity="0.95"/></linearGradient>'
        f'<linearGradient id="hs" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#000000" stop-opacity="0.28"/>'
        f'<stop offset="0.35" stop-color="#000000" stop-opacity="0"/><stop offset="1" stop-color="#ffffff" stop-opacity="0.06"/></linearGradient></defs>'
        f'<rect x="{X0}" width="{X1 - X0}" height="480" fill="url(#hp)"/><rect x="{X0}" width="{X1 - X0}" height="480" fill="url(#hs)"/>'
        + ball + f'<rect x="{X1 - 1}" width="1" height="480" fill="#ffffff" fill-opacity="0.22"/>'
        + hub_logo(EDGE_B, 66, title, X1 - EDGE_B - 10))
    descs = MENU_EXTRA[tid][3].split(';')
    its = items(tid); assert len(descs) == len(its), (tid, len(descs), len(its))
    def item(i, sel):   # list label: white 14 px; the selected one yellow, 15 px, heavier (origin = left of the text, row centre)
        d_ = DISP(its[i].split('>')[0]); sz, c, hv = (15, YEL, 0.5) if sel else (14, '#ffffff', 0)
        return (htext(3, 17, sz, c, d_, heavy=hv), math.ceil(hw(d_, sz, hv)) + 7, 24, 3, 12, HUB_X, HUB_Y0 - i * HUB_DY)
    for n, it in enumerate(its):
        lab = it.split('>')[0]; d = DISP(lab)
        dsize = 20
        while hw(d, dsize, 1.0) > 250: dsize -= 1
        lines = wrap(descs[n], 12, 215)[:3]
        X = DET_OX
        body = htext(X + 1, 18, dsize, YEL, d, heavy=1.0) + ''.join(ttext(X + 1, 39 + 17 * i, 12, '#ffffff', l, weight='normal') for i, l in enumerate(lines))
        pb, pw = pill_svg(X, DET_PILL, 'Enter ' + d, YEL)
        l1, l2 = (' '.join(lab.split(' ')[:-1]), lab.split(' ')[-1]) if ' ' in lab else ('HEAT HOOPS', lab)
        s2 = 20
        while hw(l2, s2, 1.0, 0.8) > DET_LOGO_R - X0 - 20: s2 -= 1
        rx = X + DET_LOGO_R - DET_SX
        logo = (f'<g opacity="0.88">' + htext(rx, DET_LOGO_Y + 13, 14, '#ffffff', l1, heavy=0.6, cond=0.8, anchor='end') + '</g>'
                + htext(rx, DET_LOGO_Y + 34, s2, RED, l2, heavy=1.0, cond=0.8, anchor='end'))
        w = X + math.ceil(max(hw(d, dsize, 1.0), max(text_w(l, 12) for l in lines), pw) + 6)
        # detail block + the whole list with item n selected, one costume stamped at (DET_X, DET_Y)
        bake([(body + pb + logo, w, DET_LOGO_Y + 40, X, 0, DET_X, DET_Y, True)] + [item(i, i == n) for i in range(len(its))],
             DET_X, DET_Y, f'hdet:{tid}:{n}')
def _pill_text(it):
    """Pause pill copy, from the item's action: resume -> 'Resume', go:X -> 'Enter LABEL', quit / leave -> the label."""
    lab, act = (it.split('>') + [''])[:2]
    if act == 'resume': return 'Resume'
    if act.startswith('go:'): return 'Enter ' + lab
    return ' '.join(w_.lower() if w_ in ('TO', 'OF', 'THE') else w_.capitalize() for w_ in lab.split(' '))
PL_X, PL_Y0, PL_DY, PDET_X, PDET_Y = -288, 100, 38, -84, 84   # stage: pause list labels (left edge, rows) + detail origin
def pause_art(mid):
    """Pause detail block (ref 2) for each item of a pause menu: yellow title, ONE white description line (the row's
    idesc) and a yellow pill with the confirm-chip slot, plus the panel's item list with that item selected (white,
    selected yellow), baked into one costume per item at the spots the labels were stamped (load time). Stamped at
    (PDET_X, PDET_Y) = the detail block's top-left; layout shared with hh2k_menu.js PDET_* / PL_*."""
    descs = MENU_EXTRA[mid][3].split(';'); its = items(mid)
    assert len(descs) == len(its), (mid, len(descs), len(its))
    for n, it in enumerate(its):
        lab = it.split('>')[0]
        dsize = 26
        while text_w(lab, dsize) > 300: dsize -= 1
        assert text_w(descs[n], 13) <= 340, ('pause description must fit one line', mid, descs[n])
        body = ttext(0, 26, dsize, YEL, lab, italic=True) + ttext(1, 52, 13, '#ffffff', descs[n], weight='normal')
        pb, pw = pill_svg(0, 70, _pill_text(it), YEL)
        w = max(text_w(lab, dsize), text_w(descs[n], 13), pw) + 6
        parts = [(body + pb, w, 98, 0, 0, PDET_X, PDET_Y, True)] + [at('ply' if i == n else 'pl', x.split('>')[0], PL_X, PL_Y0 - i * PL_DY) for i, x in enumerate(its)]
        cx = bake(parts, PDET_X, PDET_Y, f'pdet:{mid}:{n}')[2]
        assert f'PDET_OX = {cx:g}' in MENU, ('hh2k_menu.js PDET_OX (detail origin inside the pdet costume) out of step', cx)
WM = ('<g transform="skewX(-10)">' + ttext(EDGE_A + 4, 26, 24, '#2fd8f0', 'HH') + ttext(EDGE_A + 46, 26, 18, '#ffffff', '2K') + '</g>'
      + ttext(EDGE_A + 72, 17, 9, '#ffffff', 'HEAT HOOPS') + ttext(EDGE_A + 72, 27, 7, '#8b93a7', 'JOCKSTAR GAMES'))
for _k, _v in (('PILL_CX', PILL_CX), ('PILL_CY', PILL_CY), ('PILL_H', PILL_H), ('CHIP_SLOT', CHIP_SLOT), ('HERO_PILL', HERO_PILL), ('DET_PILL', DET_PILL),
               ('HUB_Y0', HUB_Y0), ('HUB_DY', HUB_DY), ('DET_X', DET_X), ('DET_Y', DET_Y), ('PL_X', PL_X), ('PL_Y0', PL_Y0), ('PL_DY', PL_DY),
               ('PDET_X', PDET_X), ('PDET_Y', PDET_Y), ('EDGE_B', EDGE_B - 320)):
    assert f'{_k} = {_v:g}' in MENU, ('hh2k_menu.js layout constant out of step with build.py', _k, _v)
costume('wm', WM, 180, 32, 0, 0)   # stamped with its origin at the screen's top-left corner (+16 px down)
costume('hbar', f'<rect width="4" height="18" rx="2" fill="{YEL}"/>', 4, 18, 2, 9)   # sub-menu focus marker (slides)

# ---- every label the engine can draw, pre-rendered from the SAME data rows the engine reads ----
SCR = {m[0]: m for m in MENUS}
def tab_label(key, text, size, fill, heavy):
    w = math.ceil(hw(text, size, heavy)) + 6
    costume(key, htext(w / 2, 14.5, size, fill, text, heavy=heavy, anchor='middle'), w, 20, w / 2, 10)
OPT = {o[0]: o for o in OPTIONS}
def items(mid): return [x for x in SCR[mid][3].split(';') if x]
for mid, title, kind, its, back in MENUS:
    if kind in ('profiles', 'list', 'remap', 'soon', 'teamsel', 'box', 'subs', 'rosters'): T('ttl', title)   # endgame: scoreboard header, no title
    if kind == 'endgame':
        for it in items(mid): T('pr', it.split('>')[0])
    if kind == 'tabs':
        for tid in its.split(';'):
            t = SCR[tid][1]; d = DISP(t)
            tab_label('tabd:' + t, d, 12, '#e4e6ea', 0)          # refs 6/7: every tab white; the selected one heavier,
            tab_label('tab:' + t, d, 13, '#ffffff', 0.8)         # a touch bigger, on a soft glow streak ('ul:')
            tw0 = hw(d, 13, 0.8); uw = math.ceil(max(tw0 * 2.0, tw0 + 60))
            costume('ul:' + t, '<defs><radialGradient id="ug"><stop offset="0" stop-color="#ffffff" stop-opacity="0.42"/>'
                    '<stop offset="0.6" stop-color="#ffffff" stop-opacity="0.10"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>'
                    '<linearGradient id="ul" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ffffff" stop-opacity="0"/>'
                    '<stop offset="0.3" stop-color="#ffffff" stop-opacity="0.6"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="1"/>'
                    '<stop offset="0.7" stop-color="#ffffff" stop-opacity="0.6"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient></defs>'
                    f'<ellipse cx="{uw / 2}" cy="15" rx="{tw0 * 0.8:.1f}" ry="14" fill="url(#ug)"/>'
                    f'<rect x="0" y="14.25" width="{uw}" height="1.5" rx="0.75" fill="url(#ul)"/>', uw, 20, uw / 2, 15)
            hero_art(tid)
            if SCR[tid][2] == 'hub' or len(items(tid)) > 1: hub_art(tid)   # a one-entry tab (SETTINGS) opens its screen directly: no sub-menu art
            for it in items(tid):
                if '>soon:' in it: lab = it.split('>')[0]; T('big', lab); T('subm', 'ARRIVES IN PHASE ' + it.split('>soon:')[1])
    if kind == 'profiles':
        for it in items(mid): T('pn', it.split('>')[0])
    if kind == 'list':
        for it in items(mid):
            k = it[4:]; T('row', OPT[k][1]); T('rowk', OPT[k][1])
            for v in OPT[k][2].split(';'): T('val', v); T('valk', v)
    if kind == 'pause':
        T('ttl', title)
        pause_art(mid)                    # list labels baked into the pdet costumes
for a in ACTIONS: T('rs', CONTROL_LABELS[a]); T('rsk', CONTROL_LABELS[a])
for t in ['RESET ALL TO DEFAULTS']: T('rs', t); T('rsk', t)
for t in ['PRESS A KEY', 'PRESS A BUTTON']: T('cellmsg', t)
for t in ['SELECT', 'BACK', 'TABS', 'OPTIONS', 'MOVE', 'CHANGE', 'REBIND', 'COLUMN', 'RESUME', 'SPRINT', 'PAUSE', 'WAITING FOR INPUT  ·  5 S TO CANCEL']: T('hint', t)
for t in ['NEW PROFILE', 'CONTINUE', 'LAST USED']: T('subm', t)
T('mid', 'COMING SOON'); T('ps', 'PRESS'); T('ps', 'TO START'); T('ver', 'PHASE 4  ·  5V5 GAME')
for t in ['FPS', 'MS', 'WORST', 'DRAW MS', 'STAMPS', 'BOOTS', 'SAVE OK', 'SAVE OFF']: T('ml', t)
CI = {c['name'].rsplit('@', 1)[0]: i + 1 for i, c in enumerate(costumes)}

# ======================= COURT + PLAYERS (Phase 2) =======================
G = {k: v for k, v, _ in COURT if not str(v).count(',')}
PPF = G['px_per_ft']; HL = G['length_ft'] / 2; HW = G['width_ft'] / 2; MARGIN = G['arena_margin_ft']; APRON = G['apron_ft']
CW, CH = int((HL + MARGIN) * PPF * 2), int((HW + MARGIN) * PPF * 2)
def X(x): return CW / 2 + x * PPF
def Y(y): return CH / 2 - y * PPF
def poly_arc(cx, cy, r, a0, a1, n=48):
    pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    return 'M' + ' L'.join(f'{X(px):.2f} {Y(py):.2f}' for px, py in pts)
def court_svg():
    LW = G['line_px']; hoopx = HL - G['hoop_from_baseline_ft']; kw = G['key_width_ft'] / 2; ftx = HL - G['ft_line_from_baseline_ft']
    floor, plank, paint, apron, seats = '#cf9b62', '#b5824c', '#a8141c', '#1b2233', '#0b0e15'
    out = [f'<defs><pattern id="pl" width="60" height="{PPF}" patternUnits="userSpaceOnUse"><rect width="60" height="{PPF}" fill="{floor}"/>'
           f'<rect y="{PPF - 1}" width="60" height="1" fill="{plank}" opacity="0.45"/><rect x="36" width="1" height="{PPF}" fill="{plank}" opacity="0.35"/></pattern>'
           f'<pattern id="st" width="14" height="12" patternUnits="userSpaceOnUse"><rect width="14" height="12" fill="{seats}"/><rect x="2" y="2" width="10" height="7" rx="2" fill="#1f2535"/></pattern></defs>',
           f'<rect width="{CW}" height="{CH}" fill="url(#st)"/>',
           f'<rect x="{X(-HL - APRON)}" y="{Y(HW + APRON)}" width="{(HL + APRON) * 2 * PPF}" height="{(HW + APRON) * 2 * PPF}" fill="{apron}"/>',
           f'<rect x="{X(-HL)}" y="{Y(HW)}" width="{2 * HL * PPF}" height="{2 * HW * PPF}" fill="url(#pl)"/>']
    for s in (1, -1):   # paint + painted FT circle half
        x0, x1 = sorted((s * HL, s * ftx))
        out.append(f'<rect x="{X(x0)}" y="{Y(kw)}" width="{(x1 - x0) * PPF}" height="{2 * kw * PPF}" fill="{paint}"/>')
    out.append(f'<circle cx="{X(0)}" cy="{Y(0)}" r="{G["center_circle_radius_ft"] * PPF}" fill="{paint}"/>')
    # Heat Hoops centre logo (original art): ball + flame
    out.append(f'<g transform="translate({X(0)} {Y(0)})"><circle r="34" fill="#ff7a1a"/><path d="M-34 0 H34 M0 -34 V34 M-24 -24 Q-7 0 -24 24 M24 -24 Q7 0 24 24" stroke="#11151f" stroke-width="2.5" fill="none"/>'
               '<path d="M-17 -31 Q-4 -54 10 -39 Q17 -58 26 -37 Q37 -49 32 -22" fill="#ffd34d" opacity="0.9"/></g>')
    L = []   # every line below is computed from the DATA court rows
    L.append(f'M{X(-HL)} {Y(HW)} H{X(HL)} V{Y(-HW)} H{X(-HL)} Z')
    L.append(f'M{X(0)} {Y(HW)} V{Y(-HW)}')
    L.append(poly_arc(0, 0, G['center_circle_radius_ft'], 0, 360, 96))
    L.append(poly_arc(0, 0, G['center_inner_radius_ft'], 0, 360, 48))
    r3, yc = G['three_arc_ft'], G['three_corner_ft']; dx = math.sqrt(r3 * r3 - yc * yc); ang = math.degrees(math.atan2(yc, -dx))
    for s in (1, -1):
        hx = s * hoopx
        L.append(f'M{X(s * HL)} {Y(kw)} H{X(s * ftx)} V{Y(-kw)} H{X(s * HL)}')                          # key
        for d in (7, 8, 11, 14):                                                                               # lane marks
            L.append(f'M{X(s * (HL - d))} {Y(kw)} V{Y(kw + 0.6)} M{X(s * (HL - d))} {Y(-kw)} V{Y(-kw - 0.6)}')
        corner_end = s * (hoopx - dx) if s > 0 else -(hoopx - dx)
        L.append(f'M{X(s * HL)} {Y(yc)} H{X(corner_end)} M{X(s * HL)} {Y(-yc)} H{X(corner_end)}')            # corner 3s
        if s > 0: L.append(poly_arc(hx, 0, r3, ang, 360 - ang, 96))                                          # 3pt arc
        else: L.append(poly_arc(hx, 0, r3, 180 - ang, -(180 - ang), 96))
        rr = G['restricted_radius_ft']
        L.append(poly_arc(hx, 0, rr, 90, 270, 32) if s > 0 else poly_arc(hx, 0, rr, 90, -90, 32))            # restricted area
        fr = G['ft_circle_radius_ft']
        L.append(poly_arc(s * ftx, 0, fr, 90, 270, 48) if s > 0 else poly_arc(s * ftx, 0, fr, 90, -90, 48))   # FT circle, court side solid
        out.append(f'<path d="{poly_arc(s * ftx, 0, fr, -90, 90, 48) if s > 0 else poly_arc(s * ftx, 0, fr, 90, 270, 48)}" stroke="#fff" stroke-width="{LW}" fill="none" stroke-dasharray="8 7"/>')
        sx = s * (HL + 3.5)   # basket stanchion pad on the apron
        out.append(f'<rect x="{X(sx) - 15}" y="{Y(3)}" width="30" height="{6 * PPF}" rx="4" fill="#0e1320" stroke="#2a3142"/>')
    out.append(f'<path d="{" ".join(L)}" stroke="#ffffff" stroke-width="{LW}" fill="none" stroke-linejoin="round"/>')
    # apron branding (original): sidelines + baselines
    for yy, txt in ((HW + APRON / 2, 'HEAT HOOPS'), (-(HW + APRON / 2), 'JOCKSTAR GAMES')):
        for xx in (-HL / 2, HL / 2):
            out.append(f'<text x="{X(xx)}" y="{Y(yy) + 13}" font-family="{FONT}" font-size="34" font-weight="bold" font-style="italic" fill="#ffffff" fill-opacity="0.85" text-anchor="middle" letter-spacing="3">{txt}</text>')
    # baseline wordmarks: two per baseline, either side of the stanchion pad (one centred mark sat on the pad and
    # read as cut off), centred across the apron, reading along the baseline
    hs = 24; cap = hs * 0.72; hw = text_w('HH2K', hs) + 3 * 3
    yo = (G['backboard_width_ft'] / 2 + 3.5) * PPF + hw / 2           # clear of the 6 ft pad by 3.5 ft
    for s in (1, -1):
        for sy in (1, -1):
            out.append(f'<text transform="translate({X(s * (HL + APRON / 2)) + cap / 2 * s:.1f} {Y(0) + sy * yo:.1f}) rotate({-90 * s})" x="0" y="0" font-family="{FONT}" '
                       f'font-size="{hs}" font-weight="bold" font-style="italic" fill="#d8202a" text-anchor="middle" letter-spacing="3">HH2K</text>')
    return ''.join(out)
costume('court', court_svg(), CW, CH, CW / 2, CH / 2)
def hoop(key, s):
    bb = (G['hoop_from_baseline_ft'] - G['backboard_from_baseline_ft']) * PPF; rim = G['rim_radius_ft'] * PPF; bw = G['backboard_width_ft'] * PPF
    w, h = 40, int(bw + 8); cx = w / 2 - s * 4; cy = h / 2
    bx = cx + s * bb
    body = (f'<rect x="{bx - 2 if s > 0 else bx - 2}" y="{cy - bw / 2}" width="4" height="{bw}" rx="1" fill="#ffffff" stroke="#11151f" stroke-width="1"/>'
            f'<rect x="{min(cx, bx) + (rim if s < 0 else 0)}" y="{cy - 1.5}" width="{abs(bx - cx) - rim}" height="3" fill="#ff7a1a"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{rim - 1}" fill="#ffffff" fill-opacity="0.25" stroke="#ffffff" stroke-width="1" stroke-dasharray="2 1.5"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{rim}" fill="none" stroke="#ff5a1a" stroke-width="2"/>')
    costume(key, body, w, h, cx, cy)
hoop('hoop:R', 1); hoop('hoop:L', -1)
TEAM = [('#16181e', '#d8202a', '#d8202a'), ('#f4f4f4', '#1d2b53', '#1d2b53')]   # jersey, trim, shoes
SKIN, HAIR = '#8d5a3b', '#2a1b12'
STRIDE = [0, 5, 0, -5]
# One costume per team and frame, authored unrotated: the HUD sprite turns each stamp (draw-list direction),
# so facings cost no costumes (16 pre-rotated facings tripled the load time).
for t, (jer, trim, shoe) in enumerate(TEAM):
    for k in (0,):
        rot = 0
        for f in range(6):
            s = STRIDE[f] if f < 4 else 0
            # drawn 1.4x life size for readability (top-down sports convention); still vector at shown size
            shadow = '' if f >= 4 else '<circle cx="17" cy="17" r="10.5" fill="#000" fill-opacity="0.25"/>'
            arms = (f'<path d="M9 17 L6.5 {17 + s * 0.7:.1f} M25 17 L27.5 {17 - s * 0.7:.1f}" stroke="{SKIN}" stroke-width="3" stroke-linecap="round"/>'
                    f'<circle cx="6.5" cy="{17 + s * 0.7:.1f}" r="2.4" fill="{SKIN}"/><circle cx="27.5" cy="{17 - s * 0.7:.1f}" r="2.4" fill="{SKIN}"/>')
            if f == 4: arms = (f'<path d="M9 17 L14 8 M25 17 L20 8" stroke="{SKIN}" stroke-width="3" stroke-linecap="round"/>'
                               f'<circle cx="14" cy="7.5" r="2.4" fill="{SKIN}"/><circle cx="20" cy="7.5" r="2.4" fill="{SKIN}"/>')
            if f == 5: arms = (f'<path d="M9 17 L6.5 20 M25 17 L22 4" stroke="{SKIN}" stroke-width="3" stroke-linecap="round"/>'
                               f'<circle cx="6.5" cy="20" r="2.4" fill="{SKIN}"/><circle cx="22" cy="3.5" r="2.6" fill="{SKIN}"/>')
            g = (f'<g transform="translate(24 24) scale(1.4) translate(-17 -17)">{shadow}'
                 f'<g transform="rotate({rot} 17 17)">'
                 f'<ellipse cx="12" cy="{17 - s}" rx="2.6" ry="3.6" fill="{shoe}"/><ellipse cx="22" cy="{17 + s}" rx="2.6" ry="3.6" fill="{shoe}"/>'
                 f'{arms}<ellipse cx="17" cy="17" rx="10" ry="6.2" fill="{jer}" stroke="{trim}" stroke-width="1.5"/>'
                 f'<circle cx="17" cy="14.6" r="5" fill="{SKIN}"/><circle cx="17" cy="16.4" r="4.7" fill="{HAIR}"/></g></g>')
            costume(f'pl:{t}:{f}', g, 48, 48, 24, 24)
costume('ring', '<ellipse cx="24" cy="18" rx="22" ry="16" fill="none" stroke="#ff7a1a" stroke-width="3"/>', 48, 36, 24, 18)
costume('ball', '<circle cx="6.5" cy="6.5" r="6" fill="#f07a1a" stroke="#7a3208" stroke-width="1"/><path d="M0.8 6.5 H12.2 M6.5 0.5 V12.5 M3 2.2 Q5.4 6.5 3 10.8 M10 2.2 Q7.6 6.5 10 10.8" stroke="#3b1804" stroke-width="0.8" fill="none"/>', 13, 13, 6.5, 6.5)
costume('ballsh', '<ellipse cx="6" cy="3.5" rx="5.5" ry="3" fill="#000" fill-opacity="0.35"/>', 12, 7, 6, 3.5)
for i in range(21):
    w = round(28 * i / 20); col = '#2fb34a' if i > 10 else '#e0b400' if i > 5 else '#d8202a'
    costume(f'stam:{i}', f'<rect x="0" y="0" width="30" height="5" rx="2" fill="#000" fill-opacity="0.6"/><rect x="1" y="1" width="{w}" height="3" rx="1" fill="{col}"/>', 30, 5, 15, 2.5)
bw_ = text_w('OUT OF BOUNDS', 20) + 28
costume('banner:OUT OF BOUNDS', f'<rect width="{bw_}" height="32" rx="16" fill="#d8202a"/><text x="{bw_ / 2}" y="22.5" font-family="{FONT}" font-size="20" font-weight="bold" fill="#fff" text-anchor="middle">OUT OF BOUNDS</text>', bw_, 32, bw_ / 2, 16)
gw = text_w('PRACTICE  ·  FREE ROAM', 13) + 20
costume('gl:PRACTICE  ·  FREE ROAM', f'<rect width="{gw}" height="24" rx="4" fill="#000" fill-opacity="0.6"/><rect width="4" height="24" fill="#d8202a"/><text x="12" y="16.5" font-family="{FONT}" font-size="13" font-weight="bold" fill="#fff">PRACTICE  ·  FREE ROAM</text>', gw, 24, 0, 12)
# in-game hint plate: compact dark plate behind the bottom-left hint chips, sized to the row (32 px steps: few
# costumes, load time; the engine centres the row in it), instead of a full-width strip over the court
for w in range(64, 625, 32):
    costume(f'hplate:{w}', f'<rect width="{w}" height="28" rx="6" fill="#0b0b0d" fill-opacity="0.62"/>', w, 28, 0, 14)

# ===== Phase 3: shot meter, ball heights, feedback labels, practice stats (all vector, at shown size) =====
costume('plsh', '<ellipse cx="15.5" cy="11" rx="15.4" ry="11" fill="#000" fill-opacity="0.25"/>', 31, 22, 15.5, 8)
for i in range(1, 8):    # the ball higher in the air = a little bigger (pre-rendered sizes, never scaled at runtime)
    r = 6 + i * 0.55; d = r * 2 + 1; c = d / 2
    costume(f'ball:{i}', f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{r:.2f}" fill="#f07a1a" stroke="#7a3208" stroke-width="1"/>'
            f'<path d="M{c - r + 0.4:.2f} {c:.2f} H{c + r - 0.4:.2f} M{c:.2f} {c - r:.2f} V{c + r:.2f}" stroke="#3b1804" stroke-width="0.8" fill="none"/>', round(d, 2), round(d, 2), c, c)
# vertical meter: 12x54 box, fill from the bottom, green window at cfg_target
MH, MT = 48, 0.86
costume('mv:bg', f'<rect x="0" y="0" width="12" height="54" rx="3" fill="#000" fill-opacity="0.7" stroke="#fff" stroke-width="1.2"/>', 12, 54, 6, 27)
for i in range(31):
    h = MH * i / 30
    costume(f'mv:f:{i}', f'<rect x="3" y="{51 - h:.2f}" width="6" height="{h:.2f}" fill="#ffffff" fill-opacity="0.85"/>', 12, 54, 6, 27)
for i in range(1, 13):
    yc = 51 - MH * MT
    costume(f'mv:z:{i}', f'<rect x="1" y="{yc - i:.2f}" width="10" height="{2 * i}" fill="none" stroke="#3be05a" stroke-width="1.6"/>', 12, 54, 6, 27)
for i, col in enumerate(['#3be05a', '#ffd21a', '#ff3b30']):
    costume(f'mv:r:{i}', f'<rect x="0" y="0" width="12" height="54" rx="3" fill="#000" fill-opacity="0.7" stroke="{col}" stroke-width="1.5"/><rect x="3" y="3" width="6" height="48" fill="{col}"/>', 12, 54, 6, 27)
# arc meter: a half ring under the player, filling left to right
def arcpath(a0, a1, r=22, cx=26, cy=26):
    p0 = (cx - r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))); p1 = (cx - r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1)))
    return f'M{p0[0]:.2f} {p0[1]:.2f} A{r} {r} 0 0 0 {p1[0]:.2f} {p1[1]:.2f}'
costume('ma:bg', f'<path d="{arcpath(0, 180)}" fill="none" stroke="#000" stroke-opacity="0.7" stroke-width="8" stroke-linecap="round"/>', 52, 52, 26, 26)
for i in range(31):
    body = f'<path d="{arcpath(0, max(0.5, 180 * i / 30))}" fill="none" stroke="#fff" stroke-opacity="0.85" stroke-width="4"/>' if i else ''
    costume(f'ma:f:{i}', body or '<g/>', 52, 52, 26, 26)
for i in range(1, 13):
    a = 180 * MT; da = i * 180 / MH
    costume(f'ma:z:{i}', f'<path d="{arcpath(a - da, a + da)}" fill="none" stroke="#3be05a" stroke-width="8" stroke-opacity="0.9"/>', 52, 52, 26, 26)
for i, col in enumerate(['#3be05a', '#ffd21a', '#ff3b30']):
    costume(f'ma:r:{i}', f'<path d="{arcpath(0, 180)}" fill="none" stroke="{col}" stroke-width="8" stroke-linecap="round"/>', 52, 52, 26, 26)
def pill(key, text, size, fg, bg, op=0.78):
    w = text_w(text, size) + 14; h = int(size * 1.6)
    costume(key, f'<rect width="{w}" height="{h}" rx="{h / 2}" fill="{bg}" fill-opacity="{op}"/><text x="{w / 2}" y="{h * 0.7:.1f}" font-family="{FONT}" font-size="{size}" font-weight="bold" font-style="italic" fill="{fg}" text-anchor="middle">{esc(text)}</text>', w, h, w / 2, h / 2)
TCOL = {'EXCELLENT': '#3be05a', 'GOOD': '#c9f24a', 'SLIGHTLY EARLY': '#ffd21a', 'SLIGHTLY LATE': '#ffd21a', 'VERY EARLY': '#ff3b30', 'VERY LATE': '#ff3b30'}
for t, c in TCOL.items(): pill('fbt:' + t, t, 13, c, '#000')
CCOL = {'WIDE OPEN': '#3be05a', 'OPEN': '#c9f24a', 'LIGHTLY CONTESTED': '#ffd21a', 'HEAVILY CONTESTED': '#ff8a1a', 'SMOTHERED': '#ff3b30', 'FREE THROW': '#ffffff'}
for t, c in CCOL.items(): pill('fbc:' + t, t, 11, c, '#000')
for k, *_r in SHOTS:
    if not k.startswith('cfg_'): pill('fbs:' + k, _r[3], 12, '#fff', '#1d2b53')
pill('fbs:pump', 'PUMP FAKE', 12, '#fff', '#1d2b53')
for k, *_r in MOVES: pill('mvn:' + k, _r[3], 11, '#ffd21a', '#000', 0.6)
for t in ['2PTS MADE!', '3PTS MADE!', 'FT GOOD', 'DUNK!', 'ALLEY-OOP!']: pill('res:' + t, t, 22, '#fff', '#d8202a', 0.92)
for t in ['FT MISSED', 'MISS', 'AIRBALL', 'RIM OUT']: pill('res:' + t, t, 22, '#fff', '#11151f', 0.85)
for d in '0123456789/':
    costume('hd' + ('/' if d == '/' else d), f'<text x="4.5" y="13" font-family="{FONT}" font-size="14" font-weight="bold" fill="#fff" text-anchor="middle">{d}</text>', 9, 18, 4.5, 9)
for t in ['FG', '3PT', 'FT']:
    w = text_w(t, 12) + 4
    costume('hl:' + t, f'<text x="2" y="13" font-family="{FONT}" font-size="12" font-weight="bold" fill="#ff7a1a">{t}</text>', w, 18, 0, 9)
costume('stats:bg', '<rect width="262" height="24" rx="4" fill="#000" fill-opacity="0.6"/><rect width="4" height="24" fill="#d8202a"/>', 262, 24, 0, 12)
ftl = 'FREE THROW SPOT  ·  HOLD SHOOT'; fw = text_w(ftl, 13) + 24
costume('gl:' + ftl, f'<rect width="{fw}" height="26" rx="13" fill="#000" fill-opacity="0.7"/><text x="{fw / 2}" y="17.5" font-family="{FONT}" font-size="13" font-weight="bold" fill="#fff" text-anchor="middle">{ftl}</text>', fw, 26, fw / 2, 13)

# ===== Phase 4: 5v5 game art (all vector, authored at the size shown) =====
# Match screens use the 2K26 palette: white text, grey secondary, 2K yellow (#EEF000) = focus / "you",
# red (#E8334A) = tag line accents and fouled-out. Tags: tag white, tagy yellow, tagg grey, tagr red.
STY.update({'tc': (14, '#a9a9b3', 'mid', 'bold'), 'tn': (26, '#ffffff', 'mid', 'bold'), 'ar': (14, '#E8334A', 'mid', 'bold'),
            'tag': (12, '#ffffff', 'mid', 'bold'), 'tagy': (12, '#EEF000', 'mid', 'bold'), 'tagg': (12, '#8e8e99', 'mid', 'bold'),
            'tagr': (12, '#E8334A', 'mid', 'bold'), 'pos': (12, '#ffffff', 'mid', 'bold'),
            'per': (14, '#ffffff', 'mid', 'bold'), 'vs': (64, '#ffffff', 'mid', 'bold')})
FIT.update({'tn': 236})
# --- players: three layers per player (body + shoes + arms by skin, jersey by team kit, head by skin).
# Same 1.4x top-down figure as practice; 6 frames (4 run, jump, dunk), authored unrotated: the stamp turns them
# to the facing (draw-list direction), so 16 facings cost no costumes.
SKINS = [('#e8b98f', '#4a2f1c'), ('#a8693f', '#24170d'), ('#5e3a22', '#120c08')]
SHOE = '#1d1f26'
def fig(rot, inner, shadow=''):
    return f'<g transform="translate(24 24) scale(1.4) translate(-17 -17)">{shadow}<g transform="rotate({rot} 17 17)">{inner}</g></g>'
for sk, (skin, hair) in enumerate(SKINS):
    for k in (0,):                       # unrotated; the stamp sets the facing (see the practice player)
        rot = 0
        for f in range(6):
            st = STRIDE[f] if f < 4 else 0
            shadow = '' if f >= 4 else '<circle cx="17" cy="17" r="10.5" fill="#000" fill-opacity="0.25"/>'
            arms = (f'<path d="M9 17 L6.5 {17 + st * 0.7:.1f} M25 17 L27.5 {17 - st * 0.7:.1f}" stroke="{skin}" stroke-width="3" stroke-linecap="round"/>'
                    f'<circle cx="6.5" cy="{17 + st * 0.7:.1f}" r="2.4" fill="{skin}"/><circle cx="27.5" cy="{17 - st * 0.7:.1f}" r="2.4" fill="{skin}"/>')
            if f == 4: arms = (f'<path d="M9 17 L14 8 M25 17 L20 8" stroke="{skin}" stroke-width="3" stroke-linecap="round"/>'
                               f'<circle cx="14" cy="7.5" r="2.4" fill="{skin}"/><circle cx="20" cy="7.5" r="2.4" fill="{skin}"/>')
            if f == 5: arms = (f'<path d="M9 17 L6.5 20 M25 17 L22 4" stroke="{skin}" stroke-width="3" stroke-linecap="round"/>'
                               f'<circle cx="6.5" cy="20" r="2.4" fill="{skin}"/><circle cx="22" cy="3.5" r="2.6" fill="{skin}"/>')
            shoes = f'<ellipse cx="12" cy="{17 - st}" rx="2.6" ry="3.6" fill="{SHOE}"/><ellipse cx="22" cy="{17 + st}" rx="2.6" ry="3.6" fill="{SHOE}"/>'
            costume(f'pb:{sk}:{f}', fig(rot, shoes + arms, shadow), 48, 48, 24, 24)
        costume(f'ph:{sk}', fig(rot, f'<circle cx="17" cy="14.6" r="5" fill="{skin}"/><circle cx="17" cy="16.4" r="4.7" fill="{hair}"/>'), 48, 48, 24, 24)
for t in LEAGUE_T:
    for h in (0, 1):   # home: white with the primary trim; away: primary with the secondary trim
        jer, trim = ('#f4f4f4', t['c1']) if h == 0 else (t['c1'], t['c2'])
        for k in (0,):
            costume(f'pj:{t["id"]}:{h}', fig(0, f'<ellipse cx="17" cy="17" rx="10" ry="6.2" fill="{jer}" stroke="{trim}" stroke-width="1.8"/>'
                    f'<path d="M12 12.2 Q17 15 22 12.2" stroke="{trim}" stroke-width="1.4" fill="none"/>'), 48, 48, 24, 24)
costume('ring:d', '<ellipse cx="24" cy="18" rx="22" ry="16" fill="none" stroke="#3aa0ff" stroke-width="3"/>', 48, 36, 24, 18)
# --- team logos at every size they are shown (120 versus / select / end screen; 64 = rosters header, baked into
# 'lg:<id>:hdr' below). The score bug and box-score tags carry their own small logo inside their costume (sbt / tmt).
for t in LEAGUE_T:
    for px in (120,):
        costume(f'lg:{t["id"]}:{px}', TM.logo_body(t, px), px, px, px / 2, px / 2)
# --- score bug
def light(c):
    c = c.lstrip('#'); r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16); return 0.299 * r + 0.587 * g + 0.114 * b > 170
for t in LEAGUE_T:   # team tags of the box score / substitutions headers (130 px)
    fg = '#11151f' if light(t['c1']) else '#ffffff'
    costume(f'tmt:{t["id"]}', f'<rect width="130" height="26" rx="3" fill="{t["c1"]}"/><rect y="23" width="130" height="3" fill="{t["c2"]}"/>'
            f'<g transform="translate(3 1.5)">{TM.logo_body(t, 22)}</g>'
            f'<text x="31" y="18.5" font-family="{FONT}" font-size="15" font-weight="bold" fill="{fg}" letter-spacing="1">{esc(t["abbr"])}</text>', 130, 26, 65, 13)
# In-game score bug (2K broadcast style): one compact 314 x 24 bar, top centre under the frame-meter strip.
#   [team 62][score 38][team 62][score 38][period 34][clock 50][shot clock 30]   (segment edges in _sx below;
#   the score cell fits 3 digits, the clock cell '12:00')
# Bar, separators and the shot-clock cell are one static costume; team blocks, digits and markers stamp on it.
SB = {'w': 314, 'h': 24}
for t in LEAGUE_T:   # team block: primary colour, secondary underline, 18 px logo, abbreviation
    fg = '#11151f' if light(t['c1']) else '#ffffff'
    costume(f'sbt:{t["id"]}', f'<rect width="62" height="24" fill="{t["c1"]}"/><rect y="22" width="62" height="2" fill="{t["c2"]}"/>'
            f'<g transform="translate(3 2.5)">{TM.logo_body(t, 18)}</g>'
            f'<text x="42" y="17" font-family="{FONT}" font-size="13" font-weight="bold" fill="{fg}" text-anchor="middle" letter-spacing="0.5">{esc(t["abbr"])}</text>', 62, 24, 31, 12)
_sx = [62, 100, 162, 200, 234, 284]   # segment edges (px from the bar's left edge); hh2k_match.js BUGX = segment centres
costume('sb:bg', f'<rect width="{SB["w"]}" height="{SB["h"]}" rx="3" fill="#0b0b0d" fill-opacity="0.92"/>'
        f'<rect width="{SB["w"]}" height="1" fill="#ffffff" fill-opacity="0.10"/>'
        + f'<rect x="{_sx[3]}" y="4" width="1" height="16" fill="#ffffff" fill-opacity="0.16"/>'
        + f'<rect x="{_sx[5]}" width="30" height="24" fill="#1b1b20"/>', SB['w'], SB['h'], SB['w'] / 2, SB['h'] / 2)
costume('sb:sc', '<rect width="30" height="2" fill="#EEF000"/>', 30, 2, 15, 1)               # shot-clock cell top accent
costume('sb:poss', '<rect width="62" height="3" fill="#EEF000"/>', 62, 3, 31, 1.5)            # possession: under the team block
pill('sb:bonus', 'BONUS', 8, '#11151f', '#EEF000', 1)
STY['per'] = (11, '#c9ccd4', 'mid', 'bold')
for p in ['1ST', '2ND', '3RD', '4TH', 'OT', '2OT', '3OT', '4OT']: T('per', p)
def digitset(prefix, chars, size, col, h):
    w = max(text_w(c, size) for c in '0123456789') + 1
    for c in chars:
        cw_ = w if c.isdigit() else text_w(c, size) + 2
        costume(prefix + c, f'<text x="{cw_ / 2}" y="{h * 0.74:.1f}" font-family="{FONT}" font-size="{size}" font-weight="bold" fill="{col}" text-anchor="middle">{esc(c)}</text>', cw_, h, cw_ / 2, h / 2)
digitset('sd', '0123456789:.', 18, '#ffffff', 24)
digitset('sc', '0123456789', 15, '#EEF000', 20)      # shot clock (score bug)
digitset('sbd', '0123456789:.', 15, '#ffffff', 20)    # score + game clock (score bug)
digitset('bd', '0123456789-', 12, '#ffffff', 17)
digitset('gd', '0123456789', 44, '#ffffff', 58)
# --- banners (centre of the screen, 2 s): fouls + violations red, the rest orange
RED = {'SHOT CLOCK VIOLATION', '8 SECOND VIOLATION', 'BACKCOURT VIOLATION', '3 SECOND VIOLATION', 'DEFENSIVE 3 SECONDS', 'OUT OF BOUNDS',
       'VIOLATION', 'SHOOTING FOUL', 'REACH-IN FOUL', 'OFFENSIVE FOUL', 'FOULED OUT'}
for b in ['TIP-OFF', 'JUMP BALL', 'SHOT CLOCK VIOLATION', '8 SECOND VIOLATION', 'BACKCOURT VIOLATION', '3 SECOND VIOLATION', 'DEFENSIVE 3 SECONDS',
          'OUT OF BOUNDS', 'VIOLATION', 'SHOOTING FOUL', 'REACH-IN FOUL', 'OFFENSIVE FOUL', 'AND ONE!', 'STEAL!', 'BLOCKED!', 'FOULED OUT',
          'SUBSTITUTION', 'PICK AND ROLL', 'END OF 1ST', 'HALFTIME', 'END OF 3RD', 'END OF REGULATION', 'END OF OT', 'OVERTIME', 'FINAL',
          'FREE THROW 1 OF 1', 'FREE THROW 1 OF 2', 'FREE THROW 2 OF 2', 'FREE THROW 1 OF 3', 'FREE THROW 2 OF 3', 'FREE THROW 3 OF 3']:
    pill('bn:' + b, b, 20, '#fff', '#d8202a' if b in RED else '#e2601a', 0.94)
# --- player names: one glyph costume per character used (stamped letter by letter), not one costume per name.
# Glyph costume width = 4 + rounded advance, so the engine reads advances from the costume names at load.
_NMF = ImageFont.truetype(FONT_FILE, 12)
for ch in sorted(set(''.join(TM.disp_name(p) for p in LEAGUE_P))):
    adv = int(round(_NMF.getlength(ch) * 1.04)); w = adv + 4
    body = '' if ch == ' ' else (f'<text x="2" y="12.5" font-family="{FONT}" font-size="12" font-weight="bold" fill="#fff" stroke="#000" '
                                 f'stroke-width="2.5" stroke-opacity="0.8" paint-order="stroke">{esc(ch)}</text>')
    costume('gl:' + ch, body or '<rect width="1" height="1" fill-opacity="0"/>', w, 17, 2, 8.5)
# name plate under a player's name (user tag, banner subject): dark pill sized to the name, one per 16 px step so the
# engine picks the plate at load (never scaled). Keeps the white name legible over the centre logo and the paint.
for w in range(48, 177, 16):
    costume(f'nmp:{w}', f'<rect width="{w}" height="18" rx="9" fill="#0b0b0d" fill-opacity="0.8"/>', w, 18, w / 2, 9)
# --- screens: team select, versus, box score, substitutions, rosters, end of game
# 2K26 look (R2): every match screen sits on the dark 'match' stage backdrop (near-black, ceiling light bars,
# soft cones; appended last, found by name at load). Neutral grey slabs, white text, the focused item gets a
# 2K-yellow (#EEF000) frame or a solid yellow slab with black text; red (#E8334A) only for accents.
Y2K = '#EEF000'
def yframe(key, w, h, rx=8):
    pad = 4; W_, H_ = w + pad * 2, h + pad * 2
    costume(key, f'<rect x="1.5" y="1.5" width="{W_ - 3}" height="{H_ - 3}" rx="{rx}" fill="none" stroke="{Y2K}" stroke-width="3"/>', W_, H_, W_ / 2, H_ / 2)
# team select card (236 x 316): header band for HOME/AWAY + YOU/CPU, soft spotlight behind the 120 px logo,
# hairline above the TEAM OVR row. Layout numbers shared with hh2k_match.js (TS_*).
TS_W, TS_H = 236, 316
rect('panel:team', TS_W, TS_H, '#141418', '#3a3a44', 1, rx=4, opacity=0.94, extra=
     '<defs><radialGradient id="ts" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#ffffff" stop-opacity="0.10"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient></defs>'
     f'<rect x="1" y="1" width="{TS_W - 2}" height="31" fill="#202027"/><rect x="1" y="32" width="{TS_W - 2}" height="1" fill="#3a3a44"/>'
     f'<ellipse cx="{TS_W / 2}" cy="100" rx="104" ry="78" fill="url(#ts)"/>'
     f'<rect x="22" y="242" width="{TS_W - 44}" height="1" fill="#3a3a44"/>')
yframe('frame:team', TS_W, TS_H, 6)
# end of game: three buttons in a row (dark slab, the focused one a solid yellow slab that slides, black label)
rect('egb', 184, 38, '#26262e', rx=3); rect('egb:f', 184, 38, Y2K, rx=3)
STY['prk'] = (18, '#000000', 'mid', 'bold')
for it in items('endgame'): T('prk', it.split('>')[0])   # same rows as the white 'pr' labels
for t in ['FINAL', 'FINAL / OT']:   # yellow status pill between the two scores
    w = text_w(t, 15) + 24
    costume('egfin:' + t, f'<rect width="{w}" height="26" rx="13" fill="{Y2K}"/><text x="{w / 2}" y="18" font-family="{FONT}" font-size="15" font-weight="bold" fill="#000" text-anchor="middle">{esc(t)}</text>', w, 26, w / 2, 13)
costume('eg:rule', '<rect width="600" height="1" fill="#ffffff" fill-opacity="0.16"/>', 600, 1, 300, 0.5)
for t in LEAGUE_T:
    # versus + end of game: team-colour light from the top that fades into the dark stage (diagonal split)
    c1, c2 = t['c1'], t['c2']
    grad = (f'<linearGradient id="v" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c1}" stop-opacity="0.92"/>'
            f'<stop offset="0.5" stop-color="{c1}" stop-opacity="0.42"/><stop offset="1" stop-color="{c1}" stop-opacity="0"/></linearGradient>'
            f'<linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c2}" stop-opacity="0.16"/><stop offset="0.7" stop-color="{c2}" stop-opacity="0"/></linearGradient>')
    stripes = ''.join(f'<path d="M{x} 0 L{x + 60} 0 L{x - 60} 480 L{x - 120} 480 Z" fill="url(#s)"/>' for x in (60, 200, 340))
    costume(f'vsl:{t["id"]}', f'<defs>{grad}<linearGradient id="e" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="480"><stop offset="0" stop-color="#ffffff" stop-opacity="0.45"/><stop offset="0.8" stop-color="#ffffff" stop-opacity="0"/></linearGradient></defs>'
            f'<polygon points="0,0 340,0 300,480 0,480" fill="url(#v)"/>{stripes}<path d="M339 0 L299 480" stroke="url(#e)" stroke-width="2"/>', 340, 480, 160, 240)
    costume(f'vsr:{t["id"]}', f'<defs>{grad}</defs><polygon points="40,0 340,0 340,480 0,480" fill="url(#v)"/>', 340, 480, 180, 240)
    # city (tc style) over the team name (tn style) 30 px lower, centred: ONE costume 'tcn:<id>' stamped at the city's
    # centre (team select, versus, end of game). Rosters header: the 64 px logo with city + name left-aligned beside
    # it, ONE costume 'lg:<id>:hdr' stamped at the logo centre (-268, 144), labels where hh2k_match.js drew them.
    bake([at('tc', t['city'], 0, 0), at('tn', t['name'], 0, -30)], 0, 0, f'tcn:{t["id"]}')
    wc, wn = label('tc', t['city'])[1], label('tn', t['name'])[1]
    bake([(TM.logo_body(t, 64), 64, 64, 32, 32, -268, 144), at('tc', t['city'], math.floor(-226 + wc / 2 + 0.5), 158),
          at('tn', t['name'], math.floor(-226 + wn / 2 + 0.5), 130)], -268, 144, f'lg:{t["id"]}:hdr')
    T('ar', t['arena'])
T('vs', 'VS'); T('big', 'VS')
# tables (box score, rosters): 600 x 24 slabs on 26 px pitch
rect('bx:hd', 600, 24, '#2c2c35', rx=2); rect('bx:row', 600, 24, '#1a1a1f', rx=2); rect('bx:rowa', 600, 24, '#212127', rx=2)
rect('bx:tot', 600, 24, '#2a2a31', rx=2, extra='<rect width="600" height="2" fill="#ffffff" fill-opacity="0.55"/>')
costume('dot', '<circle cx="3" cy="3" r="3" fill="#ffffff"/>', 6, 6, 3, 3)   # on court (box score)
costume('ul:team', f'<rect width="130" height="3" rx="1.5" fill="{Y2K}"/>', 130, 3, 65, 1.5)
costume('marrL', tri(9, 11, 8, 270, '#ffffff'), 18, 22, 9, 11); costume('marrR', tri(9, 11, 8, 90, '#ffffff'), 18, 22, 9, 11)   # rosters team arrows
# substitutions: dark rows; focus = sliding yellow frame; the player picked for a swap = lighter slab + white notch
rect('srow', 560, 26, '#1e1e24', rx=3); rect('srow:f', 560, 26, '#2c2c35', rx=3)
rect('srow:sel', 560, 26, '#44444f', rx=3, extra='<rect width="5" height="26" fill="#ffffff"/>'); yframe('srowframe', 560, 26, 6)
for i in range(21):
    col = '#2fb34a' if i > 12 else '#e0b400' if i > 7 else '#d8202a'
    costume(f'enb:{i}', f'<rect width="70" height="8" rx="3" fill="#000" fill-opacity="0.6" stroke="#3a3a44"/><rect x="1" y="1" width="{68 * i / 20:.1f}" height="6" rx="2" fill="{col}"/>', 70, 8, 35, 4)
for t in ['TEAM OVR', 'OVR', 'QUARTERS', 'DIFFICULTY', 'TOTAL', 'SWAPS HAPPEN AT THE NEXT DEAD BALL',
          'TOP PERFORMER', 'TEAM STATS', 'PTS', 'REB', 'AST', 'FG', '3PT', 'TO']: T('colh', t)
# Table header rows: each is ONE costume 'hdr:<table>' (colh labels baked at the x the engine stamped them at, the
# same x as the table's cells), stamped at (0, row y) - load time: 5 costumes instead of 22 labels. Box score + rosters
# columns are hh2k_match.js BXC / BXH / RCH (asserted); subs, list and remap columns are the engine's cell x.
BXC = [-112, -76, -42, -8, 26, 60, 104, 156, 206, 252, 288]; BXH = ['MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'FG', '3PT', 'FT', 'TO', 'PF']
RCH = ['3PT', 'MID', 'CLS', 'DNK', 'HND', 'PAS', 'SPD', 'DEF', 'REB']
for _a in (f'const BXC = {BXC}', f'const BXH = {BXH}', f'RCH = {RCH}'): assert _a in MATCH, ('hh2k_match.js table columns out of step', _a)
def _left(t, x): return math.floor(x + label('colh', t)[1] / 2 + 0.5)   # engine: S(k, x + W(k) / 2, y), Math.round
HDR = {'box': (132, [('PLAYER', -250)] + list(zip(BXH, BXC))),
       'rosters': (90, [('#', -290), ('PLAYER', -210), ('POS', -110), ('OVR', -76)] + [(h, -36 + k * 38) for k, h in enumerate(RCH)]),
       'subs': (160, [('PLAYER', -190), ('POS', -50), ('OVR', -12), ('ENERGY', 62), ('PF', 134), ('MIN', 170), ('STATUS', 230)]),
       'list': (167, [('SETTING', _left('SETTING', -270)), ('VALUE', 170)]),
       'remap': (167, [('ACTION', _left('ACTION', -270)), ('KEYBOARD', 90), ('CONTROLLER', 220)])}
for _k, (_y, _cols) in HDR.items(): bake([at('colh', t, x, _y) for t, x in _cols], 0, _y, 'hdr:' + _k)
for t in ['HOME', 'AWAY', 'ON COURT']: T('tag', t)
for t in ['YOU', 'SUB PENDING']: T('tagy', t)
T('tagg', 'CPU')
for t in ['FOULED OUT', 'OUT']: T('tagr', t)
for t in ['PG', 'SG', 'SF', 'PF', 'C', 'BN']: T('pos', t)
T('ttl', 'SUBSTITUTIONS'); T('ttl', 'ROSTERS')
for t in ['SHOOT', 'PASS', 'LOB', 'ICON PASS', 'STEAL', 'BLOCK', 'SWITCH', 'INTENSE D', 'TEAM', 'SIDE', 'TIP OFF', 'SWAP']: T('hint', t)

# ---- stage backdrops (static art lives in the backdrop, never re-stamped) ----
def backdrop(name, body):
    body = vtext.outline(body)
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
# Title: the Heat Hoops logo the user supplied (purple/navy field, red/blue split badge with the white
# cat-and-ball mark, heavy italic cyan HH). Redrawn as vector; the cat silhouette is an approximation.
CAT = ('<g fill="#fff">'
       '<path d="M-6 -30 L-2 -40 L2 -31 Z M6 -31 L10 -40 L13 -29 Z"/>'          # ears
       '<ellipse cx="4" cy="-24" rx="10" ry="9"/>'                                   # head
       '<path d="M-4 -16 Q-14 -2 -8 10 L-2 10 Q-6 -2 4 -14 Z"/>'                     # back
       '<path d="M4 -16 Q16 -8 10 6 L2 8 Z"/>'                                       # chest
       '<path d="M-8 8 L-18 30 L-12 32 L-2 12 Z"/>'                                  # standing leg
       '<path d="M8 4 L28 14 L26 20 L4 12 Z"/>'                                      # kicking leg
       '<path d="M-6 -6 Q-30 -10 -34 -30" stroke="#fff" stroke-width="4" fill="none" stroke-linecap="round"/>'   # tail
       '<path d="M10 -10 L24 -20" stroke="#fff" stroke-width="4" stroke-linecap="round"/></g>'
       '<g transform="translate(34 22)"><circle r="9" fill="#fff"/><path d="M-9 0 H9 M0 -9 V9 M-6 -6 Q-2 0 -6 6 M6 -6 Q2 0 6 6" stroke="#1a2a8a" stroke-width="1.4" fill="none"/></g>')
BADGE = ('<g transform="translate(168 176) skewX(-6)">'
         '<path d="M-62 -62 H62 L-62 62 Z" fill="#e0202a"/><path d="M62 -62 V62 H-62 Z" fill="#1f3fc8"/>'
         '<rect x="-62" y="-62" width="124" height="124" fill="none" stroke="#fff" stroke-width="4"/>'
         f'<g transform="translate(-2 4) scale(1.35)">{CAT}</g></g>')
def slant_text(x, y, size, fill, text, ls=0, stroke=None):
    st = f' stroke="{stroke}" stroke-width="3" paint-order="stroke"' if stroke else ''
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="bold" font-style="italic" fill="{fill}"'
            f' letter-spacing="{ls}"{st}>{esc(text)}</text>')
PW = text_w('STANDARD EDITION', 18) + 15 * 3 + 30   # letter-spacing 3 x 15 gaps + padding
# 2K26 dark stage shared by the title (BG 3) and profiles (BG 6): near-black vignette, ceiling light bars with soft
# cones, a faint floor with a court arc. Static backdrop art (never stamped).
STAGE_DEFS = ('<linearGradient id="cone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.16"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>'
    '<radialGradient id="vig" cx="0.5" cy="0.42" r="0.75"><stop offset="0" stop-color="#1c1d24"/><stop offset="1" stop-color="#0b0b0d"/></radialGradient>'
    '<linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#16171d" stop-opacity="0"/><stop offset="1" stop-color="#1d1e25" stop-opacity="0.9"/></linearGradient>')
def stage_art(cones, floor_y=410):
    """cones = [(bar x, bottom x)]: a light bar at the top and a cone falling to bottom x."""
    out = '<rect width="640" height="480" fill="url(#vig)"/>'
    out += ''.join(f'<polygon points="{x - 12},0 {x + 12},0 {bx + 80},480 {bx - 80},480" fill="url(#cone)"/>' for x, bx in cones)
    out += ''.join(f'<rect x="{x - 22}" y="6" width="44" height="5" rx="2" fill="#ffffff" fill-opacity="0.55"/>' for x, _ in cones)
    out += (f'<rect y="{floor_y}" width="640" height="{480 - floor_y}" fill="url(#floor)"/>'
            f'<rect y="{floor_y}" width="640" height="1" fill="#ffffff" fill-opacity="0.06"/>'
            f'<ellipse cx="320" cy="{floor_y + 70}" rx="250" ry="46" fill="none" stroke="#ffffff" stroke-opacity="0.05" stroke-width="2"/>')
    return out
# Title: dark 2K26 stage + the Heat Hoops logo (red/blue split badge with the white cat-and-ball mark, heavy italic
# cyan HH; the purple/navy field of the supplied logo is kept as a soft glow behind it). "PRESS [chip] TO START" and
# the version line are stamped by the engine (centred / bottom-right, clear of the edges).
title_bd = backdrop('title', '<defs>' + STAGE_DEFS
    + '<radialGradient id="brand" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#4a1d7a" stop-opacity="0.55"/><stop offset="0.6" stop-color="#241a5c" stop-opacity="0.3"/><stop offset="1" stop-color="#0b1030" stop-opacity="0"/></radialGradient></defs>'
    + stage_art(((180, 250), (320, 320), (460, 390)))
    + '<ellipse cx="316" cy="206" rx="290" ry="170" fill="url(#brand)"/>'
    + BADGE
    + slant_text(252, 196, 110, '#2fd8f0', 'HH', -4, '#0b1030') + slant_text(420, 196, 74, '#ffffff', '2K', 0, '#0b1030')
    + slant_text(256, 236, 22, '#ffffff', 'HEAT HOOPS', 9)
    + f'<rect x="256" y="252" width="{PW}" height="34" rx="17" fill="#ffffff"/>'
    + f'<text x="{256 + PW / 2}" y="276" font-family="{FONT}" font-size="18" font-weight="bold" font-style="italic" fill="#241a5c" text-anchor="middle" letter-spacing="3">STANDARD EDITION</text>'
    + f'<text x="320" y="326" font-family="{FONT}" font-size="12" font-weight="bold" fill="#9aa3c8" text-anchor="middle" letter-spacing="4">JOCKSTAR GAMES</text>'
    + '<rect x="250" y="342" width="140" height="2" fill="#E8334A" fill-opacity="0.8"/>')
shell_bd = backdrop('shell', '<rect width="640" height="480" fill="#0d1017"/>'
    '<g stroke="#ffffff" stroke-opacity="0.035" stroke-width="3" fill="none"><circle cx="320" cy="250" r="120"/><line x1="320" y1="56" x2="320" y2="444"/><path d="M0 120 H150 V380 H0"/><path d="M640 120 H490 V380 H640"/></g>'
    '<rect x="0" y="0" width="640" height="56" fill="#141925"/><rect x="0" y="56" width="640" height="2" fill="#d8202a"/>'
    '<rect x="0" y="444" width="640" height="36" fill="#141925"/><rect x="0" y="444" width="640" height="1" fill="#2a3142"/>')
# BG 5: settings/controls/coming-soon (ref 1): near-black stage with soft ceiling spotlights and ONE static
# panel (header strip + body + bottom hint strip). Rows are stamped on top; nothing here is re-stamped per frame.
SPOT = ''.join(f'<polygon points="{x - 18},0 {x + 18},0 {x + 120},480 {x - 120},480" fill="url(#sp)"/><rect x="{x - 24}" y="0" width="48" height="5" rx="2" fill="#ffffff" fill-opacity="0.5"/>' for x in (130, 510))
panel_bd = backdrop('panel', '<defs><linearGradient id="sp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.10"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient></defs>'
    '<rect width="640" height="480" fill="#0b0b0d"/>' + SPOT +
    '<rect x="20" y="58" width="600" height="410" fill="#141418" fill-opacity="0.96" stroke="#3a3a44" stroke-width="1"/>'
    '<rect x="20" y="58" width="600" height="30" fill="#1f1f25"/><rect x="20" y="88" width="600" height="1" fill="#3a3a44"/>'
    '<rect x="20" y="440" width="600" height="28" fill="#0e0e11"/><rect x="20" y="440" width="600" height="1" fill="#3a3a44"/>')
# BG 6: profiles: the same dark 2K26 stage as the title, one light over each card
stage_bd = backdrop('stage', '<defs>' + STAGE_DEFS + '</defs>' + stage_art(((120, 120), (320, 320), (520, 520))))
black_bd = backdrop('black', '<rect width="640" height="480" fill="#000"/>')
BACKDROPS = [black_bd, splash_bd, title_bd, shell_bd, panel_bd, stage_bd]   # numbers 1..6 = BG values in hh2k_menu.js

# ======================= cols screen (Options/Features) art =======================
# Backdrop 'cols' = BG 7 in hh2k_menu.js colsDraw (ref 4). Static: near-black room, ceiling light bars, spotlight cones,
# gold textured title block with gear + title (title text from the 'options' MENUS row), original silhouette.
# Labels: column heads (cols:h style), items (cols:i white, cols:s selected yellow) - from the same row. The whole
# column block is ONE costume per selected item, 'cols:s:<item>' (heads + every item, that one yellow), stamped at
# (0, 0) (load time: 11 costumes instead of 25). Layout shared with hh2k_menu.js COLS_* (asserted).
STY.update({'cols:h': (20, '#ffffff', 'start', 'normal'), 'cols:i': (15, '#ffffff', 'start', 'bold'), 'cols:s': (16, '#EEF000', 'start', 'bold')})   # ref 4: heads larger, medium weight
COLS_X, COLS_HY, COLS_Y0, COLS_DY, COLS_IN = [EDGE_B - 320, -110, 24], 112, 80, 33, 7
assert f'COLS_X = [EDGE_B, {COLS_X[1]}, {COLS_X[2]}], COLS_HY = {COLS_HY}, COLS_Y0 = {COLS_Y0}, COLS_DY = {COLS_DY}, COLS_IN = {COLS_IN}' in MENU, 'hh2k_menu.js COLS_* out of step'
for mid, title, kind, its, back in MENUS:
    if kind != 'cols': continue
    cols = []
    for it in items(mid):
        if it[0] == '#': cols.append((it[1:], [])); continue
        cols[-1][1].append(it.split('>')[0])
        if '>soon:' in it: T('big', it.split('>')[0]); T('subm', 'ARRIVES IN PHASE ' + it.split('>soon:')[1])
    for sc_, (h_, its_) in enumerate(cols):
        for si, sel in enumerate(its_):
            parts = []
            for c, (head, labs) in enumerate(cols):
                parts.append(at('cols:h', head, COLS_X[c], COLS_HY))
                parts += [at('cols:s' if (c, i) == (sc_, si) else 'cols:i', lab, COLS_X[c] + COLS_IN, COLS_Y0 - i * COLS_DY) for i, lab in enumerate(labs)]
            bake(parts, 0, 0, 'cols:s:' + sel)
    COLS_TITLE = title
def _gear(cx, cy, r):
    teeth = ''.join(f'<rect x="{cx - 1.6:.1f}" y="{cy - r - 2.4:.1f}" width="3.2" height="4" transform="rotate({a} {cx} {cy})"/>' for a in range(0, 360, 45))
    return (f'<g fill="#fff">{teeth}<circle cx="{cx}" cy="{cy}" r="{r}"/></g><circle cx="{cx}" cy="{cy}" r="{r * 0.45:.1f}" fill="#3a2f08"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r * 0.78:.1f}" fill="none" stroke="#3a2f08" stroke-width="1"/>')
_topo = ''.join(f'<path d="M0 {12 + 12 * i} C 45 {0 + 12 * i}, 100 {30 + 12 * i}, 140 {10 + 12 * i} S 186 {22 + 12 * i}, 192 {6 + 12 * i}" />' for i in range(8))   # stays inside the 192 x 116 block
_bar = lambda x, y, w, rot: (f'<g transform="translate({x} {y}) rotate({rot})"><rect x="{-w / 2 - 6}" y="-8" width="{w + 12}" height="16" rx="6" fill="#fff" opacity="0.10"/>'
                              f'<rect x="{-w / 2}" y="-3.5" width="{w}" height="7" rx="2" fill="#f4f4f0"/></g>')
_cone = lambda x, w0, w1, op: f'<path d="M{x - w0} 0 L{x + w0} 0 L{x + w1} 480 L{x - w1} 480 Z" fill="url(#cone)" opacity="{op}"/>'
# Original player silhouette shared by the cols and arena backdrops (static art, drawn once into the backdrop).
def _cr(pts):
    # Catmull-Rom through pts -> cubic bezier segments (no initial M)
    s = ''
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6); c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        s += f' C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}'
    return s
def _limb(j):
    # j = [(x, y, halfwidth)...]: tapered limb with smooth sides and round caps
    L, R = [], []
    for i, (x, y, w) in enumerate(j):
        a = j[max(i - 1, 0)]; b = j[min(i + 1, len(j) - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]; n = math.hypot(tx, ty) or 1; nx, ny = -ty / n, tx / n
        L.append((x + nx * w, y + ny * w)); R.append((x - nx * w, y - ny * w))
    we, ws = j[-1][2], j[0][2]
    return (f'M{L[0][0]:.1f} {L[0][1]:.1f}' + _cr(L) + f' A{we} {we} 0 0 1 {R[-1][0]:.1f} {R[-1][1]:.1f}'
            + _cr(R[::-1]) + f' A{ws} {ws} 0 0 1 {L[0][0]:.1f} {L[0][1]:.1f} Z')
# Local frame: feet on y=0, x right; crouched dribble, ~7.5 heads standing (head 42 tall).
_SKIN = [
    'M-25 -264 C-25 -278 -16 -284 -8 -284 C3 -284 9 -276 8 -264 C8 -258 6 -254 3 -251 L2 -246 C-4 -243 -12 -243 -18 -247 C-23 -251 -25 -257 -25 -264 Z',   # head
    'M-16 -250 L2 -250 L6 -236 C18 -234 30 -230 38 -220 L-54 -216 C-46 -228 -30 -236 -18 -238 Z',   # neck + trapezius                                                                                 # neck
    _limb([(-46, -220, 13), (-58, -198, 11), (-66, -176, 8.5), (-74, -152, 7.5), (-86, -128, 6.5)]),                       # ball arm
    'M-96 -126 C-104 -120 -106 -110 -100 -106 C-92 -104 -82 -108 -80 -116 C-80 -126 -88 -132 -96 -126 Z',                 # ball hand
    _limb([(32, -222, 12.5), (42, -198, 10.5), (48, -176, 8.2), (56, -156, 7), (64, -142, 6)]),                              # guard arm
    _limb([(-18, -122, 16), (-32, -98, 14), (-48, -72, 10.5), (-48, -58, 10), (-46, -36, 7.5), (-42, -14, 6)]),                            # lead leg
    _limb([(14, -122, 16), (24, -98, 14), (34, -72, 10.5), (40, -60, 10), (52, -38, 7.5), (62, -18, 6)]),                                 # back leg
    'M-60 -14 C-60 -22 -50 -22 -36 -20 C-26 -18 -20 -10 -20 -3 L-20 0 L-64 0 C-66 -4 -64 -10 -60 -14 Z',                    # lead shoe
    'M50 -24 C58 -28 70 -22 76 -12 C80 -6 82 -2 80 0 L50 0 C46 -6 46 -18 50 -24 Z',                                          # back shoe
]
_JERSEY = ('M-22 -236 C-30 -234 -38 -232 -44 -226 C-50 -214 -54 -204 -52 -190 C-46 -172 -38 -154 -34 -136 '
           'C-14 -131 8 -131 26 -137 C28 -154 32 -170 38 -186 C40 -200 38 -214 32 -228 C24 -232 12 -234 6 -236 '
           'C0 -228 -16 -228 -22 -236 Z')
_SHORTS = ('M-36 -141 C-14 -135 8 -135 28 -143 C34 -126 40 -108 46 -88 C36 -82 26 -82 18 -84 C14 -94 10 -104 2 -112 '
           'C-8 -102 -18 -90 -28 -78 C-38 -80 -48 -84 -56 -90 C-50 -108 -42 -126 -36 -141 Z')
_SEAMS = ('M-22 -236 C-16 -228 0 -228 6 -236 '               # neckline
          'M-35 -137 C-14 -131 8 -131 27 -139 '               # waistband
          'M-54 -94 C-46 -88 -36 -84 -28 -82 M44 -92 C36 -87 28 -86 20 -88')   # shorts hems
_LEAN = 'rotate(-7 0 -135)'
def _parts(white):
    U = [_SKIN[0], _SKIN[1]] + ([_SKIN[2], _SKIN[3]] if white else [_SKIN[4]])
    L = ([_SKIN[5], _SKIN[7]] if white else [_SKIN[6], _SKIN[8]]) + [_SHORTS]
    return U, L
def _grp(U, L, extra=''):
    return (f'<g transform="{_LEAN}">' + ''.join(f'<path d="{d}"/>' for d in U) + '</g>' + ''.join(f'<path d="{d}"/>' for d in L) + extra)
def player_sil(x, y, s=1.0, mirror=False, gid='pb'):
    """Original dribbling-player silhouette (no face/number/logo). Dark #121318 body, white rim left, orange rim right."""
    sx = -s if mirror else s
    wr, orr = ('#ff7a1a', '#ffffff') if mirror else ('#ffffff', '#ff7a1a')
    bx, by, br = -91, -80, 17
    ball = (f'<circle cx="{bx}" cy="{by}" r="{br}" fill="url(#{gid})"/>'
            f'<g fill="none" stroke="#2a1004" stroke-width="1.4"><path d="M{bx-br} {by} H{bx+br} M{bx} {by-br} V{by+br}"/>'
            f'<path d="M{bx-13} {by-14} Q{bx-4} {by} {bx-13} {by+14} M{bx+13} {by-14} Q{bx+4} {by} {bx+13} {by+14}"/></g>'
            f'<path d="M{bx-br+2} {by-6} A{br-1} {br-1} 0 0 1 {bx-6} {by-br+2}" stroke="#ffd2a0" stroke-opacity="0.7" stroke-width="1.6" fill="none"/>')
    return (f'<defs><radialGradient id="{gid}" cx="0.6" cy="0.35" r="0.75"><stop offset="0" stop-color="#ff9a3a"/><stop offset="1" stop-color="#7a2e05"/></radialGradient></defs>'
        f'<ellipse cx="{x}" cy="{y + 2}" rx="{95 * s:.0f}" ry="{9 * s:.0f}" fill="#000" fill-opacity="0.55"/>'
        f'<g transform="translate({x} {y}) scale({sx} {s})">'
        f'<g transform="translate(-1.8 -1)" fill="{wr}" opacity="0.85">{_grp(*_parts(True))}</g>'
        f'<g transform="translate(1.8 -0.6)" fill="{orr}" opacity="0.75">{_grp(*_parts(False))}</g>'
        f'<g fill="#121318">{_grp(_SKIN[:5], _SKIN[5:] + [_SHORTS])}</g>'
        f'<g transform="{_LEAN}"><path d="{_JERSEY}" fill="#17181f"/></g><path d="{_SHORTS}" fill="#15161c"/>'
        f'<g fill="none" stroke="#07080b" stroke-width="1.6" stroke-linecap="round"><g transform="{_LEAN}"><path d="M-22 -236 C-16 -228 0 -228 6 -236 M-35 -137 C-14 -131 8 -131 27 -139"/></g>'
        f'<path d="M-54 -94 C-46 -88 -36 -84 -28 -82 M44 -92 C36 -87 28 -86 20 -88"/></g>'
        f'<ellipse cx="{bx}" cy="2" rx="14" ry="3" fill="#000" fill-opacity="0.5"/>'
        + ball + '</g>')
cols_bd = backdrop('cols',
    '<defs><linearGradient id="cone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.10"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>'
    '<radialGradient id="spot" cx="0.5" cy="0.45" r="0.5"><stop offset="0" stop-color="#3a3a40" stop-opacity="0.9"/><stop offset="1" stop-color="#0b0b0d" stop-opacity="0"/></radialGradient>'
    '<linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6b5a12"/><stop offset="0.5" stop-color="#3e340b"/><stop offset="1" stop-color="#17140a"/></linearGradient>'
    '<linearGradient id="goldfade" x1="0" y1="0" x2="0" y2="1"><stop offset="0.55" stop-color="#0b0b0d" stop-opacity="0"/><stop offset="1" stop-color="#0b0b0d" stop-opacity="0.85"/></linearGradient></defs>'
    '<rect width="640" height="480" fill="#0b0b0d"/>'
    '<ellipse cx="490" cy="250" rx="200" ry="230" fill="url(#spot)"/>'
    + _cone(150, 30, 120, 1) + _cone(380, 26, 110, 0.8) + _cone(560, 26, 110, 0.8)
    + '<rect x="24" y="0" width="192" height="116" fill="url(#gold)"/>'
    + f'<g stroke="#e6c84a" stroke-opacity="0.22" stroke-width="0.8" fill="none" transform="translate(24 0)">{_topo}</g>'
    + '<rect x="24" y="0" width="192" height="116" fill="url(#goldfade)"/>'
    + _bar(120, 30, 84, 8) + _bar(372, 86, 70, 6) + _bar(574, 118, 66, 8)
    + player_sil(530, 452, 1.15, gid='pbc')
    + _gear(EDGE_B + 9, 62, 9)
    + f'<text x="{EDGE_B + 24}" y="69" font-family="{FONT}" font-size="19" font-weight="bold" fill="#fff">{esc(COLS_TITLE)}</text>')
BACKDROPS.append(cols_bd)   # = BG 7 (cols screen)
# ======================= end cols screen art =======================
# 2K26 home / sub-menu backdrop: near-black arena, light bars + spotlight cones from the ceiling, and an
# ORIGINAL vector silhouette (dark figure with rim light, dribbling) on the right. Static: never re-stamped.
ARENA_DEFS = ('<defs>'
    '<linearGradient id="cone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.20"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>'
    '<radialGradient id="pool" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#ffffff" stop-opacity="0.16"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>'
    '<radialGradient id="vig" cx="0.72" cy="0.45" r="0.75"><stop offset="0" stop-color="#1c1d24"/><stop offset="1" stop-color="#0b0b0d"/></radialGradient>'
    '<radialGradient id="ball" cx="0.35" cy="0.35" r="0.7"><stop offset="0" stop-color="#ff9a3a"/><stop offset="1" stop-color="#9a3d08"/></radialGradient>'
    '</defs>')
CONES = ''.join(f'<polygon points="{x - 12},0 {x + 12},0 {x + 70 + dx},480 {x - 70 + dx},480" fill="url(#cone)"/>' for x, dx in ((380, -40), (500, 0), (610, 40)))
BARS = ''.join(f'<rect x="{x}" y="6" width="44" height="5" rx="2" fill="#ffffff" fill-opacity="0.55"/>' for x in (358, 478, 588))
ARENA_SVG = (ARENA_DEFS + '<rect width="640" height="480" fill="url(#vig)"/>' + CONES + BARS
    + '<ellipse cx="510" cy="462" rx="150" ry="26" fill="url(#pool)"/>'
    + player_sil(520, 458, 1.2, gid='pba')
    + '<rect y="380" width="640" height="100" fill="#0b0b0d" fill-opacity="0.35"/>')
arena_bd = backdrop('arena', ARENA_SVG)
BACKDROPS.append(arena_bd)   # = BG 8 (2K26 home); hub_<tab> backdrops follow as BG 9.. in tab order
for _tid in SCR['home'][3].split(';'):   # BG 9 + tab index. A tab without a sub-menu (SETTINGS) keeps its number with a
    # tiny placeholder (the old full arena + panel copy was never shown and cost a warm-up raster at boot)
    if _tid in HUB_PANELS: BACKDROPS.append(backdrop('hub_' + _tid, ARENA_SVG + HUB_PANELS[_tid]))
    else: BACKDROPS.append(backdrop('spare_' + _tid, '<rect width="640" height="480" fill="#0b0b0d"/>'))
# Match screens (team select, versus, box score, subs, end of game, rosters): 2K26 dark stage - near-black
# vignette lit from the top, three ceiling light bars with soft cones, faint floor glow. Static, never stamped.
# Appended LAST so no earlier backdrop number moves; hh2k_match.js finds it by name ('match') once at load.
MCONE = ''.join(f'<polygon points="{x - 14},0 {x + 14},0 {x + 112 + dx},480 {x - 112 + dx},480" fill="url(#mc)"/>'
                f'<rect x="{x - 22}" y="4" width="44" height="5" rx="2" fill="#ffffff" fill-opacity="0.5"/>' for x, dx in ((110, -30), (320, 0), (530, 30)))
BACKDROPS.append(backdrop('match', '<defs>'
    '<radialGradient id="mv" cx="0.5" cy="0.15" r="0.9"><stop offset="0" stop-color="#1c1d24"/><stop offset="1" stop-color="#0b0b0d"/></radialGradient>'
    '<linearGradient id="mc" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.12"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>'
    '<radialGradient id="mf" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#ffffff" stop-opacity="0.06"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>'
    '</defs><rect width="640" height="480" fill="url(#mv)"/>' + MCONE
    + '<ellipse cx="320" cy="478" rx="340" ry="70" fill="url(#mf)"/>'))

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

# ---- identical costumes (same SVG, size and rotation centre, e.g. k:Enter / k:NumpadEnter, run frames 0 / 2):
# keep ONE, named 'key1=key2=...@width'; the engine maps every key to it at load (hh2k_menu.js loadCostumes).
_seen = {}
for c in list(costumes):
    k = (c['assetId'], c['rotationCenterX'], c['rotationCenterY'], c['name'].rsplit('@', 1)[1])
    if k in _seen:
        keep = _seen[k]; keep['name'] = keep['name'].rsplit('@', 1)[0] + '=' + c['name']; costumes.remove(c)
    else: _seen[k] = c
assert not any('=' in k for k in KEYS), 'costume keys must not contain "=" (alias separator)'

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
# Two copies of the stamp loop: the plain one (every game frame, most menus) and, when the list holds a tinted stamp
# (TINT colour variants: black row text on the yellow slab), one that also sets the brightness effect - only on
# stamps where it changes - and clears it after. Plain frames pay one Boolean per redraw, nothing per stamp.
REDRAW = 'hh redraw'
def stamp_loop(tinted):
    return REPEAT(R_(H('drawCount')), [
        menu_input('looks_switchcostumeto', 'looks_costume', 'COSTUME', costumes[0]['name'], H('drawC', I=R_(var('hh i')))),
        *([IF(H('drawFx', I=R_(var('hh i'))), [blk2('looks_seteffectto', {'VALUE': R_(H('drawB'))}, fields={'EFFECT': ['BRIGHTNESS', None]})])] if tinted else []),
        goto(R_(H('drawX', I=R_(var('hh i')))), R_(H('drawY', I=R_(var('hh i'))))),
        blk2('motion_pointindirection', {'DIRECTION': R_(H('drawD', I=R_(var('hh i'))))}),
        stamp,
        changev('hh i', N_(1)),
    ])
proc_def(REDRAW, [], [], [
    H('redrawBegin'),
    blk2('pen_clear'),
    menu_input('looks_switchbackdropto', 'looks_backdrops', 'BACKDROP', 'black', H('backdrop')),
    setv('hh i', N_(1)),
    IFELSE(H('drawTinted'), [stamp_loop(True), blk2('looks_cleargraphiceffects')], [stamp_loop(False)]),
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
