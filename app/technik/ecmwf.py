#!/usr/bin/env python3
"""Ersatzquelle, wenn das Tageslimit der Open-Meteo-API erreicht ist: ECMWF IFS (9 km) aus Open-Meteos offiziellem Open-Data-Speicher auf AWS.
Braucht: pip install omfiles requests numpy"""
import math, requests, numpy as np
from omfiles import OmFileReader
B = 'https://openmeteo.s3.amazonaws.com/data/ecmwf_ifs/'
class Netz:  # liest nur die noetigen Teilstuecke per HTTP-Range
    def __init__(s): s.q = requests.Session()
    def size(s, path): r = s.q.head(path, timeout=20); r.raise_for_status(); return int(r.headers['content-length'])
    def cat_file(s, path, start=None, end=None, **k):
        r = s.q.get(path, headers={'Range': f'bytes={start}-{end - 1}'}, timeout=30); r.raise_for_status(); return r.content
    _cat_file = cat_file
FS = Netz()
def index(la, lo):  # reduziertes Gauss-Gitter O1280, Zeilen von Nord nach Sued, je Zeile 20+4i Punkte ab 0 Grad Ost
    dy = 180 / 2560.5; best = []
    y = (90 - la) / dy - .5
    for r in (math.floor(y), math.floor(y) + 1):
        i = r if r < 1280 else 2559 - r; nx = 20 + 4 * i; ab = 2 * i * i + 18 * i if r < 1280 else 6599680 - (2 * (i + 1) ** 2 + 18 * (i + 1))
        x = round((lo % 360) / 360 * nx) % nx; rl = 90 - (r + .5) * dy; ol = x * 360 / nx
        best.append((math.hypot(rl - la, (ol - lo % 360) * math.cos(math.radians(la))), ab + x, rl, ol))
    return min(best)
def reihe(var, idx, t0, n):  # n Stundenwerte ab Unixzeit t0
    h0 = t0 // 3600; aus = np.full((len(idx), n), np.nan)
    for c in range(h0 // 504, (h0 + n - 1) // 504 + 1):
        r = OmFileReader.from_fsspec(FS, f'{B}{var}/chunk_{c}.om'); a, b = max(h0, c * 504), min(h0 + n, (c + 1) * 504)
        for k, i in enumerate(idx):
            v = np.asarray(r[0, i, a - c * 504:b - c * 504] if len(r.shape) == 3 else r[i, a - c * 504:b - c * 504]).ravel(); aus[k, a - h0:b - h0] = v
    return aus
