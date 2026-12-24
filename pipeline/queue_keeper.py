#!/usr/bin/env python3
"""queue_keeper.py — backlog feeder for the laptop calc pipeline (Kit's
queue-keeper, set up 2026-11-04 from the consolidation chat).

Keeps calc_jobs from running dry: when staged+running depth falls below
LOW_WATER, it stages the next slice(s) of CHECKED-scope verification work
(Cayley-family censuses at escalating precision, Steepi derivative
censuses, tan/cot + Cayley derivative towers, Wolfram numeric
cross-checks, Sage special-angle exact checks, lab-DB snapshots, and
re-runs of the 2026-11-04 queue-fill batches as independent
re-verification). Slices are staged whole, in order, until depth reaches
TARGET.

SELF-REGENERATING (Kit approved 2026-11-05, after the fixed v1+v2
backlogs — 405 slices / 496 jobs — both exhausted on 2026-11-04): once
the fixed backlog is consumed, slices are minted indefinitely by
generate_regen_slice(), a pure deterministic function of the regen
index, so an interrupted pass resumes the identical slice from state
alone. The keeper therefore never reports "exhausted"; it runs until
Kit stops it (disable the laptop-queue-keeper hook) or the laptop is
unreachable. Caps: census dps <= 200, N <= 6400; deriv dps <= 150,
N <= 4800; tower order <= 52; phases step by the golden ratio within
[0,1); core-id and Wolfram seeds continue unbounded from 7121 / 9121
(they are the indefinite legs).

The backlog is evidence-grade prescan/census work only: it never
touches the databases' contents (SQL slices are read-only snapshots
against the lab copy), never works the parked gap-closer gaps, never
touches the paused ladders, and LiE is not a pipeline kind.

State: queue_keeper_state.json next to this file (next slice index,
in-slice progress, totals). Log: queue_keeper.log (one JSON line/run).

CLI:
  queue_keeper.py            one refill pass; prints one JSON line
  queue_keeper.py --dry-run  depth + backlog report only, stages nothing
Exit: 0 ok (self-regenerating: "exhausted" no longer occurs), 3 transport error (nothing staged
counts as done; the pass may be retried safely — slices are staged as
one idempotent batch per slice since 2026-11-11, keyed by a token
deterministic in the slice index, so a resumed pass continues the
same slice and cannot duplicate its jobs).
"""
import json, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pipeline_client as pc

STATE = HERE / "queue_keeper_state.json"
LOG = HERE / "queue_keeper.log"
LOW_WATER = 3
TARGET = 8
BY = "queue-keeper"
# Intake dedup (Kit ruled 2026-11-12, option C on Q-05): at staging time, a
# job whose (kind, payload) is byte-identical to one already staged/running,
# or to one completed (status 'done') within this window, is skipped. This
# throttles the designed 'rechecks'/'sql' rotation duplicates without
# changing the rotation itself; failed jobs never dedup, so a failure is
# always re-runnable. Window in days:
DEDUP_WINDOW_DAYS = 7
DEDUP_MAX_CONSECUTIVE_SKIPS = 16

# ---------------------------------------------------------------- payloads

CENSUS_PY = r'''
# queue-keeper slice @@LABEL@@: Cayley-family census, @@DPS@@ digits, N=@@N@@/quadrant.
# Scope: CHECKED census evidence at sampling scope; not a proof.
from mpmath import mp, mpf, pi, sin, cos, tan, cot, sqrt, sign, fabs
mp.dps = @@DPS@@
r2 = sqrt(2)
TOL = mpf(10) ** (-(mp.dps - 20))
total = 0
fails = []
def check(name, ok):
    global total
    total += 1
    if not ok:
        fails.append(name)
def ops(x):
    srx = fabs(1 / sin(x)) + cot(x)
    cxp = fabs(1 / cos(x)) + tan(x)
    sxp = 1 / srx
    crx = 1 / cxp
    urx = srx - crx
    uxp = cxp - sxp
    return {'slope': (cxp - srx) / (cxp * srx - 1), 'Plus1': (cxp - srx) / (cxp * srx + 1),
            'cur': -urx, 'cup': -uxp, 'G': 1 + cot(x) / (2 * r2), 'Gell': 1 + tan(x) / (2 * r2)}
def cay(z):
    return (z + 1) / (z - 1)
quadrants = [('QI', 0, pi / 2), ('QII', pi / 2, pi), ('QIII', pi, 3 * pi / 2), ('QIV', 3 * pi / 2, 2 * pi)]
N = @@N@@
PHASE = mpf('@@PHASE@@')
for qname, a, b in quadrants:
    acc = {}
    for i in range(1, N + 1):
        x = a + (b - a) * (mpf(i) + PHASE) / (N + 1)
        f = ops(x)
        check('slope form', fabs(f['slope'] - (fabs(sin(x)) - fabs(cos(x)))) < TOL)
        for k, v in f.items():
            cv = cay(v)
            acc.setdefault(k, []).append((v, cv))
            if k == 'slope':
                check('Cay(slope)<0', cv < 0)
            if k == 'Plus1':
                check('Cay(Plus1)<0', cv < 0)
            if k in ('cur', 'cup'):
                check('|f|>1', fabs(v) > 1)
            if k == 'G':
                check('CayG form', fabs(cv - (1 + 4 * r2 * tan(x))) < TOL)
            if k == 'Gell':
                check('CayGe form', fabs(cv - (1 + 4 * r2 * cot(x))) < TOL)
    for k, lst in acc.items():
        vs = [p[0] for p in lst]; cs = [p[1] for p in lst]
        print(f'CENSUS {qname} {k} fmin={mp.nstr(min(vs), 10)} fmax={mp.nstr(max(vs), 10)} caymin={mp.nstr(min(cs), 10)} caymax={mp.nstr(max(cs), 10)}')
print('TOTAL', total, 'PASS', total - len(fails), 'FAIL', len(fails), fails[:10])
print('KEEPER_CENSUS_DONE @@LABEL@@')
'''

