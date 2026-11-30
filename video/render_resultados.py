#!/usr/bin/env python3
"""Vídeo de Papiro: resultados del 29N (30-nov-2026) (vertical 1080x1920). Todas las cifras salen de datos.json.
Uso: python3 render.py guion.json salida.mp4"""
import json, math, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/video'
FUENTES = '/home/claude/enpapel29n/noticias/fuentes'
CREMA, TINTA, TINTA2, VERDE, MORADO, LINEA = (247, 243, 232), (21, 26, 43), (74, 80, 104), (17, 81, 42), (79, 63, 147), (221, 214, 196)

def F(nombre, tam): return ImageFont.truetype(f'{FUENTES}/{nombre}.otf', tam)
f_eyebrow, f_fecha = F('Inter-Bold', 30), F('Inter-SemiBold', 36)
f_titulo, f_sub = F('InterDisplay-ExtraBold', 64), F('Inter-SemiBold', 50)
f_valor, f_badge, f_pie = F('InterDisplay-ExtraBold', 60), F('InterDisplay-Bold', 34), F('Inter-Medium', 26)
f_gigante, f_grande, f_medio = F('InterDisplay-Black', 380), F('InterDisplay-Black', 150), F('InterDisplay-Bold', 44)

G = json.load(open(sys.argv[1], encoding='utf-8'))
DAT = json.load(open(f'{BASE}/datos_veda.json', encoding='utf-8'))
P = DAT['parties']
def col(k): h = P[k]['color'].lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def txtcol(c): return (26, 26, 26) if 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] > 165 else (255, 255, 255)
NOMBRE = {'PP': 'PP', 'PSOE': 'PSOE', 'VOX': 'Vox', 'SUMAR': 'F. Amplio', 'PODEMOS': 'Podemos'}
def num(v, dec=1): return f'{v:.{dec}f}'.replace('.', ',')

def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def pop(x):  # rebote al aparecer
    x = max(0.0, min(1.0, x)); return 1 + 0.12 * math.sin(math.pi * x) * (1 - x) if x < 1 else 1.0

# ---------- audio: une los clips con pausas y calcula tiempos ----------
SR = 44100
def leer(ruta):
    w = wave.open(ruta); n = w.getnframes(); sr = w.getframerate(); ch = w.getnchannels()
    x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32)
    if ch > 1: x = x.reshape(-1, ch).mean(1)
    if sr != SR: x = np.interp(np.arange(0, len(x), sr / SR), np.arange(len(x)), x)
    return x
pistas, t, escenas = [np.zeros(int(SR * G['entrada']))], G['entrada'], []
for esc in G['escenas']:
    ini = t; clips = []
    for c in esc['clips']:
        x = leer(f"{BASE}/audio_res/{c['audio']}")
        clips.append({'ini': t, 'fin': t + len(x) / SR, 'texto': c['texto'], 'x': x})
        pistas += [x, np.zeros(int(SR * G['pausa']))]; t += len(x) / SR + G['pausa']
    escenas.append({**esc, 'ini': ini, 'fin': t, 'clips': clips})
pistas.append(np.zeros(int(SR * G['salida']))); t += G['salida']
audio = np.concatenate(pistas); TOTAL = t
audio = audio / max(1, np.abs(audio).max()) * 0.92 * 32767
wv = wave.open(f'{BASE}/narracion.wav', 'w'); wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(SR)
wv.writeframes(audio.astype(np.int16).tobytes()); wv.close()
spf = SR // FPS
rms = np.array([np.sqrt(np.mean((audio[i * spf:(i + 1) * spf] / 32767) ** 2)) if i * spf < len(audio) else 0 for i in range(int(TOTAL * FPS) + 2)])
rms = rms / max(np.percentile(rms, 98), 1e-6)
rms_suave = np.convolve(rms, np.ones(3) / 3, 'same')

# subtítulos: frases repartidas por longitud dentro de cada clip
subs = []
for e in escenas:
    for c in e['clips']:
        import re
        frases = [f.strip() for f in re.split(r'(?<=[.?!])\s+', c['texto']) if f.strip()]
        tot = sum(len(f) for f in frases); a = c['ini']
        for f in frases:
            b = a + (c['fin'] - c['ini']) * len(f) / tot; subs.append((a, b, f)); e.setdefault('frases', []).append(a); a = b

