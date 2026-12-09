# HEAT HOOPS 2K - league data (30 original teams) and team logos. Imported by gen/build.py.
#
# Teams 0-9 come from the old MyCOURT build (reference/old_rosters.json: names, colours, player cards and
# ratings), except Northgate (4), whose old roster was a copy of Wickmere's: it gets its own original roster.
# Teams 10-29 are new and original. No NBA team names, logos or players.
#
# Logos are hand-built vector emblems (one per team) on a badge, authored in a 100x100 box and rendered at
# each size they are shown at (rule 2: no runtime scaling).
import json, os, random

HERE = os.path.dirname(os.path.abspath(__file__))
OLD = json.load(open(os.path.join(HERE, '..', 'reference', 'old_rosters.json')))

# id: (city, name, abbr, c1 primary, c2 secondary, emblem, badge shape, arena, tier OVR for generated rosters)
TEAMS = [
 ('WICKMERE', 'HEAT', 'WIC', '#c8102e', '#f5a623', 'flame', 'circle', 'WICKMERE FIELDHOUSE', 0),
 ('HARBOR CITY', 'WAVES', 'HCW', '#0b3d91', '#35c4e8', 'wave', 'circle', 'HARBOR CITY ARENA', 0),
 ('IRONRIDGE', 'FORGE', 'IRF', '#e2601a', '#23262d', 'anvil', 'shield', 'THE FOUNDRY', 0),
 ('SOLANO', 'SUNS', 'SOL', '#5b2a86', '#ffb81c', 'sun', 'circle', 'SOLANO CENTER', 0),
 ('NORTHGATE', 'WOLVES', 'NGW', '#1e5e3b', '#c9d1d9', 'wolf', 'shield', 'NORTHGATE DEN', 79),
 ('BAYLINE', 'KINGS', 'BAY', '#d6249f', '#1a1a2e', 'crown', 'shield', 'BAYLINE PALACE', 0),
 ('SAVAGE', 'BEES', 'SAV', '#2b1458', '#ffd400', 'bee', 'hex', 'THE HIVE', 0),
 ('VANCOUVER', 'BLIZZARD', 'VAN', '#101425', '#8fd3ff', 'snow', 'hex', 'VANCOUVER ICEHOUSE', 0),
 ('VIRGINIA', 'FLEET', 'VAF', '#1b84d4', '#0a2342', 'anchor', 'circle', 'VIRGINIA HARBORDOME', 0),
 ('CLOVER', 'BLUE EAGLES', 'CBE', '#0f2470', '#c9a227', 'eagle', 'shield', 'CLOVER COLISEUM', 0),
 ('REDSTONE', 'COMETS', 'RED', '#e4572e', '#1d1e2c', 'comet', 'circle', 'REDSTONE ARENA', 82),
 ('ASHFORD', 'VIPERS', 'ASH', '#3f8f1f', '#141414', 'viper', 'diamond', 'THE PIT', 78),
 ('LAKESHORE', 'STORM', 'LAK', '#4b5d7e', '#ffe14d', 'storm', 'hex', 'LAKESHORE GARDEN', 80),
 ('GRANITE', 'PEAKS', 'GRA', '#3c4a5c', '#a7c4e0', 'peaks', 'shield', 'SUMMIT CENTER', 77),
 ('CORAL BAY', 'BARRACUDAS', 'CBB', '#ff6f61', '#0b4f6c', 'fish', 'circle', 'CORAL BAY ARENA', 79),
 ('SILVERTON', 'BOLTS', 'SIL', '#0d1b2a', '#f9c80e', 'bolt', 'diamond', 'SILVERTON POWERHOUSE', 84),
 ('DUNE CITY', 'NOMADS', 'DUN', '#b5835a', '#5a2e17', 'dunes', 'circle', 'DUNE CITY DOME', 76),
 ('EMBER FALLS', 'FIREBIRDS', 'EMB', '#7a1f2b', '#ff9f1c', 'firebird', 'shield', 'EMBER FALLS FIELDHOUSE', 83),
 ('KINGSPORT', 'KNIGHTS', 'KNI', '#3a3a3a', '#c0c0c0', 'knight', 'shield', 'KINGSPORT KEEP', 81),
 ('COPPER VALLEY', 'MINERS', 'COP', '#b87333', '#1c1c1c', 'picks', 'hex', 'THE MINE SHAFT', 75),
 ('HIGHLAND', 'STAGS', 'HIG', '#4a2c1d', '#d9b26f', 'stag', 'shield', 'HIGHLAND LODGE', 78),
 ('RIVERBEND', 'RAPIDS', 'RIV', '#0e7c86', '#a8e6cf', 'rapids', 'circle', 'RIVERBEND ARENA', 80),
 ('TIDEWATER', 'SHARKS', 'TID', '#2f5f80', '#d3e3ef', 'shark', 'circle', 'TIDEWATER TANK', 82),
 ('PINECREST', 'EVERGREENS', 'PIN', '#14452f', '#e3c567', 'tree', 'shield', 'PINECREST PAVILION', 77),
 ('STARLIGHT', 'ORBIT', 'STA', '#1b1f6b', '#7cf0ff', 'orbit', 'circle', 'STARLIGHT OBSERVATORY', 85),
 ('FORT HALE', 'SENTINELS', 'FHS', '#2f3e46', '#e07a5f', 'tower', 'shield', 'FORT HALE ARMORY', 79),
 ('MONARCH BAY', 'MONARCHS', 'MON', '#f28c28', '#1b1b1b', 'butterfly', 'diamond', 'MONARCH BAY GARDENS', 76),
 ('BRIGHTWATER', 'OWLS', 'BRI', '#6a4c93', '#f4d35e', 'owl', 'hex', 'BRIGHTWATER NEST', 80),
 ('RIDGEVIEW', 'FOXES', 'RID', '#1f3b4d', '#f28a3c', 'fox', 'circle', 'RIDGEVIEW DEN', 81),
 ('NEON CITY', 'PULSE', 'NEO', '#111111', '#39ff14', 'pulse', 'hex', 'NEON CITY ARENA', 84),
]
POS = ['PG', 'SG', 'SF', 'PF', 'C']
ARCH = {'PG': 'FLOOR GENERAL', 'SG': 'SHOOTER', 'SF': 'SLASHER', 'PF': 'STRETCH BIG', 'C': 'RIM PROTECTOR'}
HEIGHT = {'PG': 74, 'SG': 77, 'SF': 79, 'PF': 81, 'C': 84}