DERIV_PY = r'''
# queue-keeper slice @@LABEL@@: Steepi Cayley derivative census, @@DPS@@ digits, N=@@N@@/quadrant.
# Scope: CHECKED census evidence; not a proof.
from mpmath import mp, mpf, pi, sin, cos, tan, cot, sqrt
mp.dps = @@DPS@@
r2 = sqrt(2)
TOL = mpf(10) ** (-(mp.dps - 25))
total = 0
fails = []
def check(name, ok):
    global total
    total += 1
    if not ok:
        fails.append(name)
def CayG(x):
    G = 1 + cot(x) / (2 * r2)
    return (G + 1) / (G - 1)
def CayGe(x):
    Ge = 1 + tan(x) / (2 * r2)
    return (Ge + 1) / (Ge - 1)
quadrants = [('QI', 0, pi / 2), ('QII', pi / 2, pi), ('QIII', pi, 3 * pi / 2), ('QIV', 3 * pi / 2, 2 * pi)]
N = @@N@@
PHASE = mpf('@@PHASE@@')
for qname, a, b in quadrants:
    for i in range(1, N + 1):
        x = a + (b - a) * (mpf(i) + PHASE) / (N + 1)
        check('CayG d1', abs(mp.diff(CayG, x, 1) - 4 * r2 / cos(x) ** 2) < TOL)
        check('CayG d2', abs(mp.diff(CayG, x, 2) - 8 * r2 * tan(x) / cos(x) ** 2) < TOL * 1000)
        check('CayGe d1', abs(mp.diff(CayGe, x, 1) + 4 * r2 / sin(x) ** 2) < TOL)
        check('CayGe d2', abs(mp.diff(CayGe, x, 2) - 8 * r2 * cot(x) / sin(x) ** 2) < TOL * 1000)
print('TOTAL', total, 'PASS', total - len(fails), 'FAIL', len(fails), fails[:10])
print('KEEPER_DERIV_DONE @@LABEL@@')
'''

TOWER_PY = r'''
# queue-keeper slice @@LABEL@@: tan/cot derivative tower to order @@MAXN@@ (sympy exact
# generation via d/dx = (1+t^2) d/dt, resp. -(1+u^2) d/du), numerically verified.
# Scope: CHECKED prescan; not a proof.
import sympy as sp
from mpmath import mp, mpf, tan, cot
mp.dps = 40
t, u = sp.symbols('t u')
def Dt(F):
    return sp.expand((1 + t**2) * sp.diff(F, t))
def Du(F):
    return sp.expand(-(1 + u**2) * sp.diff(F, u))
tan_polys = [t]
for n in range(1, @@MAXN@@ + 1):
    tan_polys.append(Dt(tan_polys[-1]))
cot_polys = [u]
for n in range(1, @@MAXN@@ + 1):
    cot_polys.append(Du(cot_polys[-1]))
for n in range(9, @@MAXN@@ + 1):
    print(f'TAN d{n} =', tan_polys[n])
    print(f'COT d{n} =', cot_polys[n])
total = 0
fails = []
samples = [mpf('0.3'), mpf('0.7'), mpf('1.1'), mpf('2.0'), mpf('2.8')]
for x0 in samples:
    tv, uv = tan(x0), cot(x0)
    for n in range(1, @@MAXN@@ + 1):
        total += 1
        num = mp.diff(lambda z: tan(z), x0, n)
        sym = mpf(str(sp.N(tan_polys[n].subs(t, sp.Float(str(tv), 40)), 40)))
        if abs(num - sym) > mpf(10) ** -22:
            fails.append(f'tan n={n} x={x0}')
        total += 1
        num = mp.diff(lambda z: cot(z), x0, n)
        sym = mpf(str(sp.N(cot_polys[n].subs(u, sp.Float(str(uv), 40)), 40)))
        if abs(num - sym) > mpf(10) ** -22:
            fails.append(f'cot n={n} x={x0}')
print('TOTAL', total, 'PASS', total - len(fails), 'FAIL', len(fails), fails[:10])
print('KEEPER_TOWER_DONE @@LABEL@@')
'''