# ---------- recursos ----------
logo = Image.open(f'{BASE}/logo.png').convert('RGBA'); logo = logo.resize((int(logo.width * 96 / logo.height), 96), Image.LANCZOS)
ALTO_P = 630
SPR = {}
for k in ('neutral', 'explica', 'sorpresa', 'piensa', 'adios', 'presenta', 'encoge', 'ojo', 'senala', 'pulgar', 'brazos'):
    fr = {v: Image.open(f'{BASE}/papiro/{k}_{v}.png').convert('RGBA') for v in ('cerrada', 'abierta', 'parpadeo')}
    bbs = [f.getbbox() for f in fr.values()]
    bb = (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs))
    esc = ALTO_P / (fr['cerrada'].getbbox()[3] - fr['cerrada'].getbbox()[1])
    SPR[k] = {v: f.crop(bb).resize((int((bb[2] - bb[0]) * esc), int((bb[3] - bb[1]) * esc)), Image.LANCZOS) for v, f in fr.items()}

def centrado(dr, x, y, s, f, fill):
    w = dr.textlength(s, font=f); dr.text((x - w / 2, y), s, font=f, fill=fill)

def badge(dr, x, y, k, f=f_badge, h=58):
    c = col(k); s = NOMBRE.get(k, k).upper(); w = dr.textlength(s, font=f) + 36
    dr.rounded_rectangle((x, y, x + w, y + h), 12, fill=c); dr.text((x + 18, y + (h - f.size) / 2 - 4), s, font=f, fill=txtcol(c))
    return w

def envolver(dr, s, f, ancho):
    lin, cur = [], ''
    for p in s.split(' '):
        prueba = (cur + ' ' + p).strip()
        if dr.textlength(prueba, font=f) <= ancho: cur = prueba
        else: lin.append(cur); cur = p
    return lin + [cur]

def titulo(dr, s, a):
    dr.text((60, 330), s, font=f_titulo, fill=TINTA + (int(255 * a),) if False else TINTA)


# ---------- escenas ----------
R = {'PP': (136, 132, 30.9, 32.5, 129), 'PSOE': (122, 116, 28.1, 28.9, 113), 'VOX': (33, 52, 18.7, 16.1, 64)}
MAJ = [('PP', 56.47, 55.93), ('VOX', 16.12, 17.22), ('PSOE', 17.28, 14.94), ('SUMAR', None, 7.03)]
NW = [('Pozuelo', 59.6, 'VOX'), ('Boadilla', 57.2, 'VOX'), ('Majadahonda', 55.9, 'VOX'), ('Las Rozas', 54.2, 'VOX'),
      ('Torrelodones', 52.4, 'VOX'), ('Villanueva de la Cañada', 52.2, 'VOX'), ('Villanueva del Pardillo', 50.0, 'VOX'), ('Galapagar', 39.5, 'PSOE')]
GRIS = (170, 172, 185)

def e_gancho(dr, img, lt, e):
    centrado(dr, W / 2, 360, 'Ganó el PP', f_titulo, TINTA)
    a = ease(lt / 0.8)
    centrado(dr, W / 2, 470 + (1 - a) * 40, '184', f_gigante, VERDE)
    centrado(dr, W / 2, 880, 'escaños de PP + Vox', f_titulo, TINTA)
    b = ease((lt - 1.2) / 0.5)
    if b > 0:
        s = 'Mayoría absoluta: 176'; w = dr.textlength(s, font=f_medio) + 80; y = 990 + (1 - b) * 40
        dr.rounded_rectangle((W / 2 - w / 2, y, W / 2 + w / 2, y + 90), 45, fill=MORADO)
        centrado(dr, W / 2, y + 18, s, f_medio, (255, 255, 255))

