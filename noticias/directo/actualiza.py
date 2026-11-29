"""python3 actualiza.py datos.json HH:MM "titulo" "texto" -> actualiza estado.json con cuadro y tabla de resultados."""
import json, sys, os
D = os.path.dirname(os.path.abspath(__file__))
dat = json.load(open(sys.argv[1])); hora, tit, txt = sys.argv[2:5]
e = json.load(open(os.path.join(D, 'estado.json')))
c = lambda x: f'{x:.1f}'.replace('.', ',') if x is not None else '—'
NOM = {'ROZAS DE MADRID (LAS)': 'Las Rozas', 'POZUELO DE ALARCÓN': 'Pozuelo de Alarcón', 'BOADILLA DEL MONTE': 'Boadilla del Monte',
       'VILLANUEVA DE LA CAÑADA': 'Villanueva de la Cañada', 'VILLANUEVA DEL PARDILLO': 'Villanueva del Pardillo', 'MAJADAHONDA': 'Majadahonda',
       'TORRELODONES': 'Torrelodones', 'GALAPAGAR': 'Galapagar'}
S = {'VOX': 'Vox', 'EH BILDU': 'EH Bildu', 'EAJ-PNV': 'PNV', 'FA': 'Frente Amplio', 'JxCat': 'Junts', 'ADELANTE ANDALUCÍA': 'Adelante Andalucía', 'COMPROMIS-EUPV-PODEM-ERPV': 'Compromís', 'PODEMOS': 'Podemos'}
sn = lambda s: S.get(s, s)
esp = dat['esp']; ps = {p[0]: p for p in esp['ps']}
ppvox = ps.get('PP', [0, 0, 0])[2] + ps.get('VOX', [0, 0, 0])[2]
cu = [["España: escrutado", f"{c(esp['esc'])} % de las mesas"],
      ["España: votos", ' · '.join(f"{sn(p[0])} {c(p[1])} %" for p in esp['ps'][:4])],
      ["España: escaños", ' · '.join(f"{sn(p[0])} {p[2]}" for p in esp['ps'] if p[2])],
      ["PP + Vox", f"{ppvox} escaños (mayoría absoluta: 176)"]]
maj = next(m for m in dat['nw'] if m['n'] == 'MAJADAHONDA')
if maj['esc']:
    cu += [["Majadahonda: escrutado", f"{c(maj['esc'])} %"],
           ["Majadahonda: votos", ' · '.join(f"{sn(p[0])} {c(p[1])} % ({'en 2023: ' + c(p[3]) + ' %' if p[3] is not None else 'nuevo'})" for p in maj['ps'][:4])],
           ["Majadahonda: participación", f"{c(maj['part'])} % (en 2023: 80,1 %)"]]
else:
    cu += [["Majadahonda", "Aún sin mesas escrutadas"]]
e['cuadro'] = cu; e['cuadro_titulo'] = 'Los datos clave'
e['cuadro_pie'] = 'Fuente: Ministerio del Interior. Resultados provisionales del Congreso; no incluyen el voto exterior, que se suma en el escrutinio general.'
rows = []
for m in dat['nw']:
    nm = NOM.get(m['n'], m['n']); nm = f'<strong>{nm}</strong>' if nm == 'Majadahonda' else nm
    if not m['esc']:
        rows.append([nm, '0 %', '—', '—', '—', '—', '—']); continue
    d = {p[0]: p[1] for p in m['ps']}
    rows.append([nm, c(m['esc']) + ' %', sn(m['ps'][0][0]), c(d.get('PP')), c(d.get('PSOE')), c(d.get('VOX')), c(d.get('FA'))])
e['noroeste_cab'] = ['Municipio', 'Escrutado', 'Más votado', 'PP %', 'PSOE %', 'Vox %', 'FA %']
e['noroeste'] = rows
e['actualizado'] = hora
e['entradas'].append({'hora': hora, 'titulo': tit, 'texto': txt})
json.dump(e, open(os.path.join(D, 'estado.json'), 'w'), ensure_ascii=False, indent=1)
print('ok', ppvox)