WL_NUMERIC = r'''
(* queue-keeper slice @@LABEL@@: Wolfram numeric cross-check of the Steepi
   Cayley forms and derivative forms at baked sample points, 40 digits.
   Scope: CHECKED cross-engine evidence; not a proof. *)
pts = {@@POINTS@@};
errs = {};
Do[
  x = SetPrecision[p, 40];
  G = 1 + Cot[x]/(2 Sqrt[2]);
  Ge = 1 + Tan[x]/(2 Sqrt[2]);
  CayG = (G + 1)/(G - 1);
  CayGe = (Ge + 1)/(Ge - 1);
  AppendTo[errs, Abs[CayG - (1 + 4 Sqrt[2] Tan[x])]];
  AppendTo[errs, Abs[CayGe - (1 + 4 Sqrt[2] Cot[x])]];
  AppendTo[errs, Abs[(G - 1) (Ge - 1) - 1/8]];
  AppendTo[errs, Abs[(CayG - 1) (CayGe - 1) - 32]],
  {p, pts}];
Print["n points = ", Length[pts]];
Print["max err = ", Max[errs]];
Print["PASS = ", Max[errs] < 10^-30];
Print["KEEPER_WL_DONE @@LABEL@@"];
'''

SAGE_ANGLES = r'''
# queue-keeper slice @@LABEL@@: Sage exact special-angle checks (angles
# pi/6, pi/4, pi/3 in every quadrant, quadrant set @@SET@@). Signs of
# sin/cos per quadrant are supplied as exact tables; the Cayley identity
# and the slope closed form are checked exactly, signs by 40-digit eval.
# Scope: CHECKED prescan; not a proof run.
from sage.rings.rational import Rational as _R  # targeted import sanity
total = 0
fails = []
def check(name, ok):
    global total
    total += 1
    if not ok:
        fails.append(name)
        print('FAIL', name)
base = [pi/6, pi/4, pi/3]
# per quadrant: (sin sign, cos sign) for QI..QIV
signs = [(1, 1), (1, -1), (-1, -1), (-1, 1)]
for q in range(4):
    ss, cs = signs[q]
    for b in base:
        x = b + q * pi/2
        s = sin(x); c = cos(x)
        abs_s = ss * s; abs_c = cs * c
        srx = 1/abs_s + c/s
        cxp = 1/abs_c + s/c
        slope = (cxp - srx) / (cxp * srx - 1)
        check(f'slope closed form q{q} b{b}', (slope - (abs_s - abs_c)).simplify_full() == 0)
        cay_slope = (slope + 1) / (slope - 1)
        check(f'Cay(slope) id q{q} b{b}', (cay_slope * (slope - 1) - (slope + 1)).simplify_full() == 0)
        check(f'Cay(slope)<0 q{q} b{b}', cay_slope.n(digits=40) < 0 or slope == 1)
        G = 1 + (c/s) / (2 * sqrt(2))
        Ge = 1 + (s/c) / (2 * sqrt(2))
        CayG = (G + 1) / (G - 1)
        check(f'CayG form q{q} b{b}', (CayG - (1 + 4 * sqrt(2) * (s/c))).simplify_full() == 0)
        CayGe = (Ge + 1) / (Ge - 1)
        check(f'CayGe form q{q} b{b}', (CayGe - (1 + 4 * sqrt(2) * (c/s))).simplify_full() == 0)
        check(f'product q{q} b{b}', ((G - 1) * (Ge - 1) - 1/8).simplify_full() == 0)
print('TOTAL', total, 'PASS', total - len(fails), 'FAIL', len(fails), fails[:10])
print('KEEPER_SAGE_ANGLES_DONE @@LABEL@@')
'''

SAGE_TOWER = r'''
# queue-keeper slice @@LABEL@@: Sage Cayley derivative tower, orders @@LO@@..@@HI@@,
# coefficient tables for (Cay G)^(n) and (Cay G_ell)^(n) via the t/u operators.
# Scope: CHECKED prescan record; not a proof run.
t = var('t')
u = var('u')
r2 = sqrt(2)
def Dt(F):
    return ((1 + t^2) * diff(F, t)).expand()
def Du(F):
    return (-(1 + u^2) * diff(F, u)).expand()
g = 4 * r2 * t
e = 4 * r2 / u
for n in range(1, @@HI@@ + 1):
    g = Dt(g)
    e = Du(e)
    if n >= @@LO@@:
        print(f'TANPOLY d{n} coeffs:', g.coefficients(t))
        print(f'COTPOLY d{n} coeffs:', e.coefficients(u))
print('KEEPER_SAGE_TOWER_DONE @@LABEL@@')
'''

