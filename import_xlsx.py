"""Liest die Excel-Kopie (klartext/quelle.xlsx) -> klartext/params.json + klartext/fehlende_felder.csv
Aufruf:  python3 -I import_xlsx.py klartext/quelle.xlsx
Nur lesen; die Excel-Datei wird nicht veraendert. Klartext-Ausgaben liegen in klartext/ (nicht im Repo)."""
import sys, re, json, csv, os
sys.argv = [sys.argv[0], sys.argv[1]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xlsx_read as rd

CODE = re.compile(r'^\d\d-\d{3}$')
# Blatt: (Spalten fuer Code-Teile, Beschreibungsspalten, Wertespalten->Geraet, Abschnittsspalte, Ebene-Spalten)
CFG = {
 'WP':            ((6,7),  (10,11), {12:'WP1',13:'WP2',14:'WP3',15:'ZH'}, 9, True),
 'ZH':            ((6,7),  (10,11), {11:'ZH'}, 9, True),
 'Wärme-Mgr.':    ((6,7),  (10,11), {11:'WM'}, 9, True),
 'Kaskaden-Mgr.': ((5,6),  (10,11), {11:'WE1',12:'WE2',13:'WE3',14:'ZH'}, 9, True),
 'WWK':           ((6,7),  (10,11), {12:'WWK'}, 9, True),
 'Heizkreise':    ((1,2),  (5,),    {6:'Direkt',7:'A',8:'B',9:'C'}, 4, False),
}
WARN = {'06-076': 'Appl.-Typ Wärmemanager: NIE nur zum Lesen am Regler öffnen - überschreibt Parameter (Vorfall 30.11./1.12.)'}

# Zeilen ohne Code in Excel, die als Parameter gelten sollen (Thomas 07.12.): Platzhalter-Code X-nnn
EXTRA = {('WP','WE Vor-Rücklaufspreizung WW-Betrieb'): ('X-001','WE Vor-Rücklaufspreizung WW-Betrieb'),
         ('WWK','Legionellenprogramm **'): ('X-002','Legionellenprogramm'),
         ('WWK','FWS:'): ('X-003','Legionellenprogramm FWS')}
GRP = {'WP':'WP','ZH':'ZH','Wärme-Mgr.':'WM','Kaskaden-Mgr.':'KM','WWK':'WWK','Heizkreise':'HK'}
recs, order = {}, []
skipped, dups = [], []
for sheet, (cc, dc, vc, sc, eb) in CFG.items():
    idx = rd.names.index(sheet) + 1
    prev = None; section = ''
    for n, d in enumerate(rd.sheet(idx), 1):
        g = lambda c: (d.get(c) or '').strip()
        parts = [g(c) for c in cc]
        code = f'{parts[0]}-{parts[1]}' if all(parts) else ''
        desc = next((g(c) for c in dc if g(c)), '')
        vals = {dev: g(c) for c, dev in vc.items() if g(c)}
        if (sheet, desc) in EXTRA and vals:
            code, desc = EXTRA[(sheet, desc)]
            if sheet == 'WWK' and g(13): vals['WWK'] += ' | ' + g(13)
        if not CODE.match(code) and not code.startswith('X-'):
            if g(sc) and not vals:
                section = g(sc).replace('\n', ' '); prev = None; continue
            if desc.lstrip().startswith('(') and prev is not None:
                prev['options'] = (prev['options'] + '\n' + desc.strip()).strip(); continue
            if desc or vals:
                skipped.append((sheet, n, desc, str(vals)))
            continue
        r = recs.get(code)
        ebene = [i for i, c in enumerate((1,2,3,4)) if eb and g(c) == 'x']
        if r is None:
            r = recs[code] = dict(code=code, name=desc, alt_namen=[], section=section, sheets=[sheet],
                                  options='', ebene=ebene, werte=[], bem='', min='', max='', einheit='',
                                  warn=WARN.get(code, ''), konflikt='')
            order.append(code)
        else:
            if sheet not in r['sheets']: r['sheets'].append(sheet)
            if desc and desc != r['name'] and desc not in r['alt_namen']: r['alt_namen'].append(desc)
            if sheet == r['sheets'][0]: dups.append((sheet, n, code))
            r['ebene'] = sorted(set(r['ebene']) | set(ebene))
        for dev, v in vals.items():
            ex = [w for w in r['werte'] if w['g'] == dev and w['q'] == sheet]
            if ex:
                if not ex[0]['v']: ex[0]['v'] = v
            else:
                r['werte'].append(dict(g=dev, v=v, q=sheet))
        prev = r

# Konflikte: gleiches Geraet, verschiedene Werte aus verschiedenen Blaettern
for r in recs.values():
    byg = {}
    for w in r['werte']: byg.setdefault(w['g'], []).append(w)
    c = [f"{g}: " + ' / '.join(f"{w['q']}={w['v']}" for w in ws) for g, ws in byg.items() if len({w['v'] for w in ws}) > 1]
    r['konflikt'] = '; '.join(c)
# Entschiedener Konflikt (Thomas 07.12.): 09-000 gilt ZH-Blatt = 0,5
r = recs['09-000']
r['werte'] = [w for w in r['werte'] if not (w['g'] == 'ZH' and w['q'] == 'WP')]
r['konflikt'] = ''
r['bem'] = 'WP-Blatt zeigte für ZH 2; gilt 0,5 (Thomas 07.12.2026)'

# Changes -> Log
log = []
cur = ''
rows = rd.sheet(rd.names.index('Changes') + 1)
for n, d in enumerate(rows, 1):
    if n <= 4: continue
    g = lambda c: (d.get(c) or '').strip()
    m = re.match(r'^(\d{1,2})\.(\d{1,2})\.$', g(0))
    if m: cur = f'2026-{int(m.group(2)):02d}-{int(m.group(1)):02d}'
    if not any(g(c) for c in (1,2,3,4)): continue
    code = g(1) if CODE.match(g(1)) else (re.search(r'\b\d\d-\d{3}\b', g(1) + ' ' + g(2)) or [''])[0] if True else ''
    if not isinstance(code, str): code = code if isinstance(code, str) else code.group(0)
    wo = [nm for c, nm in ((6,'WP1-Display'),(7,'RT'),(8,'Web')) if g(c)]
    log.append(dict(ts=cur, code=code, text=g(2), aend=g(3), erl=g(4), thema=g(5), wo=wo, wer='Excel-Changes'))

out = dict(version=1, params=[recs[c] for c in sorted(order)], log=log)
os.makedirs('klartext', exist_ok=True)
json.dump(out, open('klartext/params.json', 'w'), ensure_ascii=False, indent=1)

with open('klartext/fehlende_felder.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f, delimiter=';'); w.writerow(['Gruppe','Code','Bezeichnung','Abschnitt','Optionen','Beispielwert','Einheit','Min','Max'])
    for c in sorted(order):
        r = recs[c]
        if r['options'] or '(' in r['name'] and '=' in r['name']: continue
        if r['section'].startswith(('Betriebsdaten','Soll- und Istwerte')): continue  # Messwerte: kein Min/Max noetig
        w.writerow([' + '.join(GRP[x] for x in r['sheets']), c, r['name'], r['section'], '', (r['werte'][0]['v'] if r['werte'] else ''), '', '', ''])
n_open = sum(1 for _ in open('klartext/fehlende_felder.csv', encoding='utf-8-sig')) - 1
print('Records (verschiedene Codes):', len(recs))
print('Codes je Blatt:', {s: sum(1 for r in recs.values() if s in r['sheets']) for s in CFG})
print('Mit Optionen (eigene Zeile):', sum(1 for r in recs.values() if r['options']))
print('Mit Konflikt:', [(r['code'], r['konflikt']) for r in recs.values() if r['konflikt']])
print('Doppelt im selben Blatt (zusammengefuehrt):', dups)
print('Zeilen mit Text/Wert aber ohne gueltigen Code:', len(skipped))
print('Log-Eintraege:', len(log), '| davon mit Code:', sum(1 for x in log if x['code']))
print('Liste fehlende Felder (nur Einstellungen, ohne Optionen):', n_open)
json.dump(skipped, open('klartext/uebersprungen.json', 'w'), ensure_ascii=False, indent=1)