# invented names for the generated rosters (initial + last name is what the game shows)
FIRST = ('Aaron Adrian Ari Bastian Beau Bryce Cal Cameron Cedric Colby Dante Darius Dexter Dorian Eli Emeka Ezra Felix '
         'Gavin Grady Hollis Idris Isaac Jace Jalen Jarell Kai Kellan Kendric Lamar Leon Luca Malik Marlo Mateo Milo Nash '
         'Nico Obi Omar Orrin Pierce Quentin Rashad Reggie Rhys Rocco Roman Silas Soren Tariq Teo Theo Tobias Trey Tyrell '
         'Uriel Vance Vaughn Wes Xavier Yusuf Zane Zeke').split()
LAST = ('Abernath Ackerly Adeyemi Albrecht Ambrose Arkwright Ashworth Avellan Bancroft Barlowe Beaumont Blackwood '
        'Blakemore Bramwell Calloway Carraway Castellano Chadwick Corrigan Crestwood Dalgliesh Darrow Dellacorte '
        'Dunleavy Eastwick Ellingham Elsworth Fairbanks Falkner Farrington Fenwick Galloway Garrick Gentry Glenmore '
        'Greaves Halloran Hargrove Hawthorne Hendricks Holloran Huxley Ingersoll Iverson Jarrell Kavanagh Keswick '
        'Kingsley Lachlan Langford Larkspur Lindell Lockridge Madsen Mallory Marchand Merriweather Montrose Moreland '
        'Nakamura Northam Oakhurst Odalys Okeke Osgood Pemberton Penrose Quarles Radford Ramsdell Ravenscroft '
        'Redmond Renwick Rockford Rothwell Saltonstall Sandoval Sterling Stoddard Strand Sutcliffe Tallis Thackeray '
        'Thorne Townsend Trevane Underhill Valcourt Vanterpool Wakefield Warrick Westbrook Whitlock Wilder Winslow '
        'Wyndham Yardley Yates Zubiri Achebe Balogun Delaney Esposito Fontaine Gallardo Hollister Ibarra Juarez '
        'Kessling Laurent Moreau Navarro Okafor Petrov Quintero Rasmussen Santoro Tanaka Ulrich Varga Whitaker').split()
# 'Westbrook' and 'Iverson' are real NBA surnames: drop them so no generated player can read as a real one
LAST = [l for l in LAST if l not in ('Westbrook', 'Iverson')]

def clamp(v, lo=25, hi=99): return max(lo, min(hi, int(round(v))))