SQL_SLICES = [
    ("SELECT status_code, count(*) AS n FROM theorems GROUP BY status_code ORDER BY status_code;\n"
     "SELECT count(*) AS total_theorems FROM theorems;"),
    ("SELECT count(*) AS dep_edges FROM theorem_deps;\n"
     "SELECT count(*) AS terms FROM terms;\n"
     "SELECT count(*) AS orphan_deps FROM theorem_deps d LEFT JOIN theorems t ON t.id = d.theorem_id WHERE t.id IS NULL;"),
    "SELECT id, status_code, version, updated_at FROM theorems ORDER BY updated_at DESC LIMIT 12;",
    "SELECT book, status_code, count(*) AS n FROM theorems GROUP BY book, status_code ORDER BY book, status_code;",
]

# ---------------------------------------------------------------- backlog

def _fill(tpl, **kw):
    out = tpl
    for k, v in kw.items():
        out = out.replace(f"@@{k}@@", str(v))
    out = out.replace("@@PHASE@@", "0")  # v1 slices predate the phase parameter
    return out

def _wl_points(seed):
    rng = random.Random(seed)
    pts = []
    for q in range(4):
        for _ in range(6):
            pts.append(q * 1.5707963267948966 + rng.uniform(0.05, 1.52))
    return ", ".join(f"{p:.15f}" for p in pts)

def _file_payload(name):
    return (HERE.parent.parent / "queue-fill-2026-11-04" / name).read_text()

def build_backlog():
    B = []
    def add(label, jobs):
        B.append({"label": label, "jobs": jobs})
    add("tower12+wlA+sageangles0", [
        ("python", _fill(TOWER_PY, LABEL="tower12", MAXN=12), 900),
        ("wolfram", _fill(WL_NUMERIC, LABEL="wlA", POINTS=_wl_points(1101)), 600),
        ("sage", _fill(SAGE_ANGLES, LABEL="sageangles0", SET=0), 600)])
    add("census100x1600+sql0", [
        ("python", _fill(CENSUS_PY, LABEL="census100x1600", DPS=100, N=1600), 1500),
        ("sql", SQL_SLICES[0], 120)])
    add("deriv80x300+sagetower13-16", [
        ("python", _fill(DERIV_PY, LABEL="deriv80x300", DPS=80, N=300), 1500),
        ("sage", _fill(SAGE_TOWER, LABEL="sagetower13-16", LO=13, HI=16), 900)])
    add("tower16+wlB", [
        ("python", _fill(TOWER_PY, LABEL="tower16", MAXN=16), 1200),
        ("wolfram", _fill(WL_NUMERIC, LABEL="wlB", POINTS=_wl_points(2202)), 600)])
    add("census120x3200+sql1", [
        ("python", _fill(CENSUS_PY, LABEL="census120x3200", DPS=120, N=3200), 1500),
        ("sql", SQL_SLICES[1], 120)])
    add("deriv100x600+sageangles1", [
        ("python", _fill(DERIV_PY, LABEL="deriv100x600", DPS=100, N=600), 1500),
        ("sage", _fill(SAGE_ANGLES, LABEL="sageangles1", SET=1), 600)])
    add("tower20+sagetower17-20", [
        ("python", _fill(TOWER_PY, LABEL="tower20", MAXN=20), 1200),
        ("sage", _fill(SAGE_TOWER, LABEL="sagetower17-20", LO=17, HI=20), 900)])
    add("census50x3200+wlC+sql2", [
        ("python", _fill(CENSUS_PY, LABEL="census50x3200", DPS=50, N=3200), 1500),
        ("wolfram", _fill(WL_NUMERIC, LABEL="wlC", POINTS=_wl_points(3303)), 600),
        ("sql", SQL_SLICES[2], 120)])
    add("deriv50x600+sageangles2", [
        ("python", _fill(DERIV_PY, LABEL="deriv50x600", DPS=50, N=600), 1500),
        ("sage", _fill(SAGE_ANGLES, LABEL="sageangles2", SET=2), 600)])
    add("census80x1600+sagetower21-24", [
        ("python", _fill(CENSUS_PY, LABEL="census80x1600", DPS=80, N=1600), 1500),
        ("sage", _fill(SAGE_TOWER, LABEL="sagetower21-24", LO=21, HI=24), 900)])
    add("deriv120x300+wlD", [
        ("python", _fill(DERIV_PY, LABEL="deriv120x300", DPS=120, N=300), 1500),
        ("wolfram", _fill(WL_NUMERIC, LABEL="wlD", POINTS=_wl_points(4404)), 600)])
    add("census100x3200+sql3", [
        ("python", _fill(CENSUS_PY, LABEL="census100x3200", DPS=100, N=3200), 1500),
        ("sql", SQL_SLICES[3], 120)])
    add("sageangles3+tower24", [
        ("sage", _fill(SAGE_ANGLES, LABEL="sageangles3", SET=3), 600),
        ("python", _fill(TOWER_PY, LABEL="tower24", MAXN=24), 1200)])
    add("census120x1600+deriv60x900", [
        ("python", _fill(CENSUS_PY, LABEL="census120x1600", DPS=120, N=1600), 1500),
        ("python", _fill(DERIV_PY, LABEL="deriv60x900", DPS=60, N=900), 1500)])
    add("wlE+sagetower25-28+sql0b", [
        ("wolfram", _fill(WL_NUMERIC, LABEL="wlE", POINTS=_wl_points(5505)), 600),
        ("sage", _fill(SAGE_TOWER, LABEL="sagetower25-28", LO=25, HI=28), 900),
        ("sql", SQL_SLICES[0], 120)])
    add("census60x2400+deriv80x450", [
        ("python", _fill(CENSUS_PY, LABEL="census60x2400", DPS=60, N=2400), 1500),
        ("python", _fill(DERIV_PY, LABEL="deriv80x450", DPS=80, N=450), 1500)])
    # Independent re-verification re-runs of the 2026-11-04 queue-fill batches.
    add("recheck-queuefill-batch1", [
        ("python", _file_payload("steepi_cayley_symbolic.py"), 600),
        ("sage", _file_payload("steepi_cayley_sage.sage"), 600),
        ("wolfram", _file_payload("steepi_cayley_wolfram.wl"), 600),
        ("python", _file_payload("steepi_cayley_numeric.py"), 900)])
    add("recheck-queuefill-batch2", [
        ("python", _file_payload("cayley_family_census.py"), 1500),
        ("python", _file_payload("steepi_deriv_census.py"), 1500),
        ("sage", _file_payload("steepi_tower12_sage.sage"), 900),
        ("wolfram", _file_payload("tancot_tower_wolfram.wl"), 900)])
    return B

