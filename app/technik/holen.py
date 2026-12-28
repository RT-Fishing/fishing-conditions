#!/usr/bin/env python3
"""Holt Wetter (Open-Meteo) und Tide (LINZ) direkt und baut alle sechs Karten.
Aufruf: python3 holen.py ORDNER   (ORDNER enthaelt daten*.json und technik/ wie im Artifact)
Ende 0 = alle Karten neu, 1 = einzelne Karten fehlgeschlagen, 3 = Netzzugang gesperrt."""
import sys, json, subprocess, re, os, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
O = sys.argv[1]; T = O + '/technik/'; NZ = ZoneInfo('Pacific/Auckland'); H = datetime.now(NZ).replace(hour=0, minute=0, second=0, microsecond=0)
KARTEN = [('Kuaotunu', '', 'Whitianga', '-36.66,-36.6,-36.38,-36.30,-36.41,-36.22,-36.02,-36.12,-36.58', '175.76,176.35,175.72,175.62,175.50,175.26,175.36,175.66,175.58'),
          ('Little Barrier', 'little', 'Leigh', '-36.28,-35.82,-36.26,-36.02,-36.24,-36.22,-36.30,-36.41', '174.90,175.28,175.06,175.36,175.18,175.26,175.62,175.50'),
          ('Barrier Islands', 'barrier', 'Leigh', '-36.45,-36.12,-36.24,-36.30,-36.41,-36.02,-36.58,-36.38,-36.22,-36.26,-36.66', '175.36,175.66,175.18,175.62,175.50,175.36,175.58,175.72,175.26,175.06,175.76'),
          ('Akaroa', 'akaroa', 'Akaroa', '-43.93,-44.15,-43.80,-43.75', '172.98,173.45,172.93,173.17'),
          ('Taramea Bay', 'taramea', 'Riverton%20-%20Aparima', '-46.415,-46.626', '168.029,167.826'),
          ('Pahia Point', 'pahia', 'Riverton%20-%20Aparima', '-46.344,-46.485', '167.616,167.432')]
# Gitterpunkte (ECMWF IFS 9 km), die die API fuer diese Orte liefert; der Hafen von Akaroa nutzt den Wind vor den Heads
GITTER = {'': [(-36.643, 175.754), (-36.573, 176.348), (-36.362, 175.776), (-36.292, 175.664), (-36.362, 175.541), (-36.221, 175.202), (-36.011, 175.337), (-36.081, 175.681), (-36.573, 175.641)],
          'little': [(-36.292, 174.844), (-35.8, 175.239), (-36.221, 175.085), (-36.011, 175.337), (-36.221, 175.202), (-36.221, 175.202), (-36.292, 175.664), (-36.362, 175.541)],
          'barrier': [(-36.432, 175.418), (-36.081, 175.681), (-36.221, 175.202), (-36.292, 175.664), (-36.362, 175.541), (-36.011, 175.337), (-36.573, 175.641), (-36.362, 175.776), (-36.221, 175.202), (-36.221, 175.085), (-36.643, 175.754)],
          'akaroa': [(-43.954, 173.035), (-44.165, 173.415), (-43.954, 173.035), (-43.743, 173.202)],
          'taramea': [(-46.415, 168.029), (-46.626, 167.826)], 'pahia': [(-46.344, 167.616), (-46.485, 167.432)]}
def lade(u):
    for v in range(3):
        r = subprocess.run(['curl', '-sS', '-f', '-m', '40', u], capture_output=True, text=True)
        if r.returncode == 0: return r.stdout
        if '403' in r.stderr: print('GESPERRT', u.split('/')[2]); sys.exit(3)
        if '429' in r.stderr: raise RuntimeError(f"Tageslimit von {u.split('/')[2]} erreicht")
        time.sleep(8)
    raise RuntimeError(f"{u.split('/')[2]}: {r.stderr.strip()[:120]}")
