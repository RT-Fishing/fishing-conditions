#!/usr/bin/env python3
"""Angelwetter Hauraki Gulf (Little Barrier): rohdaten.json -> daten.json   (nur Python-Standardbibliothek)
Aufruf: python3 bau.py rohdaten.json daten.json [daten_alt.json]"""
import sys, json, math, re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
NZ = ZoneInfo('Pacific/Auckland'); LAT, LON = -36.2, 175.0
R = json.load(open(sys.argv[1])); ALT = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else None
fehler, warn = [], []
heute = datetime.strptime(R['heute'], '%Y-%m-%d').replace(tzinfo=NZ)
jetzt = datetime.now(NZ)
if heute.date() != jetzt.date(): fehler.append(f"heute={R['heute']}, in Neuseeland ist aber {jetzt.date()}")
start = heute.astimezone(timezone.utc)
std = lambda d: (d.astimezone(timezone.utc) - start).total_seconds() / 3600
grenze = lambda n, v, a, b: None if a <= v <= b else fehler.append(f'{n}: {v} ausserhalb {a}..{b}')
GRAD = {k: i * 22.5 for i, k in enumerate('N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW'.split())}

def met(name):
    o = []
    for n, t in enumerate(R.get(name) or []):
        w, g, s = t['wind'].split(','), t['boen'], t['see']
        if not len(w) == len(g) == len(s): fehler.append(f'{name} Tag {n}: ungleiche Laengen'); continue
        tag = (heute + timedelta(days=n)).date(); vor = -1
        for lab, ww, gg, ss in zip(t['stunden'].split(), w, g, s):
            m = re.match(r'(\d+)(AM|PM)$', lab.upper()); h = int(m[1]) % 12 + (12 if m[2] == 'PM' else 0)
            z = ZoneInfo(R.get('browserzone', 'UTC'))
            for dd in (-1, 0, 1):  # Kopfzeile steht in Browserzeit, der Tag ist immer NZ-Tag
                x = datetime(tag.year, tag.month, tag.day, h, tzinfo=z) + timedelta(days=dd)
                if x.astimezone(NZ).date() == tag: break
            x = std(x); kn, ri = ww.split()
            if x <= vor: fehler.append(f'{name} Tag {n}: Stunden nicht aufsteigend')
            vor = x; kn = float(kn)
            grenze(name + ' Wind', kn, 0, 80); grenze(name + ' Boeen', gg, max(0, kn - 3), 110); grenze(name + ' See', ss, 0, 12)
            o.append([round(x, 2), kn, gg, ss, GRAD.get(ri.upper(), 0)])
    return o
K, A = met('kueste'), met('draussen')
if not K or not A: K = A = []  # MetService wird nicht mehr verwendet, nur Open-Meteo und LINZ

V = None
M = R.get('modell')
if M:
    V = {k: [[] for _ in M] for k in 'wcgs'}
    if all(m.get('temp') for m in M):  # Wassertemperatur in Grad C
        for z, m in enumerate(M):
            if len(m['temp']) != len(m['wind']): fehler.append(f"Modell {z} temp: {len(m['temp'])} Werte")
            for x in m['temp']: grenze('Wassertemperatur', x, 8, 30)
        V['t'] = [m['temp'] for m in M]
    else: warn.append('Wassertemperatur fehlt')
    for z, m in enumerate(M):
        n = len(m['wind'])
        for k in ('wind', 'boen', 'windrichtung', 'welle', 'strom', 'stromrichtung'):
            if len(m[k]) != n or n < 57: fehler.append(f'Modell {z} {k}: {len(m[k])} Werte, erwartet {n} (mind. 57)')
        if fehler: break
        for i in range(n):
            grenze('Modell Wind', m['wind'][i], 0, 80); grenze('Modell Boeen', m['boen'][i], m['wind'][i] * .8, 110); grenze('Modell Welle', m['welle'][i], 0, 12); grenze('Modell Strom km/h', m['strom'][i], 0, 12)
            grenze('Richtung', m['windrichtung'][i], 0, 360); grenze('Richtung', m['stromrichtung'][i], 0, 360)
            a, c = math.radians(m['windrichtung'][i]), math.radians(m['stromrichtung'][i]); w, q = m['wind'][i] / 1.944, m['strom'][i] / 3.6
            V['w'][z].append([round(-w * math.sin(a), 2), round(-w * math.cos(a), 2)]); V['c'][z].append([round(q * math.sin(c), 3), round(q * math.cos(c), 3)])
            V['g'][z].append(round(m['boen'][i] / 1.944, 2)); V['s'][z].append(m['welle'][i])
if not V: fehler.append('Wettermodell fehlt')

T = []
if R.get('tide'):
    for n, t in enumerate(R['tide']):
        d = heute + timedelta(days=n)
        for e in t.split(','):
            m = re.match(r'\s*([HL]) (\d\d):(\d\d) ([\d.]+)\s*$', e)
            if not m: fehler.append(f'Tide Tag {n}: {e!r}'); continue
            T.append([round(std(d.replace(hour=int(m[2]), minute=int(m[3]))), 2), float(m[4]), f'{int(m[2])}:{m[3]}', m[1]])