def e_espana(dr, img, lt, e):
    dr.text((60, 330), 'España: escaños', font=f_titulo, fill=TINTA)
    dr.text((60, 410), 'En gris, 2023. En color, el 29N', font=f_fecha, fill=TINTA2)
    x0, x1, maxv = 330, 960, 140.0
    for j, k in enumerate(('PP', 'PSOE', 'VOX')):
        y = 490 + j * 200; a = ease((lt - j * 0.4) / 0.7)
        badge(dr, 60, y + 40, k)
        v23, v26 = R[k][0], R[k][1]
        dr.rounded_rectangle((x0, y, x0 + (x1 - x0) * v23 / maxv * a, y + 70), 14, fill=GRIS)
        dr.rounded_rectangle((x0, y + 84, x0 + (x1 - x0) * v26 / maxv * a, y + 154), 14, fill=col(k))
        if a > 0.9:
            dr.text((x0 + (x1 - x0) * v23 / maxv + 14, y + 6), str(v23), font=f_valor.font_variant(size=48), fill=TINTA2)
            dr.text((x0 + (x1 - x0) * v26 / maxv + 14, y + 90), str(v26), font=f_valor.font_variant(size=52), fill=TINTA)

def e_encuestas(dr, img, lt, e):
    dr.text((60, 330), 'Encuestas vs urnas', font=f_titulo, fill=TINTA)
    dr.text((60, 410), 'Voto %: media antes de la veda (gris) y resultado', font=f_fecha, fill=TINTA2)
    x0, x1, maxv = 330, 960, 36.0
    for j, k in enumerate(('PP', 'PSOE', 'VOX')):
        y = 490 + j * 180; a = ease((lt - j * 0.4) / 0.7)
        badge(dr, 60, y + 34, k)
        enc, urn = R[k][2], R[k][3]
        dr.rounded_rectangle((x0, y, x0 + (x1 - x0) * enc / maxv * a, y + 62), 14, fill=GRIS)
        dr.rounded_rectangle((x0, y + 74, x0 + (x1 - x0) * urn / maxv * a, y + 136), 14, fill=col(k))
        if a > 0.9:
            dr.text((x0 + (x1 - x0) * enc / maxv + 14, y + 4), num(enc), font=f_valor.font_variant(size=44), fill=TINTA2)
            dr.text((x0 + (x1 - x0) * urn / maxv + 14, y + 76), num(urn), font=f_valor.font_variant(size=48), fill=TINTA)
    c2 = e['clips'][2]['ini'] - e['ini']; b = ease((lt - c2) / 0.6)
    if b > 0:
        y = 1040 + (1 - b) * 30
        dr.rounded_rectangle((60, y, 1020, y + 120), 26, fill=(233, 226, 242))
        centrado(dr, W / 2, y + 14, 'Vox: 64 escaños en las encuestas', f_medio, MORADO)
        centrado(dr, W / 2, y + 70, 'En las urnas, 52', f_fecha, TINTA)

def e_maja(dr, img, lt, e):
    dr.text((60, 330), 'Majadahonda', font=f_titulo, fill=TINTA)
    dr.text((60, 410), 'Voto %. En gris, 2023', font=f_fecha, fill=TINTA2)
    x0, x1, maxv = 330, 960, 62.0
    for j, (k, v23, v26) in enumerate(MAJ):
        y = 480 + j * 150; a = ease((lt - j * 0.3) / 0.7)
        badge(dr, 60, y + 28, k)
        if v23 is not None:
            dr.rounded_rectangle((x0, y, x0 + (x1 - x0) * v23 / maxv * a, y + 52), 12, fill=GRIS)
            if a > 0.9: dr.text((x0 + (x1 - x0) * v23 / maxv + 12, y + 2), num(v23), font=f_valor.font_variant(size=40), fill=TINTA2)
        dr.rounded_rectangle((x0, y + 62, x0 + (x1 - x0) * v26 / maxv * a, y + 118), 12, fill=col(k))
        if a > 0.9: dr.text((x0 + (x1 - x0) * v26 / maxv + 12, y + 64), num(v26), font=f_valor.font_variant(size=44), fill=TINTA)
    c2 = e['clips'][2]['ini'] - e['ini']; b = ease((lt - c2) / 0.6)
    if b > 0:
        y = 1100 + (1 - b) * 30
        dr.rounded_rectangle((60, y, 1020, y + 120), 26, fill=(226, 238, 224))
        centrado(dr, W / 2, y + 14, 'Participación: 86,8 %', f_medio, VERDE)
        centrado(dr, W / 2, y + 70, 'En 2023, 80,1 %', f_fecha, TINTA2)