def tide(ort, alt):
    tage, z = {}, H - timedelta(days=1)
    for j in sorted({z.year, (H + timedelta(days=11)).year}):
        for l in lade(f'https://static.charts.linz.govt.nz/tide-tables/maj-ports/csv/{ort}%20{j}.csv').splitlines():
            m = re.match(r'\s*(\d{1,2}),\s*\w+,\s*(\d{1,2}),\s*(\d{4}),(.*)', l)
            if m: tage[(int(m[3]), int(m[2]), int(m[1]))] = re.findall(r'(\d{1,2}:\d\d)\s*,\s*(-?[\d.]+)', m[4])
    f = [(n, *e) for n in range(-1, 12) for d in [H + timedelta(days=n)] for e in tage.get((d.year, d.month, d.day), [])]
    aus = [[] for _ in range(10)]
    for i, (n, t, h) in enumerate(f):
        nb = f[i + 1] if i + 1 < len(f) else f[i - 1]
        if 0 <= n < 10: aus[n].append(f"{'H' if float(h) > float(nb[2]) else 'L'} {t.zfill(5)} {float(h):.1f}")
    aus = [','.join(a) for a in aus]; v = (H.date() - datetime.strptime(alt['heute'], '%Y-%m-%d').date()).days
    for i in range(10):
        if 0 <= i + v < len(alt['tide']) and alt['tide'][i + v] != aus[i]: raise RuntimeError(f"Tide weicht vom letzten Lauf ab: {aus[i]} statt {alt['tide'][i + v]}")
    return aus
def sonne(la, lo):  # Auf- und Untergang, auf etwa 2 Minuten genau
    import math; la = math.radians(la); mittag = H + timedelta(hours=12); J = mittag.timestamp() / 86400 + 2440587.5 - 2451545
    g = math.radians(357.529 + .98560028 * J); q = 280.459 + .98564736 * J; l = math.radians(q + 1.915 * math.sin(g) + .02 * math.sin(2 * g)); e = math.radians(23.439)
    de = math.asin(math.sin(e) * math.sin(l)); ra = math.degrees(math.atan2(math.cos(e) * math.sin(l), math.cos(l))); eq = ((q - ra + 180) % 360 - 180) * 4
    w = math.degrees(math.acos((math.sin(math.radians(-.833)) - math.sin(la) * math.sin(de)) / (math.cos(la) * math.cos(de))))
    m = datetime(H.year, H.month, H.day, tzinfo=ZoneInfo('UTC')).timestamp() + (720 - 4 * lo - eq) * 60; return [round(m - w * 240), round(m + w * 240)]
WIND = {}
def ersatz(orte):  # Tageslimit der API erreicht: gleiche Modelldaten aus Open-Meteos offiziellem Open-Data-Speicher
    sys.path.insert(0, T)
    try: import math, ecmwf as e
    except ImportError as x: raise RuntimeError(f"Tageslimit der API erreicht, Ersatzquelle braucht pip install omfiles requests numpy ({x})")
    from concurrent.futures import ThreadPoolExecutor
    t0 = int(H.timestamp()); V = ('wind_u_component_10m', 'wind_v_component_10m', 'wind_gusts_10m'); aus = []
    if not WIND:  # alle Punkte aller Karten einmal holen
        P = sorted({o for g in GITTER.values() for o in g}); ix = {o: e.index(*o)[1] for o in P}
        with ThreadPoolExecutor(12) as x:
            for q, w in zip([(v, o) for v in V for o in P], x.map(lambda q: e.reihe(q[0], [ix[q[1]]], t0, 240)[0, ::3], [(v, o) for v in V for o in P])): WIND[q] = w
    u, v, g = ([WIND[(n, o)] for o in orte] for n in V)
    for k in range(len(orte)):
        z = lambda a, f=1: [None if math.isnan(x) else round(float(x) * f, 1) for x in a]; w = [math.hypot(a, b) for a, b in zip(u[k], v[k])]
        ri = [None if math.isnan(a) else round(math.degrees(math.atan2(-a, -b)) % 360) for a, b in zip(u[k], v[k])]
        aus.append(dict(latitude=orte[k][0], longitude=orte[k][1], hourly=dict(time=[t0 + 10800 * i for i in range(80)], wind_speed_10m=z(w, 1.9438), wind_gusts_10m=[None if x is None or y is None else max(x, y) for x, y in zip(z(g[k], 1.9438), z(w, 1.9438))], wind_direction_10m=ri)))
    print('HINWEIS Tageslimit der API erreicht, Wind aus dem Open-Data-Speicher (ECMWF IFS)')
    a = sonne(*orte[0]); aus[0]['daily'] = dict(time=[], weather_code=[], temperature_2m_max=[], temperature_2m_min=[], precipitation_probability_max=[], sunrise=[a[0]], sunset=[a[1]]); return aus