def ratings(pos, ovr, ins, mid, three, pas, per, reb, blk, rnd):
    """One rating row (0-99) from the core attributes. Archetype shapes the rest."""
    guard = pos in ('PG', 'SG'); big = pos in ('PF', 'C')
    layup = clamp((ins * 2 + ovr) / 3)
    dunk = clamp(ins + (4 if big else -4 if pos == 'SF' else -16) + rnd.randint(-3, 3))
    ft = clamp(mid * 0.55 + three * 0.45 + rnd.randint(-2, 2))
    handle = clamp((pas * 0.6 + ovr * 0.4) + (4 if pos == 'PG' else 0 if guard else -6 if pos == 'SF' else -16))
    speed = clamp(ovr * 0.5 + {'PG': 42, 'SG': 39, 'SF': 36, 'PF': 30, 'C': 26}[pos] + rnd.randint(-3, 3))
    steal = clamp(per + (2 if guard else -6) + rnd.randint(-3, 3))
    return dict(close=ins, mid=mid, three=three, layup=layup, dunk=dunk, ft=ft, handle=handle, pass_=pas,
                speed=speed, defense=per, steal=steal, block=blk, reb=reb)

def gen_player(pos, ovr, rnd):
    j = lambda: rnd.randint(-4, 4)
    t = {'PG': (ovr - 8, ovr + 1, ovr + 1, ovr + 3, ovr - 2, ovr - 22, ovr - 30),
         'SG': (ovr - 6, ovr + 2, ovr + 3, ovr - 6, ovr - 2, ovr - 20, ovr - 28),
         'SF': (ovr + 1, ovr - 1, ovr - 3, ovr - 8, ovr, ovr - 12, ovr - 20),
         'PF': (ovr + 3, ovr - 4, ovr - 6, ovr - 14, ovr - 6, ovr + 1, ovr - 4),
         'C':  (ovr + 5, ovr - 10, ovr - 16, ovr - 18, ovr - 8, ovr + 4, ovr + 3)}[pos]
    ins, mid, three, pas, per, reb, blk = (clamp(v + j()) for v in t)
    return ratings(pos, ovr, ins, mid, three, pas, per, reb, blk, rnd)

def build_league():
    """Returns teams [{...}] and players [{...}] (10 per team: 5 starters then 5 bench, by position)."""
    rnd = random.Random(2026)
    teams, players = [], []
    used = set()
    for tid, (city, name, abbr, c1, c2, emb, shape, arena, tier) in enumerate(TEAMS):
        roster = []
        old = [c for c in OLD['cards'] if c['team'] == tid and not c['evo']] if tid < 10 and tid != 4 else []
        if old:
            for c in old:
                a = {k: int(c[k]) for k in ('ins', 'mid', 'three', 'pas', 'per', 'reb', 'blk')}
                r = ratings(c['pos'], c['ovr'], a['ins'], a['mid'], a['three'], a['pas'], a['per'], a['reb'], a['blk'], rnd)
                roster.append(dict(first=c['first_initial'], last=c['last'], pos=c['pos'], num=int(c['num']), ovr=c['ovr'], arch=c['arch'], **r))
                used.add((c['first_initial'], c['last'].upper()))
        else:
            offs = [4, 2, 1, 0, -1, -4, -5, -6, -7, -8]
            nums = rnd.sample(range(0, 55), 10)
            for i in range(10):
                pos = POS[i % 5]; ovr = clamp(tier + offs[i] + rnd.randint(-2, 2), 60, 97)
                while True:
                    fn, ln = rnd.choice(FIRST), rnd.choice(LAST)
                    if (fn[0], ln.upper()) not in used: used.add((fn[0], ln.upper())); break
                roster.append(dict(first=fn, last=ln.upper(), pos=pos, num=nums[i], ovr=ovr, arch=ARCH[pos], **gen_player(pos, ovr, rnd)))
        for i, p in enumerate(roster):
            p['team'] = tid; p['slot'] = i; p['height'] = HEIGHT[p['pos']] + rnd.randint(-2, 2); p['skin'] = rnd.randint(0, 2)
            p['key'] = 't%dp%d' % (tid, i); players.append(p)
        top8 = sorted((p['ovr'] for p in roster), reverse=True)[:8]
        teams.append(dict(id=tid, city=city, name=name, abbr=abbr, c1=c1, c2=c2, emblem=emb, shape=shape, arena=arena,
                          ovr=round(sum(top8) / 8)))
    return teams, players

def disp_name(p): return '%s. %s' % (p['first'][0], p['last'].upper())

