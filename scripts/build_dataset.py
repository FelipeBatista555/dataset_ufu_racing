"""Builds the reference dataset (real Speeduino logs + synthetic transients)
following the channel dictionary of the report (section 4.1)."""
import sys, os, glob, math, csv, shutil, random, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlg

ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'dataset', 'brutos')
OUT = os.path.join(ROOT, 'dataset')
PSI2BAR = 0.0689476
BRT = datetime.timezone(datetime.timedelta(hours=-3))

for d in ['reais', 'sinteticos']:
    shutil.rmtree(os.path.join(OUT, d), ignore_errors=True)
for d in ['brutos', 'reais/csv', 'reais/line_protocol', 'sinteticos/csv', 'sinteticos/line_protocol']:
    os.makedirs(os.path.join(OUT, d), exist_ok=True)

# measurement, field, unit, source channel, conversion
MAP = [
    ('motor', 'rpm', 'rpm', 'RPM', None),
    ('motor', 'map', 'kPa', 'MAP', None),
    ('motor', 'tps', '%', 'TPS', None),
    ('motor', 'lambda', 'adimensional', 'Lambda', None),
    ('motor', 'coolant', '°C', 'CLT', None),
    ('motor', 'iat', '°C', 'IAT', None),
    ('motor', 'oil_pressure', 'bar', 'Oil Pressure', PSI2BAR),
    ('motor', 'fuel_pressure', 'bar', 'Fuel Pressure', PSI2BAR),
    ('motor', 'ventoinha', '0/1', 'Fan', None),
    ('eletrico', 'battery_voltage', 'V', 'Battery V', None),
    ('dinamica', 'speed', 'km/h', 'Wheel Speed _kph', None),
]
FIELDS = [m[1] for m in MAP]
DIGITS = {'lambda': 3, 'oil_pressure': 2, 'fuel_pressure': 2, 'battery_voltage': 1}

def fmt(field, v):
    d = DIGITS.get(field, 0)
    return f'{v:.{d}f}' if d else str(int(round(v)))