TOWER_PY2 = TOWER_PY.replace(
    "    for n in range(1, @@MAXN@@ + 1):\n        total += 1",
    "    for n in range(1, min(@@MAXN@@, @@VMAX@@) + 1):\n        total += 1")

ANGLES2 = SAGE_ANGLES.replace("base = [pi/6, pi/4, pi/3]", "base = [@@BASES@@]")

CORE_ID_PY = r'''
# queue-keeper slice @@LABEL@@: core-operator identity checks at seeded points
# (seed @@SEED@@), 50 digits. Identities: reciprocal pairs, una definitions,
# Kitinverex/Kitexpon cos(2x) law, the run-1844 elliptic identity
# sin(2x)/4 = 1/(A + B - 1/A - 1/B) with A = cxp, B = srx, the settled co-una
# written expansions (cur/cup, Kit's 2026-11-02 ruling), the slope closed form,
# and the QI factor-return derivative laws urx' = -(krx/2) urx,
# uxp' = +(kxp/2) uxp (proved at QI scope, 2026-10-28).
# Scope: CHECKED spot evidence; not a proof.
import random
from mpmath import mp, mpf, pi, sin, cos, tan, cot, fabs
mp.dps = 50
TOL = mpf(10) ** -38
rng = random.Random(@@SEED@@)
total = 0
fails = []
def check(name, ok):
    global total
    total += 1
    if not ok:
        fails.append(name)
def ops(x):
    srx = fabs(1 / sin(x)) + cot(x)
    cxp = fabs(1 / cos(x)) + tan(x)
    return srx, 1 / srx, cxp, 1 / cxp
quadrants = [(0, pi / 2), (pi / 2, pi), (pi, 3 * pi / 2), (3 * pi / 2, 2 * pi)]
for qi, (a, b) in enumerate(quadrants):
    for j in range(8):
        x = a + mpf(str(rng.uniform(0.03, 1.54)))
        srx, sxp, cxp, crx = ops(x)
        urx, uxp = srx - crx, cxp - sxp
        krx, kxp = srx + crx, sxp + cxp
        check('srx*sxp=1', fabs(srx * sxp - 1) < TOL)
        check('cxp*crx=1', fabs(cxp * crx - 1) < TOL)
        check('cos2 law', fabs(cos(2 * x) - (krx - kxp) / (urx + uxp)) < TOL)
        check('elliptic', fabs(sin(2 * x) / 4 - 1 / (cxp + srx - 1 / cxp - 1 / srx)) < TOL)
        cur_exp = -fabs(1 / sin(x)) - cot(x) + 1 / (tan(x) + fabs(1 / cos(x)))
        check('cur expansion = -urx', fabs(cur_exp + urx) < TOL)
        cup_exp = -fabs(1 / cos(x)) - tan(x) + 1 / (fabs(1 / sin(x)) + cot(x))
        check('cup expansion = -uxp', fabs(cup_exp + uxp) < TOL)
        slope = (cxp - srx) / (cxp * srx - 1)
        check('slope closed form', fabs(slope - (fabs(sin(x)) - fabs(cos(x)))) < TOL)
        if qi == 0:
            check("urx factor-return", fabs(mp.diff(lambda z: ops(z)[0] - ops(z)[3], x) + (krx / 2) * urx) < mpf(10) ** -30)
            check("uxp factor-return", fabs(mp.diff(lambda z: ops(z)[2] - ops(z)[1], x) - (kxp / 2) * uxp) < mpf(10) ** -30)
print('TOTAL', total, 'PASS', total - len(fails), 'FAIL', len(fails), fails[:10])
print('KEEPER_CORE_ID_DONE @@LABEL@@')
'''