# ======================= LOGOS =======================
W = '#ffffff'
def emblem(e, c1, c2):
    """Team emblem in a 100x100 box. White + the secondary colour on the primary badge."""
    if e == 'flame':
        return (f'<path d="M50 8 C58 24 75 33 75 57 C75 76 63 90 50 91 C37 90 25 77 25 59 C25 46 31 38 38 29 C38 42 43 48 48 51 C44 37 44 22 50 8 Z" fill="{c2}"/>'
                f'<path d="M50 40 C55 52 65 57 64 69 C63 79 57 85 50 85 C42 85 36 79 36 70 C36 62 41 57 45 52 C46 58 49 61 52 61 C49 54 48 47 50 40 Z" fill="{W}"/>')
    if e == 'wave':
        return (f'<path d="M8 74 C18 44 42 22 66 25 C84 28 93 42 87 55 C83 63 72 64 69 56 C67 49 73 45 78 47 C76 38 66 34 56 38 C41 44 35 62 41 74 C45 81 56 84 66 80 L92 80 L92 88 L8 88 Z" fill="{W}"/>'
                f'<path d="M8 94 C20 89 32 89 44 94 C56 99 68 99 80 94 L92 90" stroke="{c2}" stroke-width="5" fill="none" stroke-linecap="round"/>')
    if e == 'anvil':
        return (f'<g transform="rotate(-35 52 32)"><rect x="47" y="14" width="8" height="36" rx="2" fill="{c2}" stroke="{W}" stroke-width="2"/><rect x="33" y="8" width="36" height="13" rx="3" fill="{W}"/></g>'
                f'<path d="M14 52 H70 C80 52 88 48 93 41 C90 58 79 63 66 63 L62 63 L62 72 L76 84 L24 84 L38 72 L38 63 L26 63 C19 63 14 58 14 52 Z" fill="{W}"/>'
                f'<circle cx="80" cy="30" r="3" fill="{c2}"/><circle cx="86" cy="40" r="2" fill="{c2}"/><circle cx="74" cy="22" r="2" fill="{c2}"/>')
    if e == 'sun':
        import math
        rays = ''
        for i in range(12):
            a = math.radians(i * 30); a1 = math.radians(i * 30 - 9); a2 = math.radians(i * 30 + 9); r = 44 if i % 2 == 0 else 37
            rays += f'<polygon points="{50 + 27 * math.cos(a1):.1f},{50 + 27 * math.sin(a1):.1f} {50 + r * math.cos(a):.1f},{50 + r * math.sin(a):.1f} {50 + 27 * math.cos(a2):.1f},{50 + 27 * math.sin(a2):.1f}" fill="{c2}"/>'
        return rays + f'<circle cx="50" cy="50" r="23" fill="{W}"/><circle cx="50" cy="50" r="15" fill="{c2}"/>'
    if e == 'wolf':
        return (f'<polygon points="50,90 31,72 22,50 19,12 38,32 50,28 62,32 81,12 78,50 69,72" fill="{W}"/>'
                f'<polygon points="25,22 36,35 28,44" fill="{c1}"/><polygon points="75,22 64,35 72,44" fill="{c1}"/>'
                f'<polygon points="50,30 45,46 50,62 55,46" fill="{c2}"/>'
                f'<polygon points="33,51 46,56 37,59" fill="{c1}"/><polygon points="67,51 54,56 63,59" fill="{c1}"/>'
                f'<polygon points="43,70 57,70 50,79" fill="{c1}"/><polygon points="31,72 40,66 50,90" fill="{c2}" opacity="0.55"/><polygon points="69,72 60,66 50,90" fill="{c2}" opacity="0.55"/>')
    if e == 'crown':
        return (f'<path d="M18 72 L13 32 L33 50 L50 20 L67 50 L87 32 L82 72 Z" fill="{W}"/><rect x="17" y="72" width="66" height="11" rx="2" fill="{c2}"/>'
                f'<circle cx="13" cy="30" r="5" fill="{c2}"/><circle cx="50" cy="18" r="5.5" fill="{c2}"/><circle cx="87" cy="30" r="5" fill="{c2}"/>'
                f'<circle cx="50" cy="58" r="6" fill="{c1}"/><circle cx="31" cy="62" r="3.5" fill="{c1}"/><circle cx="69" cy="62" r="3.5" fill="{c1}"/>')
    if e == 'bee':
        return (f'<ellipse cx="33" cy="36" rx="16" ry="9" transform="rotate(-28 33 36)" fill="{W}" fill-opacity="0.92"/><ellipse cx="67" cy="36" rx="16" ry="9" transform="rotate(28 67 36)" fill="{W}" fill-opacity="0.92"/>'
                f'<clipPath id="bb"><ellipse cx="50" cy="60" rx="17" ry="25"/></clipPath><ellipse cx="50" cy="60" rx="17" ry="25" fill="{c2}"/>'
                f'<g clip-path="url(#bb)" fill="{c1}"><rect x="30" y="50" width="40" height="6"/><rect x="30" y="62" width="40" height="6"/><rect x="30" y="74" width="40" height="6"/></g>'
                f'<circle cx="50" cy="31" r="10" fill="{c2}"/><path d="M45 23 L38 12 M55 23 L62 12" stroke="{c2}" stroke-width="3" stroke-linecap="round"/>'
                f'<polygon points="45,83 55,83 50,94" fill="{c2}"/><circle cx="46" cy="30" r="2" fill="{c1}"/><circle cx="54" cy="30" r="2" fill="{c1}"/>')
    if e == 'snow':
        import math
        s = ''
        for i in range(6):
            a = i * 60
            s += (f'<g transform="rotate({a} 50 50)"><line x1="50" y1="50" x2="50" y2="9" stroke="{W}" stroke-width="7" stroke-linecap="round"/>'
                  f'<path d="M50 25 L40 16 M50 25 L60 16 M50 37 L42 30 M50 37 L58 30" stroke="{W}" stroke-width="5" stroke-linecap="round" fill="none"/></g>')
        return s + f'<polygon points="50,40 59,45 59,55 50,60 41,55 41,45" fill="{c2}"/>'
    if e == 'anchor':
        return (f'<circle cx="50" cy="17" r="8" fill="none" stroke="{W}" stroke-width="6"/><rect x="45.5" y="24" width="9" height="62" rx="2" fill="{W}"/>'
                f'<rect x="28" y="31" width="44" height="8" rx="4" fill="{c2}" stroke="{W}" stroke-width="2"/>'
                f'<path d="M18 58 Q22 86 50 88 Q78 86 82 58" stroke="{W}" stroke-width="8" fill="none"/>'
                f'<polygon points="9,64 19,48 29,62" fill="{W}"/><polygon points="91,64 81,48 71,62" fill="{W}"/>')
    if e == 'eagle':
        return (f'<polygon points="50,44 6,20 13,33 5,38 16,45 9,52 22,55 30,62 46,60" fill="{W}"/>'
                f'<polygon points="50,44 94,20 87,33 95,38 84,45 91,52 78,55 70,62 54,60" fill="{W}"/>'
                f'<polygon points="42,58 58,58 57,82 50,76 43,82" fill="{W}"/>'
                f'<path d="M41 44 C41 30 49 24 57 27 C63 29 66 33 70 35 L60 40 C58 46 54 50 50 52 Z" fill="{W}"/>'
                f'<polygon points="64,33 74,37 63,40" fill="{c2}"/><circle cx="56" cy="33" r="2.5" fill="{c1}"/>'
                f'<path d="M20 30 L40 42 M18 42 L38 50 M80 30 L60 42 M82 42 L62 50" stroke="{c2}" stroke-width="2.5" stroke-linecap="round"/>')
    if e == 'comet':
        return (f'<polygon points="56,24 8,74 16,80 64,40" fill="{c2}"/><polygon points="66,46 26,90 32,94 72,52" fill="{c2}" opacity="0.7"/>'
                f'<polygon points="48,22 18,44 22,48 52,30" fill="{c2}" opacity="0.7"/><circle cx="64" cy="36" r="18" fill="{W}"/>'
                f'<circle cx="58" cy="31" r="4" fill="{c1}" opacity="0.35"/><circle cx="70" cy="42" r="3" fill="{c1}" opacity="0.35"/>'
                f'<path d="M84 12 L86 18 L92 20 L86 22 L84 28 L82 22 L76 20 L82 18 Z" fill="{W}"/>')
    if e == 'viper':
        return (f'<path d="M26 86 C26 64 74 70 74 50 C74 30 34 38 38 22" stroke="{W}" stroke-width="13" fill="none" stroke-linecap="round"/>'
                f'<path d="M26 86 C26 64 74 70 74 50 C74 30 34 38 38 22" stroke="{c2}" stroke-width="3" fill="none" stroke-dasharray="4 7"/>'
                f'<path d="M24 20 C24 10 34 4 44 6 C54 8 58 16 56 22 C52 28 42 30 34 28 C28 27 24 24 24 20 Z" fill="{W}"/>'
                f'<circle cx="44" cy="14" r="3" fill="{c2}"/><path d="M56 20 L66 20 L70 16 M66 20 L70 24" stroke="#e8384f" stroke-width="2" fill="none" stroke-linecap="round"/>')
    if e == 'storm':
        return (f'<g fill="{W}"><circle cx="34" cy="44" r="15"/><circle cx="54" cy="35" r="19"/><circle cx="72" cy="46" r="13"/><rect x="22" y="44" width="62" height="15" rx="7"/></g>'
                f'<polygon points="54,50 38,76 50,76 42,96 68,64 56,64 64,50" fill="{c2}" stroke="{c1}" stroke-width="2"/>')
    if e == 'peaks':
        return (f'<polygon points="4,84 34,32 50,56 64,22 96,84" fill="{W}"/>'
                f'<polygon points="64,22 96,84 72,84 60,52" fill="{c1}" opacity="0.28"/><polygon points="34,32 50,56 42,84 30,84" fill="{c1}" opacity="0.2"/>'
                f'<polygon points="64,22 56,38 62,35 66,41 70,34" fill="{c2}"/><polygon points="34,32 27,45 33,42 37,47 40,42" fill="{c2}"/>'
                f'<circle cx="84" cy="22" r="7" fill="{c2}"/>')
    if e == 'fish':
        return (f'<path d="M8 50 C26 30 66 30 82 46 L96 36 L93 50 L96 64 L82 54 C66 70 26 70 8 50 Z" fill="{W}"/>'
                f'<polygon points="38,37 50,20 56,36" fill="{c2}"/><polygon points="44,62 52,74 58,62" fill="{c2}"/>'
                f'<polyline points="10,50 14,46 17,52 20,46 23,52 26,48" stroke="{c1}" stroke-width="2" fill="none"/>'
                f'<circle cx="27" cy="44" r="3.5" fill="{c1}"/><path d="M38 44 Q42 50 38 56" stroke="{c1}" stroke-width="2" fill="none"/>')
    if e == 'bolt':
        return (f'<polygon points="62,8 28,56 50,56 40,94 80,40 58,40 70,8" fill="{c1}" stroke="{c2}" stroke-width="5" stroke-linejoin="round" transform="translate(4 3)"/>'
                f'<polygon points="62,8 28,56 50,56 40,94 80,40 58,40 70,8" fill="{W}" stroke-linejoin="round"/>')
    if e == 'dunes':
        return (f'<circle cx="34" cy="30" r="15" fill="{W}"/><circle cx="41" cy="25" r="13" fill="{c1}"/>'
                f'<path d="M66 18 L69 26 L77 27 L71 32 L73 40 L66 35 L59 40 L61 32 L55 27 L63 26 Z" fill="{c2}" stroke="{W}" stroke-width="1.5"/>'
                f'<path d="M2 74 Q32 44 62 68 Q80 56 98 64 L98 92 L2 92 Z" fill="{W}"/><path d="M2 86 Q40 62 98 80 L98 92 L2 92 Z" fill="{c2}"/>')
    if e == 'firebird':
        return (f'<polygon points="50,58 10,22 22,28 16,12 32,28 32,10 42,32 46,24 50,40" fill="{c2}"/>'
                f'<polygon points="50,58 90,22 78,28 84,12 68,28 68,10 58,32 54,24 50,40" fill="{c2}"/>'
                f'<path d="M50 30 C56 34 58 44 56 56 L50 64 L44 56 C42 44 44 34 50 30 Z" fill="{W}"/>'
                f'<path d="M44 62 L50 94 L56 62 L50 70 Z" fill="{c2}"/><path d="M47 66 L50 86 L53 66 Z" fill="{W}"/>'
                f'<path d="M50 20 C52 24 54 26 52 30 L48 30 C46 26 48 24 50 20 Z" fill="{W}"/><circle cx="50" cy="38" r="2.5" fill="{c1}"/>')
    if e == 'knight':
        return (f'<rect x="24" y="82" width="52" height="10" rx="3" fill="{c2}"/>'
                f'<path d="M30 82 L70 82 L70 76 L65 74 C63 62 72 54 70 40 C68 24 57 13 45 13 L41 6 L37 17 C29 21 23 33 19 45 C17 51 21 57 27 55 L37 49 C39 54 35 60 31 66 C27 72 28 78 30 82 Z" fill="{W}"/>'
                f'<circle cx="43" cy="28" r="3" fill="{c1}"/><path d="M56 22 C62 30 64 40 62 52 M60 18 C68 28 70 40 68 54" stroke="{c2}" stroke-width="3" fill="none" stroke-linecap="round"/>')
    if e == 'picks':
        return (f'<line x1="18" y1="86" x2="70" y2="26" stroke="{W}" stroke-width="7" stroke-linecap="round"/>'
                f'<line x1="82" y1="86" x2="30" y2="26" stroke="{W}" stroke-width="7" stroke-linecap="round"/>'
                f'<path d="M50 10 Q74 12 90 34 L84 39 Q70 22 47 19 Z" fill="{c2}" stroke="{W}" stroke-width="2"/>'
                f'<path d="M50 10 Q26 12 10 34 L16 39 Q30 22 53 19 Z" fill="{c2}" stroke="{W}" stroke-width="2"/>'
                f'<polygon points="50,58 58,68 50,78 42,68" fill="{c2}" stroke="{W}" stroke-width="2"/>')
    if e == 'stag':
        return (f'<g stroke="{W}" stroke-width="6" stroke-linecap="round" fill="none"><path d="M42 44 C34 30 28 22 24 6"/><path d="M33 30 L16 24"/><path d="M28 18 L14 10"/>'
                f'<path d="M58 44 C66 30 72 22 76 6"/><path d="M67 30 L84 24"/><path d="M72 18 L86 10"/></g>'
                f'<polygon points="38,42 62,42 60,66 50,88 40,66" fill="{W}"/><polygon points="39,45 24,52 39,56" fill="{W}"/><polygon points="61,45 76,52 61,56" fill="{W}"/>'
                f'<circle cx="44" cy="56" r="2.5" fill="{c1}"/><circle cx="56" cy="56" r="2.5" fill="{c1}"/><ellipse cx="50" cy="82" rx="5" ry="4" fill="{c2}"/>')
    if e == 'rapids':
        return ''.join(f'<path d="M6 {y} Q18 {y - 12} 30 {y} T54 {y} T78 {y} T102 {y}" stroke="{c}" stroke-width="8" fill="none" stroke-linecap="round"/>'
                       for y, c in ((32, W), (52, c2), (72, W))) + f'<circle cx="82" cy="18" r="5" fill="{c2}"/>'
    if e == 'shark':
        return (f'<path d="M22 72 C40 58 52 36 56 10 C63 30 71 52 86 72 Z" fill="{W}"/><path d="M56 10 C63 30 71 52 86 72 L74 72 C66 56 60 36 56 10 Z" fill="{c1}" opacity="0.2"/>'
                f'<path d="M4 76 Q16 68 28 76 T52 76 T76 76 T100 76" stroke="{c2}" stroke-width="6" fill="none"/>'
                f'<path d="M4 90 Q16 82 28 90 T52 90 T76 90 T100 90" stroke="{W}" stroke-width="5" fill="none"/>')
    if e == 'tree':
        return (f'<polygon points="50,6 28,36 40,36 22,58 38,58 18,80 82,80 62,58 78,58 60,36 72,36" fill="{W}"/>'
                f'<rect x="43" y="80" width="14" height="13" fill="{c2}"/><polygon points="50,6 44,14 50,12 56,14" fill="{c2}"/>')
    if e == 'orbit':
        return (f'<path d="M14 62 A40 13 -20 0 1 86 38" stroke="{c2}" stroke-width="6" fill="none"/>'
                f'<circle cx="50" cy="50" r="23" fill="{W}"/><path d="M30 42 Q50 36 70 44" stroke="{c1}" stroke-width="3" fill="none" opacity="0.3"/>'
                f'<path d="M86 38 A40 13 -20 0 1 14 62" stroke="{c2}" stroke-width="6" fill="none"/>'
                f'<path d="M82 8 L84 14 L90 16 L84 18 L82 24 L80 18 L74 16 L80 14 Z" fill="{W}"/><circle cx="18" cy="20" r="2.5" fill="{W}"/>')
    if e == 'tower':
        return (f'<path d="M24 18 H34 V26 H42 V18 H58 V26 H66 V18 H76 V36 H24 Z" fill="{W}"/><rect x="30" y="36" width="40" height="54" fill="{W}"/>'
                f'<path d="M42 90 V72 A8 8 0 0 1 58 72 V90 Z" fill="{c1}"/><rect x="47" y="46" width="6" height="14" rx="3" fill="{c1}"/>'
                f'<line x1="50" y1="18" x2="50" y2="2" stroke="{W}" stroke-width="2.5"/><polygon points="50,2 66,7 50,12" fill="{c2}"/>')
    if e == 'butterfly':
        return (f'<ellipse cx="32" cy="38" rx="18" ry="22" transform="rotate(-25 32 38)" fill="{W}"/><ellipse cx="68" cy="38" rx="18" ry="22" transform="rotate(25 68 38)" fill="{W}"/>'
                f'<ellipse cx="35" cy="68" rx="12" ry="15" transform="rotate(25 35 68)" fill="{c2}" stroke="{W}" stroke-width="3"/><ellipse cx="65" cy="68" rx="12" ry="15" transform="rotate(-25 65 68)" fill="{c2}" stroke="{W}" stroke-width="3"/>'
                f'<circle cx="30" cy="36" r="6" fill="{c2}"/><circle cx="70" cy="36" r="6" fill="{c2}"/>'
                f'<ellipse cx="50" cy="54" rx="4.5" ry="26" fill="{c2}"/><path d="M48 30 L38 12 M52 30 L62 12" stroke="{c2}" stroke-width="3" stroke-linecap="round"/>')
    if e == 'owl':
        return (f'<path d="M20 30 L30 10 L41 24 Q50 20 59 24 L70 10 L80 30 Q88 54 76 74 Q64 92 50 92 Q36 92 24 74 Q12 54 20 30 Z" fill="{W}"/>'
                f'<circle cx="37" cy="44" r="12" fill="{c2}"/><circle cx="63" cy="44" r="12" fill="{c2}"/><circle cx="37" cy="44" r="5.5" fill="{c1}"/><circle cx="63" cy="44" r="5.5" fill="{c1}"/>'
                f'<polygon points="45,56 55,56 50,67" fill="{c2}"/><path d="M38 74 L42 78 L46 74 M48 78 L52 82 L56 78 M54 74 L58 78 L62 74" stroke="{c1}" stroke-width="2.5" fill="none" opacity="0.5"/>')
    if e == 'fox':
        return (f'<path d="M50 90 L30 70 L14 56 L16 10 L38 30 Q50 26 62 30 L84 10 L86 56 L70 70 Z" fill="{c2}"/>'
                f'<polygon points="21,20 34,33 22,44" fill="#2b1a12"/><polygon points="79,20 66,33 78,44" fill="#2b1a12"/>'
                f'<path d="M14 56 Q30 56 42 66 L50 90 L30 70 Z" fill="{W}"/><path d="M86 56 Q70 56 58 66 L50 90 L70 70 Z" fill="{W}"/>'
                f'<path d="M50 32 L44 52 L50 74 L56 52 Z" fill="{W}" opacity="0.55"/>'
                f'<polygon points="33,48 45,53 35,56" fill="#2b1a12"/><polygon points="67,48 55,53 65,56" fill="#2b1a12"/>'
                f'<polygon points="45,82 55,82 50,90" fill="#2b1a12"/>')
    if e == 'pulse':
        return (f'<circle cx="50" cy="50" r="38" fill="none" stroke="{W}" stroke-width="3" opacity="0.35"/>'
                f'<polyline points="4,54 28,54 36,36 46,78 56,20 64,54 96,54" stroke="{c2}" stroke-width="8" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
                f'<polyline points="4,54 28,54 36,36 46,78 56,20 64,54 96,54" stroke="{W}" stroke-width="3" fill="none" stroke-linejoin="round" stroke-linecap="round"/>')
    raise KeyError(e)