def write(rows, name, kind, sessao, note):
    """rows: list of dicts with timestamp_ms + FIELDS"""
    base = os.path.join(OUT, kind)
    with open(os.path.join(base, 'csv', name + '.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['timestamp_ms', 'sessao', 'volta'] + FIELDS)
        for r in rows:
            w.writerow([r['timestamp_ms'], sessao, r.get('volta', 0)] + [fmt(k, r[k]) for k in FIELDS])
    with open(os.path.join(base, 'line_protocol', name + '.lp'), 'w', encoding='utf-8') as f:
        for r in rows:
            for meas in ['motor', 'eletrico', 'dinamica']:
                parts = []
                for m, fld, *_ in MAP:
                    if m != meas: continue
                    val = fmt(fld, r[fld])
                    parts.append(f'{fld}={val}i' if fld == 'ventoinha' else f'{fld}={val}')
                f.write(f'{meas},sessao={sessao},volta={r.get("volta", 0)} {",".join(parts)} {r["timestamp_ms"]}\n')
    return dict(arquivo=name, tipo=kind, linhas=len(rows), nota=note)

index = []
stats = []
# ---------- real logs ----------
for p in sorted(glob.glob(os.path.join(SRC, '*.mlg'))):
    r = mlg.parse(p)
    names = [f['name'] for f in r['fields']]
    ix = {n: names.index(n) for n in ['Time'] + [m[3] for m in MAP]}
    raw = r['rows']
    keep = [row for i, row in enumerate(raw)
            if math.isfinite(row[ix['Time']]) and not (i > 0 and row[ix['Time']] == 0)]
    dropped = len(raw) - len(keep)
    # header timestamp = computer local time (same as the file name), Brasilia UTC-3
    local = datetime.datetime.fromtimestamp(r['timestamp'], datetime.timezone.utc).replace(tzinfo=BRT)
    t0_ms = int(local.timestamp() * 1000)
    tfirst = keep[0][ix['Time']]
    rows = []
    for row in keep:
        d = {'timestamp_ms': t0_ms + int(round((row[ix['Time']] - tfirst) * 1000))}
        for m, fld, unit, ch, conv in MAP:
            v = row[ix[ch]]
            d[fld] = v * conv if conv else v
        rows.append(d)
    stem = os.path.basename(p)[:-4]
    sessao = 'logreal_' + stem.replace('-', '').replace('.', '').replace('_', '_')
    note = f'log real; {dropped} linhas descartadas (tempo inválido ou zeradas no fim)'
    index.append(write(rows, 'logreal_' + stem.replace('.', '-'), 'reais', sessao, note))
    on = [x for x in rows if x['rpm'] > 500]
    stats.append((stem, len(rows), round(len(on) / 15 / 60, 1), max(x['rpm'] for x in rows)))

# ---------- synthetic transients (15 Hz, like the real logs) ----------
random.seed(42)
HZ = 15
T0 = int(datetime.datetime(2027, 1, 1, 12, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)

def base_row(i, rpm, coolant=82, oil=None, fuel=4.7, batt=13.0, lam=0.92, tps=None):
    n = lambda s: random.gauss(0, s)
    tps = tps if tps is not None else max(0, min(100, (rpm - 1600) / 110 + n(2)))
    oil = oil if oil is not None else 1.5 + rpm / 1500 + n(0.1)
    return {'timestamp_ms': T0 + int(i * 1000 / HZ), 'rpm': max(0, rpm + n(40)),
            'map': 35 + tps * 0.58 + n(1), 'tps': tps, 'lambda': lam + n(0.01),
            'coolant': coolant, 'iat': 30 + n(0.3), 'oil_pressure': max(0, oil),
            'fuel_pressure': fuel + n(0.05), 'ventoinha': 1 if coolant >= 95 else 0,
            'battery_voltage': batt + n(0.05), 'speed': max(0, rpm / 150 + n(1))}

def lap_rpm(t):  # a 20 s cycle between 4,000 and 11,000 rpm
    ph = (t % 20) / 20
    return 4000 + 7000 * (ph if ph < 0.8 else (1 - ph) * 4)

cases = {}
# 1. overheating: coolant rises from 88 to 110 °C over 120 s
rows = []
for i in range(120 * HZ):
    t = i / HZ
    rows.append(base_row(i, lap_rpm(t), coolant=88 + 22 * t / 120))
cases['transitorio_superaquecimento'] = (rows, 'água sobe de 88 a 110 °C em 120 s; alarme deve disparar ao passar 105 °C por 2 s')
# 2. oil pressure loss: at t=40 s drops to 0,6 bar for 6 s with rpm > 3,000
rows = []
for i in range(80 * HZ):
    t = i / HZ
    rpm = lap_rpm(t)
    oil = 0.6 if 40 <= t < 46 else None
    rows.append(base_row(i, rpm, oil=oil))
cases['transitorio_pressao_oleo'] = (rows, 'óleo cai para 0,6 bar entre 40 e 46 s com RPM acima de 3.000; alarme deve disparar')
# 3. battery: short dip (2,5 s, no alarm) and long dip (8 s, alarm)
rows = []
for i in range(90 * HZ):
    t = i / HZ
    b = 10.5 if 20 <= t < 22.5 else (11.4 if 50 <= t < 58 else 13.0)
    rows.append(base_row(i, lap_rpm(t), batt=b))
cases['transitorio_bateria'] = (rows, 'queda de 2,5 s para 10,5 V (não deve alarmar) e de 8 s para 11,4 V (deve alarmar)')
# 4. lean mixture at full throttle
rows = []
for i in range(60 * HZ):
    t = i / HZ
    lam = 1.12 if 30 <= t < 33 else 0.9
    rows.append(base_row(i, 9000 if 25 <= t < 35 else lap_rpm(t), lam=lam, tps=90 if 25 <= t < 35 else None))
cases['transitorio_lambda_pobre'] = (rows, 'lambda 1,12 com TPS 90% por 3 s; alerta de mistura pobre deve aparecer')
# 5. packet loss: 10 % random drops and two 1 s gaps
rows = []
for i in range(60 * HZ):
    t = i / HZ
    if 20 <= t < 21 or 45 <= t < 46 or random.random() < 0.10: continue
    rows.append(base_row(i, lap_rpm(t)))
cases['transitorio_perda_pacotes'] = (rows, '10 % de pacotes perdidos ao acaso e dois buracos de 1 s; o painel não deve travar')

for name, (rows, note) in cases.items():
    index.append(write(rows, name, 'sinteticos', name.replace('transitorio_', 'sint_'), note))

with open(os.path.join(OUT, 'indice.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['arquivo', 'tipo', 'linhas', 'nota'])
    w.writeheader(); w.writerows(index)
with open(os.path.join(OUT, 'dicionario.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['measurement', 'field', 'unidade', 'canal_speeduino', 'conversao'])
    for m, fld, unit, ch, conv in MAP:
        w.writerow([m, fld, unit, ch, 'PSI x 0,0689476' if conv else ''])
for s in stats: print(s)
for x in index: print(x)