def build_backlog_v2():
    """Generated backlog (2026-11-04, Kit's 'much bigger backlog' order):
    parameter-space product over the v1 families plus seeded core-identity
    checks. Deterministic; slices interleaved round-robin across families
    so coverage stays mixed from the first slice on."""
    fams = {}

    census = []
    for dps in (50, 80, 100, 120, 150, 200):
        for n in (1600, 3200, 6400):
            for ph in ("0", "0.3", "0.6"):
                census.append((f"census{dps}x{n}p{ph}",
                               [("python", _fill(CENSUS_PY, LABEL=f"census{dps}x{n}p{ph}", DPS=dps, N=n, PHASE=ph), 1800)]))
    fams["census"] = census

    deriv = []
    for dps in (50, 80, 100, 120):
        for n in (600, 1200, 2400):
            for ph in ("0", "0.3", "0.6"):
                deriv.append((f"deriv{dps}x{n}p{ph}",
                              [("python", _fill(DERIV_PY, LABEL=f"deriv{dps}x{n}p{ph}", DPS=dps, N=n, PHASE=ph), 1800)]))
    fams["deriv"] = deriv

    fams["core"] = [(f"coreid{seed}",
                     [("python", _fill(CORE_ID_PY, LABEL=f"coreid{seed}", SEED=seed), 900)])
                    for seed in range(7001, 7121)]

    fams["wl"] = [(f"wl{seed}",
                   [("wolfram", _fill(WL_NUMERIC, LABEL=f"wl{seed}", POINTS=_wl_points(seed)), 600)])
                  for seed in range(9001, 9121)]

    towers = []
    for mx in (28, 32, 36, 40):
        towers.append((f"tower{mx}", [("python", _fill(TOWER_PY2, LABEL=f"tower{mx}", MAXN=mx, VMAX=12), 1500)]))
    for lo, hi in ((13, 16), (17, 20), (21, 24), (25, 28), (29, 32), (33, 36), (37, 40)):
        towers.append((f"sagetower{lo}-{hi}",
                       [("sage", _fill(SAGE_TOWER, LABEL=f"sagetower{lo}-{hi}", LO=lo, HI=hi), 1200)]))
    fams["towers"] = towers

    angle_sets = ["pi/6, pi/4, pi/3", "pi/5, pi/10, pi/4", "pi/12, pi/6, pi/5",
                  "pi/10, pi/3, 2*pi/5", "pi/12, pi/5, pi/3", "pi/10, pi/6, pi/12"]
    fams["angles"] = [(f"sageangles-v2-{i}",
                       [("sage", _fill(ANGLES2, LABEL=f"sageangles-v2-{i}", SET=i, BASES=bases), 900)])
                      for i, bases in enumerate(angle_sets)]

    rechecks = []
    for r in range(8):
        rechecks.append((f"recheck-batch1-r{r}", [
            ("python", _file_payload("steepi_cayley_symbolic.py"), 600),
            ("sage", _file_payload("steepi_cayley_sage.sage"), 600),
            ("wolfram", _file_payload("steepi_cayley_wolfram.wl"), 600),
            ("python", _file_payload("steepi_cayley_numeric.py"), 900)]))
        rechecks.append((f"recheck-batch2-r{r}", [
            ("python", _file_payload("cayley_family_census.py"), 1500),
            ("python", _file_payload("steepi_deriv_census.py"), 1500),
            ("sage", _file_payload("steepi_tower12_sage.sage"), 900),
            ("wolfram", _file_payload("tancot_tower_wolfram.wl"), 900)]))
    fams["rechecks"] = rechecks

    fams["sql"] = [(f"sqlsnap{r}", [("sql", SQL_SLICES[r % 4], 120)]) for r in range(24)]

    order = ["census", "deriv", "core", "wl", "towers", "angles", "rechecks", "sql"]
    out = []
    idx = {k: 0 for k in order}
    left = sum(len(fams[k]) for k in order)
    while left:
        for k in order:
            if idx[k] < len(fams[k]):
                label, jobs = fams[k][idx[k]]
                idx[k] += 1
                left -= 1
                out.append({"label": f"v2-{label}", "jobs": jobs})
    # Every third census slice also carries a lab-DB snapshot companion.
    n = 0
    for sl in out:
        if sl["label"].startswith("v2-census"):
            n += 1
            if n % 3 == 0:
                sl["jobs"] = sl["jobs"] + [("sql", SQL_SLICES[n % 4], 120)]
    return out

BACKLOG = build_backlog() + build_backlog_v2()

# ------------------------------------------------- self-regenerating tail

REGEN_ORDER = ["census", "deriv", "core", "wl", "towers", "angles", "rechecks", "sql"]