def badge(shape, c1, c2):
    """Badge behind the emblem, 100x100 box: primary fill, secondary rim, thin white keyline."""
    if shape == 'circle':
        return (f'<circle cx="50" cy="50" r="48" fill="{c2}"/><circle cx="50" cy="50" r="43" fill="{c1}"/>'
                f'<circle cx="50" cy="50" r="40" fill="none" stroke="{W}" stroke-opacity="0.35" stroke-width="1.2"/>')
    if shape == 'shield':
        d = 'M50 2 L93 14 V48 C93 74 74 90 50 98 C26 90 7 74 7 48 V14 Z'
        d2 = 'M50 8 L87 18 V48 C87 70 71 84 50 92 C29 84 13 70 13 48 V18 Z'
        return f'<path d="{d}" fill="{c2}"/><path d="{d2}" fill="{c1}"/><path d="{d2}" fill="none" stroke="{W}" stroke-opacity="0.35" stroke-width="1.2" transform="translate(50 50) scale(0.93) translate(-50 -50)"/>'
    if shape == 'hex':
        return (f'<polygon points="50,1 93,25 93,75 50,99 7,75 7,25" fill="{c2}"/><polygon points="50,7 88,28 88,72 50,93 12,72 12,28" fill="{c1}"/>'
                f'<polygon points="50,11 84.5,30 84.5,70 50,89 15.5,70 15.5,30" fill="none" stroke="{W}" stroke-opacity="0.35" stroke-width="1.2"/>')
    if shape == 'diamond':
        return (f'<rect x="16" y="16" width="68" height="68" rx="10" transform="rotate(45 50 50)" fill="{c2}"/>'
                f'<rect x="20.5" y="20.5" width="59" height="59" rx="8" transform="rotate(45 50 50)" fill="{c1}"/>'
                f'<rect x="23.5" y="23.5" width="53" height="53" rx="7" transform="rotate(45 50 50)" fill="none" stroke="{W}" stroke-opacity="0.35" stroke-width="1.2"/>')
    raise KeyError(shape)

def logo_body(t, px):
    """SVG body for a team logo `px` pixels square (vector, drawn at the size it is shown)."""
    s = px / 100
    inner = emblem(t['emblem'], t['c1'], t['c2'])
    k = {'circle': 0.66, 'shield': 0.62, 'hex': 0.64, 'diamond': 0.62}[t['shape']]
    dy = {'shield': -2}.get(t['shape'], 0)
    return (f'<g transform="scale({s:.4f})">{badge(t["shape"], t["c1"], t["c2"])}'
            f'<g transform="translate(50 {50 + dy}) scale({k}) translate(-50 -50)">{inner}</g></g>')