def karte(name, k, ort, la, lo):
    roh = T + (k + '-' if k else '') + 'rohdaten.json'; dat = O + '/daten' + ('-' + k if k else '') + '.json'; alt = json.load(open(roh))
    z = '&timezone=Pacific%2FAuckland&forecast_days=10&cell_selection=sea&temporal_resolution=hourly_3&timeformat=unixtime'
    try: A = json.loads(lade(f'https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&hourly=wind_speed_10m,wind_gusts_10m,wind_direction_10m&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset&wind_speed_unit=kn' + z))
    except RuntimeError as x:
        if 'Tageslimit' not in str(x): raise
        try: A = ersatz(GITTER[k])
        except OSError as y: raise RuntimeError(f'Ersatzquelle: {y}'[:200])
    if isinstance(A, dict): A = [A]
    B = json.loads(lade(f'https://marine-api.open-meteo.com/v1/marine?latitude={la}&longitude={lo}&hourly=wave_height,ocean_current_velocity,ocean_current_direction,sea_surface_temperature' + z))
    M = []
    for a, b in zip(A, B):
        a, b = a['hourly'], b['hourly']
        if a['time'][0] != int(H.timestamp()) or a['time'][:57] != b['time'][:57]: raise RuntimeError('Zeitachse passt nicht')
        M.append(dict(wind=a['wind_speed_10m'], boen=a['wind_gusts_10m'], windrichtung=a['wind_direction_10m'], welle=b['wave_height'], strom=b['ocean_current_velocity'], stromrichtung=b['ocean_current_direction'], temp=b['sea_surface_temperature']))
    if any(all(x is None for x in m['temp']) for m in M): [m.pop('temp') for m in M]; print('HINWEIS Wassertemperatur fehlt')
    n = min((next((i for i, x in enumerate(v) if x is None), len(v)) for m in M for v in m.values()))  # bis zur ersten Luecke
    M = [{q: v[:n] for q, v in m.items()} for m in M]; d = A[0]['daily']; w = [i for i in range(len(d['time'])) if None not in (d['weather_code'][i], d['temperature_2m_max'][i], d['precipitation_probability_max'][i])]; w = w[:next((i for i, x in enumerate(w) if x != i), len(w))]
    R = dict(heute=str(H.date()), sonne=[d['sunrise'][0], d['sunset'][0]], wetter=dict(code=[d['weather_code'][i] for i in w], max=[d['temperature_2m_max'][i] for i in w], min=[d['temperature_2m_min'][i] for i in w], regen=[d['precipitation_probability_max'][i] for i in w]), modell=M)
    try: R['tide'] = tide(ort, alt)
    except RuntimeError as e: print('HINWEIS', e, '| alte Tide bleibt')
    neu = roh + '.neu'; json.dump(R, open(neu, 'w'), separators=(',', ':'))
    p = subprocess.run([sys.executable, T + (k + '-' if k else '') + 'bau.py', neu, dat + '.neu', dat], capture_output=True, text=True); print(name + ':', p.stdout.strip()[:400], p.stderr.strip()[-300:])
    if p.returncode: os.remove(neu); return False
    if 'tide' not in R: v = (H.date() - datetime.strptime(alt['heute'], '%Y-%m-%d').date()).days; R['tide'] = alt['tide'][max(0, v):]; json.dump(R, open(neu, 'w'), separators=(',', ':'))
    os.replace(neu, roh); os.replace(dat + '.neu', dat); return True
ok = []
for q in KARTEN:
    try: ok.append(karte(*q))
    except (RuntimeError, KeyError, IndexError, ValueError) as e: print('FEHLGESCHLAGEN', q[0], repr(e)[:300]); ok.append(False)
print('FERTIG', sum(ok), 'von', len(KARTEN), 'Karten neu'); sys.exit(0 if all(ok) else 1)