def _regen_phase(k, offset=0.0):
    # Golden-step phases in [0,1): deterministic and effectively
    # non-repeating at the printed precision, inside the grid-offset cap.
    return f"{(k * 0.6180339887498949 + offset) % 1.0:.4f}"

def generate_regen_slice(r):
    """Mint regen slice r (r >= 0) deterministically from the v2 families.
    Pure function of r — no state beyond the slice index is needed."""
    fam = REGEN_ORDER[r % len(REGEN_ORDER)]
    k = r // len(REGEN_ORDER)
    tag = f"regen{r}"
    if fam == "census":
        dps = (50, 80, 100, 120, 150, 200)[k % 6]
        n = (1600, 3200, 6400)[(k // 6) % 3]
        ph = _regen_phase(k)
        label = f"{tag}-census{dps}x{n}p{ph}"
        jobs = [("python", _fill(CENSUS_PY, LABEL=label, DPS=dps, N=n, PHASE=ph), 1800)]
        if k % 3 == 2:
            jobs.append(("sql", SQL_SLICES[k % 4], 120))
        return {"label": label, "jobs": jobs}
    if fam == "deriv":
        dps = (50, 80, 100, 120, 150)[k % 5]
        n = (600, 1200, 2400, 4800)[(k // 5) % 4]
        ph = _regen_phase(k, 0.31)
        label = f"{tag}-deriv{dps}x{n}p{ph}"
        return {"label": label, "jobs": [("python", _fill(DERIV_PY, LABEL=label, DPS=dps, N=n, PHASE=ph), 1800)]}
    if fam == "core":
        seed = 7121 + k
        label = f"{tag}-coreid{seed}"
        return {"label": label, "jobs": [("python", _fill(CORE_ID_PY, LABEL=label, SEED=seed), 900)]}
    if fam == "wl":
        seed = 9121 + k
        label = f"{tag}-wl{seed}"
        return {"label": label, "jobs": [("wolfram", _fill(WL_NUMERIC, LABEL=label, POINTS=_wl_points(seed)), 600)]}
    if fam == "towers":
        if k % 2 == 0:
            mx = 28 + 4 * ((k // 2) % 6)  # 28..48
            label = f"{tag}-tower{mx}"
            return {"label": label, "jobs": [("python", _fill(TOWER_PY2, LABEL=label, MAXN=mx, VMAX=12), 1500)]}
        lo = 13 + 4 * ((k // 2) % 10)  # 13..49, hi <= 52
        label = f"{tag}-sagetower{lo}-{lo + 3}"
        return {"label": label, "jobs": [("sage", _fill(SAGE_TOWER, LABEL=label, LO=lo, HI=lo + 3), 1200)]}
    if fam == "angles":
        angle_sets = ["pi/6, pi/4, pi/3", "pi/5, pi/10, pi/4", "pi/12, pi/6, pi/5",
                      "pi/10, pi/3, 2*pi/5", "pi/12, pi/5, pi/3", "pi/10, pi/6, pi/12"]
        label = f"{tag}-sageangles-g{k}"
        return {"label": label, "jobs": [("sage", _fill(ANGLES2, LABEL=label, SET=k % 6, BASES=angle_sets[k % 6]), 900)]}
    if fam == "rechecks":
        if k % 2 == 0:
            label = f"{tag}-recheck-batch1"
            jobs = [("python", _file_payload("steepi_cayley_symbolic.py"), 600),
                    ("sage", _file_payload("steepi_cayley_sage.sage"), 600),
                    ("wolfram", _file_payload("steepi_cayley_wolfram.wl"), 600),
                    ("python", _file_payload("steepi_cayley_numeric.py"), 900)]
        else:
            label = f"{tag}-recheck-batch2"
            jobs = [("python", _file_payload("cayley_family_census.py"), 1500),
                    ("python", _file_payload("steepi_deriv_census.py"), 1500),
                    ("sage", _file_payload("steepi_tower12_sage.sage"), 900),
                    ("wolfram", _file_payload("tancot_tower_wolfram.wl"), 900)]
        return {"label": label, "jobs": jobs}
    label = f"{tag}-sqlsnap{k % 4}"
    return {"label": label, "jobs": [("sql", SQL_SLICES[k % 4], 120)]}

def get_slice(idx):
    if idx < len(BACKLOG):
        return BACKLOG[idx]
    return generate_regen_slice(idx - len(BACKLOG))

# ---------------------------------------------------------------- engine

def _depth():
    out = pc._psql("SELECT status, count(*) FROM calc_jobs GROUP BY status;")
    counts = {}
    for line in out.splitlines():
        if "|" in line:
            s, _, n = line.partition("|")
            try:
                counts[s.strip()] = int(n.strip())
            except ValueError:
                pass
    return counts.get("staged", 0) + counts.get("running", 0), counts

def _dupe_exists(kind, code):
    """True when a byte-identical job is already in flight (staged/running)
    or completed within the dedup window. Hash compared in SQL via md5() so
    no payload text crosses the wire."""
    import hashlib
    h = hashlib.md5(code.encode("utf-8")).hexdigest()
    q = ("SELECT 1 FROM calc_jobs WHERE kind = '%s' AND md5(payload) = '%s' "
         "AND (status IN ('staged','running') "
         "OR (status = 'done' AND finished_at > now() - interval '%d days')) "
         "LIMIT 1;" % (kind, h, DEDUP_WINDOW_DAYS))
    out = pc._psql(q)
    return any(line.strip() == "1" for line in out.splitlines())

def _load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"next_slice": 0, "in_slice_staged": 0, "slices_done": 0, "jobs_staged": 0}

def _save_state(st):
    STATE.write_text(json.dumps(st, indent=1))

def _log(rec):
    rec["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")

def main():
    dry = "--dry-run" in sys.argv
    try:
        depth, counts = _depth()
    except pc.TransportError as e:
        rec = {"status": "transport_error", "detail": str(e)[:200]}
        if not dry:
            _log(rec)
        print(json.dumps(rec))
        return 3
    st = _load_state()
    if dry:
        print(json.dumps({"status": "dry_run", "depth": depth, "counts": counts,
                          "backlog_remaining": "unbounded (self-regenerating)",
                          "self_regenerating": True,
                          "regen_slices_minted": max(0, st["next_slice"] - len(BACKLOG)),
                          "next_slice": st["next_slice"]}))
        return 0
    staged_ids = []
    slices_touched = []
    dedup_skipped_jobs = 0
    dedup_skipped_slices = []
    consecutive_skips = 0
    if depth < LOW_WATER:
        while depth + len(staged_ids) < TARGET:
            sl = get_slice(st["next_slice"])
            jobs = sl["jobs"]
            start = st["in_slice_staged"]
            # Intake dedup (Kit 2026-11-12): drop byte-identical jobs that
            # are already in flight or completed within the window. A job
            # staged by an earlier, transport-interrupted pass reads as an
            # in-flight dupe here, so this also hardens resume.
            try:
                fresh = [(kind, code, timeout) for kind, code, timeout
                         in jobs[start:] if not _dupe_exists(kind, code)]
            except pc.TransportError as e:
                _save_state(st)
                rec = {"status": "transport_error", "detail": str(e)[:200],
                       "staged_this_pass": staged_ids, "slice": sl["label"],
                       "phase": "dedup_check"}
                _log(rec)
                print(json.dumps(rec))
                return 3
            n_dupes = len(jobs[start:]) - len(fresh)
            if n_dupes:
                dedup_skipped_jobs += n_dupes
                st["dedup_skipped_jobs"] = st.get("dedup_skipped_jobs", 0) + n_dupes
            if not fresh:
                # Whole slice deduped: consume it and move on. The safety
                # cap keeps a pathological all-dupe stretch from spinning.
                dedup_skipped_slices.append(sl["label"])
                st["dedup_skipped_slices"] = st.get("dedup_skipped_slices", 0) + 1
                st["next_slice"] += 1
                st["in_slice_staged"] = 0
                st["slices_done"] += 1
                _save_state(st)
                consecutive_skips += 1
                if consecutive_skips >= DEDUP_MAX_CONSECUTIVE_SKIPS:
                    break
                continue
            consecutive_skips = 0
            # Stage the slice's remaining jobs in ONE batch invocation
            # (2026-11-11 transport hardening, per GPT's investigation):
            # one connection setup per slice instead of one per job.
            # The batch token is deterministic in the slice index, so a
            # resumed pass after an ambiguous transport failure re-asks
            # for the same tokens and gets the already-staged ids back
            # instead of duplicating jobs. (jobs_staged may then count
            # a re-returned id once more — a counter statistic only.)
            items = [{"kind": kind, "code": code, "timeout": timeout}
                     for kind, code, timeout in fresh]
            try:
                ids = pc.stage_many(items, by=BY,
                                    batch_token=f"qkeeper-slice{st['next_slice']}",
                                    token_offset=start)
            except pc.TransportError as e:
                _save_state(st)
                rec = {"status": "transport_error", "detail": str(e)[:200],
                       "staged_this_pass": staged_ids, "slice": sl["label"]}
                _log(rec)
                print(json.dumps(rec))
                return 3
            staged_ids.extend(ids)
            st["jobs_staged"] += len(ids)
            st["next_slice"] += 1
            st["in_slice_staged"] = 0
            st["slices_done"] += 1
            slices_touched.append(sl["label"])
            _save_state(st)
    rec = {"status": "ok", "depth_before": depth, "staged": staged_ids,
           "slices": slices_touched, "backlog_remaining": "unbounded (self-regenerating)",
           "self_regenerating": True,
           "dedup_skipped_jobs": dedup_skipped_jobs,
           "dedup_skipped_slices": dedup_skipped_slices,
           "regen_slices_minted": max(0, st["next_slice"] - len(BACKLOG))}
    _log(rec)
    print(json.dumps(rec))
    return 0

if __name__ == "__main__":
    sys.exit(main())