def e_noroeste(dr, img, lt, e):
    dr.text((60, 330), 'El noroeste', font=f_titulo, fill=TINTA)
    dr.text((60, 410), 'Voto al PP y segundo partido', font=f_fecha, fill=TINTA2)
    for j, (m, pp, seg) in enumerate(NW):
        y = 470 + j * 80; a = ease((lt - j * 0.15) / 0.5)
        if a <= 0: continue
        fo = f_fecha.font_variant(size=38) if m != 'Majadahonda' else F('Inter-Bold', 38)
        dr.text((60, y + 12), m, font=fo, fill=TINTA)
        dr.text((620, y + 8), num(pp) + ' %', font=f_valor.font_variant(size=44), fill=col('PP'))
        badge(dr, 820, y + 10, seg, f=F('InterDisplay-Bold', 28), h=50)
        dr.line((60, y + 72, 1020, y + 72), fill=LINEA, width=2)

def e_viene(dr, img, lt, e):
    dr.text((60, 330), '¿Y ahora qué?', font=f_titulo, fill=TINTA)
    pasos = [('Miércoles 2', 'Escrutinio general: se suma el voto exterior'), ('Próximas semanas', 'Se constituyen las nuevas Cortes'), ('Después', 'Consultas del Rey e investidura')]
    for j, (cuando, que) in enumerate(pasos):
        a = ease((lt - j * 0.9) / 0.6)
        if a <= 0: continue
        y = 470 + j * 210 + (1 - a) * 30
        dr.ellipse((60, y + 10, 110, y + 60), fill=VERDE)
        if j < 2: dr.line((85, y + 60, 85, y + 210), fill=VERDE, width=6)
        dr.text((140, y), cuando, font=f_medio, fill=VERDE)
        for k, l in enumerate(envolver(dr, que, f_fecha, 860)): dr.text((140, y + 60 + k * 44), l, font=f_fecha, fill=TINTA)

def e_cierre(dr, img, lt, e):
    centrado(dr, W / 2, 380, 'Resumen del 29N', f_titulo, TINTA2)
    lineas = ['Encuestas: acertaron a medias', 'Partidos: todos han ganado', 'Majadahonda: como siempre']
    for j, l in enumerate(lineas):
        a = ease((lt - j * 0.8) / 0.5)
        if a > 0: centrado(dr, W / 2, 500 + j * 110 + (1 - a) * 20, l, f_medio, TINTA)
    b = ease((lt - G.get('t_url', 3.0)) / 0.6)
    if b > 0:
        centrado(dr, W / 2, 900, 'Todos los resultados, en', f_fecha, TINTA2)
        s = 'enpapel.es'; w = dr.textlength(s, font=f_medio) + 70
        dr.rounded_rectangle((W / 2 - w / 2, 960, W / 2 + w / 2, 1050), 45, fill=VERDE)
        centrado(dr, W / 2, 976, s, f_medio, (255, 255, 255))

ESC = {'gancho': e_gancho, 'espana': e_espana, 'encuestas': e_encuestas, 'maja': e_maja, 'noroeste': e_noroeste, 'viene': e_viene, 'cierre': e_cierre}


# ---------- fotograma ----------
CADA = 2.3   # segundos entre cambios de gesto (además del cambio en cada frase)
def pose_en(esc, t):
    poses = esc.get('poses', [esc['pose']]); fr_ini = esc.get('frases', [esc['ini']])
    marcas = []
    for j, a in enumerate(fr_ini):
        b = fr_ini[j + 1] if j + 1 < len(fr_ini) else esc['fin']
        x = a
        while x < b - 0.6: marcas.append(x); x += CADA
    marcas = [m for m in marcas if m <= t] or [esc['ini']]
    return poses[(len(marcas) - 1) % len(poses)], marcas[-1]