elif ALT:
    v = (heute - datetime.fromisoformat(ALT['start'])).total_seconds() / 3600
    T = [[round(t[0] - v, 2), *t[1:]] for t in ALT['tide'] if t[2]]; warn.append('Tide aus dem letzten Lauf uebernommen')
for a, b in zip(T, T[1:]):
    if not 4.5 <= b[0] - a[0] <= 8 or a[3] == b[3]: fehler.append(f'Tide: Abstand {a[2]} -> {b[2]} passt nicht')
if not T or T[-1][0] < 168: fehler.append('Tide reicht nicht bis Tag 7')
while T and T[0][0] > 0:
    a, b = T[0], T[1]; T.insert(0, [round(a[0] - 6.2, 2), b[1], '', b[3]])

def mondhoehe(d):
    J = d.timestamp() / 86400 + 2440587.5 - 2451545; r = math.radians
    L, Mo, F = r(218.316 + 13.176396 * J), r(134.963 + 13.064993 * J), r(93.272 + 13.22935 * J)
    l, b, e = L + r(6.289) * math.sin(Mo), r(5.128) * math.sin(F), r(23.4397)
    ra = math.atan2(math.sin(l) * math.cos(e) - math.tan(b) * math.sin(e), math.cos(l)); de = math.asin(math.sin(b) * math.cos(e) + math.cos(b) * math.sin(e) * math.sin(l))
    H = r(280.16 + 360.9856235 * J) + r(LON) - ra
    return math.asin(math.sin(r(LAT)) * math.sin(de) + math.cos(r(LAT)) * math.cos(de) * math.cos(H))
P = [(m / 60, mondhoehe(start + timedelta(minutes=m))) for m in range(-1800, 14500)]
mo = {'auf': [], 'unter': [], 'trans': [], 'anti': []}
for (_, x), (t, a), (_, y) in zip(P, P[1:], P[2:]):
    t = round(t, 2)
    if x < -.005 <= a: mo['auf'].append(t)
    if x >= -.005 > a: mo['unter'].append(t)
    if a > x and a >= y: mo['trans'].append(t)
    if a < x and a <= y: mo['anti'].append(t)
mo['unter'] = [t for t in mo['unter'] if t > mo['auf'][0]]
while len(mo['unter']) > 1 and mo['unter'][0] < 0: mo['unter'].pop(0); mo['auf'].pop(0)

WT = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']
WC = [(1, 'heiter'), (3, 'wolkig'), (48, 'Nebel'), (57, 'Nieselregen'), (67, 'Regen'), (77, 'Schnee'), (82, 'Schauer'), (99, 'Gewitter')]
tage = []
for n in range(8):
    d = heute + timedelta(days=n); t = ''
    if R.get('wetter') and n < len(R['wetter']['code']):
        w = R['wetter']; t = f"{next(b for a, b in WC if w['code'][n] <= a)}, {round(w['min'][n])}–{round(w['max'][n])}°, Regenrisiko {round(w['regen'][n])} %"
    tage.append([f'{WT[d.weekday()]} {d.day}.', t])
sonne = [round(std(datetime.fromtimestamp(x, timezone.utc)), 2) for x in R['sonne']] if R.get('sonne') else (ALT or {}).get('sonne', [6, 20.6])
if not (4 < sonne[0] < 9 and 16 < sonne[1] < 22): fehler.append(f'Sonne unplausibel {sonne}')
endeMet = min(K[-1][0], A[-1][0]) if K else -1
endeModell = 3 * (len(V['w'][0]) - 1) if V else -1
bis = lambda t: WT[(heute + timedelta(hours=t)).weekday()]
H = f'Bis {bis(endeMet)} zählt der höhere Wert aus MetService (Never Fail Rock, Cuvier Island) und dem Wettermodell von Open-Meteo, danach nur das Modell.' if K and V else 'Nur MetService, heute ohne Strömung und Wettermodell.' if K else 'Alle Wetterwerte stammen aus dem Wettermodell von Open-Meteo.'
D = {'start': heute.isoformat(), 'geholt': jetzt.isoformat(timespec='seconds'), 'ende': int(min(168, max(endeMet, endeModell))), 'endeMet': endeMet, 'endeModell': endeModell,
     'stand': (f"MetService {R['ausgegeben']} · " if K else '') + (f"Open-Meteo {WT[jetzt.weekday()]} {jetzt:%d.%m., %H:%M} Uhr" if V else ''),
     'hinweis': H, 'warnung': R.get('warnung', ''), 'tage': tage, 'sonne': sonne, 'V': V, 'kueste': K, 'draussen': A, 'tide': T, 'mond': mo}
for w in warn: print('HINWEIS', w)
if fehler:
    print('\n'.join('FEHLER ' + f for f in fehler[:20])); sys.exit(1)
json.dump(D, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':'))
print('OK', D['stand'], '| Ende h', D['ende'], '| Sonne', sonne)
print('Tide heute:', [t[3] + ' ' + t[2] for t in T if 0 <= t[0] < 24])