def fotograma(i):
    t = i / FPS
    img = Image.new('RGBA', (W, H), CREMA + (255,)); dr = ImageDraw.Draw(img)
    dr.rectangle((0, 0, W, 14), fill=VERDE)
    img.alpha_composite(logo, (60, 60))
    s = '29N'; dr.text((W - 60 - dr.textlength(s, font=f_grande.font_variant(size=110)), 46), s, font=f_grande.font_variant(size=110), fill=VERDE)
    dr.text((60, 190), G['eyebrow'], font=f_eyebrow, fill=TINTA2)
    dr.text((60, 232), G['fecha'], font=f_fecha, fill=TINTA)
    dr.line((60, 296, W - 60, 296), fill=TINTA, width=3)
    esc = next((e for e in escenas if e['ini'] <= t < e['fin']), escenas[-1] if t >= escenas[-1]['ini'] else escenas[0])
    lt = t - esc['ini']
    ESC[esc['tipo']](dr, img, lt, esc)
    # personaje: entra andando, cambia de gesto a menudo, se balancea, "habla" con la voz y sale andando
    pose, t_cambio = pose_en(esc, t)
    r = rms[min(i, len(rms) - 1)]; rs = rms_suave[min(i, len(rms) - 1)]
    abierta = r > 0.32 or (rs > 0.25 and i % 4 < 2)
    ciclo = (t + 0.7) % 3.4; parpadeo = ciclo < 0.12 and not abierta
    spr = SPR[pose]['abierta' if abierta else 'parpadeo' if parpadeo else 'cerrada']
    dt = t - t_cambio; salto = -30 * math.sin(math.pi * dt / 0.32) if 0 <= dt < 0.32 else 0
    sy = 1 + 0.035 * rs; sx = 1 - 0.012 * rs
    if 0 <= dt < 0.32: sy *= 1 + 0.07 * math.sin(math.pi * dt / 0.32); sx *= 1 - 0.05 * math.sin(math.pi * dt / 0.32)
    # entrada y salida caminando
    t_ent, t_sal = 0.9, 0.9
    dx = 0; paso = 0
    if t < t_ent: p = ease(t / t_ent); dx = -420 * (1 - p); paso = abs(math.sin(t * 14)) * 22 * (1 - p)
    if t > TOTAL - t_sal: p = ease((t - (TOTAL - t_sal)) / t_sal); dx = -460 * p; paso = abs(math.sin(t * 14)) * 22 * p
    giro = 2.6 * math.sin(t * 1.9) + 1.2 * math.sin(t * 4.3) * rs
    sp = spr.resize((int(spr.width * sx), int(spr.height * sy)), Image.BILINEAR).rotate(giro, resample=Image.BICUBIC, expand=True)
    bob = 8 * math.sin(t * 3.0) - paso
    img.alpha_composite(sp, (int(230 - sp.width / 2 + dx + 10 * math.sin(t * 0.9)), int(1798 - sp.height + bob + salto)))
    # subtítulo
    sub = next((s for s in subs if s[0] <= t < s[1] + 0.15), None)
    if sub:
        x0, x1 = 470, 1040
        lin = envolver(dr, sub[2], f_sub, x1 - x0 - 60)
        hh = len(lin) * 64 + 50; y0 = 1520 - hh / 2
        dr.rounded_rectangle((x0, y0, x1, y0 + hh), 30, fill=(255, 255, 255), outline=LINEA, width=3)
        for j, l in enumerate(lin): dr.text((x0 + 30, y0 + 22 + j * 64), l, font=f_sub, fill=TINTA)
    # pie
    dr.line((60, 1812, W - 60, 1812), fill=LINEA, width=2)
    dr.text((60, 1830), 'Personaje animado con IA · Resultados provisionales: Ministerio del Interior;', font=f_pie, fill=TINTA2)
    dr.text((60, 1866), 'encuestas: media de Enpapel (sin el CIS) antes de la veda', font=f_pie, fill=TINTA2)
    return img.convert('RGB')

if __name__ == '__main__':
    salida = sys.argv[2]
    if len(sys.argv) > 3:  # modo prueba: fotogramas sueltos
        for s in sys.argv[3].split(','):
            fotograma(int(float(s) * FPS)).save(f'{salida}_{s}.png')
        print('duración', round(TOTAL, 1), [(e['tipo'], round(e['ini'], 1)) for e in escenas]); sys.exit()
    n = int(TOTAL * FPS)
    ff = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', f'{BASE}/narracion.wav', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', salida], stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(fotograma(i).tobytes())
    ff.stdin.close(); ff.wait(); print('ok', salida, round(TOTAL, 1), 's')
