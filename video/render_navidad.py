#!/usr/bin/env python3
"""Mensaje de Navidad de Papiro (vertical 1080x1920). Uso: python3 render_navidad.py guion.json salida.mp4 [segundos,de,prueba]"""
import json, math, re, subprocess, sys, wave, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/video'
FUENTES = '/home/claude/enpapel29n/noticias/fuentes'
CREMA, TINTA, TINTA2, VERDE, ORO, GRANATE = (247, 243, 232), (21, 26, 43), (74, 80, 104), (17, 81, 42), (196, 154, 60), (122, 20, 32)
def F(n, t): return ImageFont.truetype(f'{FUENTES}/{n}.otf', t)
f_eyebrow, f_fecha, f_sub = F('Inter-Bold', 30), F('Inter-SemiBold', 34), F('Inter-SemiBold', 46)
f_dato, f_dato2, f_pie, f_67 = F('InterDisplay-Black', 92), F('Inter-SemiBold', 32), F('Inter-Medium', 25), F('InterDisplay-Black', 260)
G = json.load(open(sys.argv[1], encoding='utf-8'))
def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3

# ---- audio ----
SR = 44100
def leer(r):
    w = wave.open(r); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    if w.getnchannels() > 1: x = x.reshape(-1, w.getnchannels()).mean(1)
    return x
pistas, t, clips = [np.zeros(int(SR * G['entrada']))], G['entrada'], []
for c in G['clips']:
    x = leer(f"{BASE}/audio/{c['audio']}")
    clips.append(dict(c, ini=t, fin=t + len(x) / SR)); pistas += [x, np.zeros(int(SR * G['pausa']))]; t += len(x) / SR + G['pausa']
pistas.append(np.zeros(int(SR * G['salida']))); t += G['salida']; TOTAL = t
audio = np.concatenate(pistas); audio = audio / max(1, np.abs(audio).max()) * 0.92 * 32767
wv = wave.open(f'{BASE}/narracion_navidad.wav', 'w'); wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(SR)
wv.writeframes(audio.astype(np.int16).tobytes()); wv.close()
spf = SR // FPS
rms = np.array([np.sqrt(np.mean((audio[i * spf:(i + 1) * spf] / 32767) ** 2)) if i * spf < len(audio) else 0 for i in range(int(TOTAL * FPS) + 2)])
rms = rms / max(np.percentile(rms, 98), 1e-6); rms_s = np.convolve(rms, np.ones(3) / 3, 'same')

# subtítulos por frase y pose por frase
subs = []
for c in clips:
    fr = [f.strip() for f in re.split(r'(?<=[.?!;])\s+', c['texto']) if f.strip()]
    tot = sum(len(f) for f in fr); a = c['ini']; c['frases'] = []
    for f in fr:
        b = a + (c['fin'] - c['ini']) * len(f) / tot; subs.append((a, b, f)); c['frases'].append((a, b, f)); a = b
# agrupar subtítulos cortos de 2 en 2 para que no parpadeen
sub2 = []
i = 0
while i < len(subs):
    a, b, f = subs[i]
    if i + 1 < len(subs) and len(f) + len(subs[i + 1][2]) < 70 and subs[i + 1][0] - b < 0.05 and 'Six' not in f + subs[i + 1][2]:
        b, f = subs[i + 1][1], f + ' ' + subs[i + 1][2]; i += 1
    sub2.append((a, b, f)); i += 1

# ---- recursos ----
fondo = Image.open(f'{BASE}/decorado.png').convert('RGB')
esc = H / fondo.height; fondo = fondo.resize((round(fondo.width * esc), H), Image.LANCZOS)
fondo = fondo.crop(((fondo.width - W) // 2, 0, (fondo.width - W) // 2 + W, H))
FONDO = np.asarray(fondo)
logo = Image.open(f'{BASE}/logo.png').convert('RGBA'); logo = logo.resize((int(logo.width * 78 / logo.height), 78), Image.LANCZOS)
ALTO_P = 600
SPR = {}
for k in ('neutral', 'explica', 'sorpresa', 'piensa', 'adios', 'presenta', 'encoge', 'ojo', 'senala', 'pulgar', 'brazos'):
    fr = {v: Image.open(f'{BASE}/papiro/{k}_{v}.png').convert('RGBA') for v in ('cerrada', 'abierta', 'parpadeo')}
    bbs = [f.getbbox() for f in fr.values()]
    bb = (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs))
    e = ALTO_P / (fr['cerrada'].getbbox()[3] - fr['cerrada'].getbbox()[1])
    SPR[k] = {v: f.crop(bb).resize((int((bb[2] - bb[0]) * e), int((bb[3] - bb[1]) * e)), Image.LANCZOS) for v, f in fr.items()}
sombra = Image.new('RGBA', (360, 60), (0, 0, 0, 0)); ImageDraw.Draw(sombra).ellipse((0, 0, 360, 60), fill=(60, 10, 15, 110))
sombra = sombra.filter(ImageFilter.GaussianBlur(10))
random.seed(7)
NIEVE = [(random.uniform(0, W), random.uniform(0, H), random.uniform(2, 6), random.uniform(25, 70), random.uniform(0, 6)) for _ in range(70)]
PIES_Y, CX = 1405, 540   # Papiro de pie sobre el cojín del sillón

def envolver(dr, s, f, ancho):
    lin, cur = [], ''
    for p in s.split(' '):
        pr = (cur + ' ' + p).strip()
        if dr.textlength(pr, font=f) <= ancho: cur = pr
        else: lin.append(cur); cur = p
    return lin + [cur]
def centrado(dr, x, y, s, f, fill): dr.text((x - dr.textlength(s, font=f) / 2, y), s, font=f, fill=fill)

def fotograma(i):
    t = i / FPS
    # zoom lento hacia el sillón, como la cámara del discurso
    z = 1 + 0.07 * ease(t / TOTAL * 1.1)
    if z > 1.001:
        cw, ch = W / z, H / z; x0, y0 = (W - cw) / 2, (H - ch) * 0.62
        img = Image.fromarray(FONDO).crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.BILINEAR).convert('RGBA')
    else:
        img = Image.fromarray(FONDO).convert('RGBA')
    dr = ImageDraw.Draw(img, 'RGBA')
    # nieve suave
    for (x, y, r, v, ph) in NIEVE:
        yy = (y + v * t) % H; xx = x + 14 * math.sin(t * 0.8 + ph)
        dr.ellipse((xx - r, yy - r, xx + r, yy + r), fill=(255, 255, 255, 120))
    # clip actual
    c = next((c for c in clips if c['ini'] - G['pausa'] <= t < c['fin'] + G['pausa']), clips[-1] if t > clips[-1]['ini'] else clips[0])
    n_fr = max([j for j, (a, b, f) in enumerate(c['frases']) if a <= t] or [0])
    pose = c['pose'][min(n_fr, len(c['pose']) - 1)]
    t_cambio = c['frases'][n_fr][0]
    seis = pose == '67'
    if seis:  # el gesto del meme: manos arriba y abajo, alternando
        pose = 'explica' if int((t - t_cambio) / 0.2) % 2 == 0 else 'presenta'
    r = rms[min(i, len(rms) - 1)]; rs = rms_s[min(i, len(rms) - 1)]
    abierta = r > 0.32 or (rs > 0.25 and i % 4 < 2)
    parp = (t + 0.7) % 3.4 < 0.12 and not abierta
    spr = SPR[pose]['abierta' if abierta else 'parpadeo' if parp else 'cerrada']
    dt = t - t_cambio; salto = -26 * math.sin(math.pi * dt / 0.3) if 0 <= dt < 0.3 else 0
    if seis: salto = -18 * abs(math.sin((t - t_cambio) * math.pi / 0.2))
    entra = ease(t / 0.7); caida = -(1 - entra) * 700  # entra saltando al sillón
    sy = 1 + 0.03 * rs; sx = 1 - 0.01 * rs
    sp = spr.resize((int(spr.width * sx), int(spr.height * sy)), Image.BILINEAR).rotate(1.5 * math.sin(t * 2.1), resample=Image.BICUBIC, expand=True)
    bob = 5 * math.sin(t * 3.0)
    img.alpha_composite(sombra, (CX - 180, PIES_Y - 34))
    img.alpha_composite(sp, (int(CX - sp.width / 2), int(PIES_Y - sp.height + bob + salto + caida)))
    # cabecera tipo rótulo de televisión
    dr.rounded_rectangle((40, 40, W - 40, 190), 26, fill=CREMA + (235,))
    img.alpha_composite(logo, (70, 76))
    x = 70 + logo.width + 30
    dr.line((x - 15, 70, x - 15, 160), fill=ORO, width=3)
    dr.text((x, 72), 'MENSAJE DE NAVIDAD', font=f_eyebrow, fill=GRANATE)
    dr.text((x, 114), 'Papiro · 24 de diciembre de 2026', font=f_fecha, fill=TINTA)
    # dato destacado
    if c.get('dato'):
        a = ease((t - c['ini'] - 0.3) / 0.45) * (1 - ease((t - c['fin'] - 0.1) / 0.3))
        if a > 0.01:
            num, txt = c['dato']; off = (1 - a) * 40
            wcaja = max(dr.textlength(num, font=f_dato), dr.textlength(txt, font=f_dato2)) + 70
            x0 = W - 50 - wcaja; y0 = 240 + off
            dr.rounded_rectangle((x0, y0, W - 50, y0 + 170), 24, fill=CREMA + (int(240 * a),), outline=ORO + (int(255 * a),), width=4)
            dr.text((x0 + 35, y0 + 14), num, font=f_dato, fill=GRANATE + (int(255 * a),))
            dr.text((x0 + 35, y0 + 118), txt, font=f_dato2, fill=TINTA + (int(255 * a),))
    # "6 7" gigante durante el meme
    if seis:
        k = int((t - t_cambio) / 0.2) % 2
        a = min(1, (t - t_cambio) / 0.15)
        centrado(dr, 290, 330 + (0 if k == 0 else 40), '6', f_67, GRANATE + (int(230 * a),))
        centrado(dr, 790, 330 + (40 if k == 0 else 0), '7', f_67, VERDE + (int(230 * a),))
    # subtítulo
    s = next((s for s in sub2 if s[0] <= t < s[1] + 0.15), None)
    if s:
        lin = envolver(dr, s[2], f_sub, W - 200)
        hh = len(lin) * 60 + 44; y0 = 1690 - hh
        dr.rounded_rectangle((60, y0, W - 60, y0 + hh), 26, fill=(255, 255, 255, 238), outline=ORO, width=3)
        for j, l in enumerate(lin): centrado(dr, W / 2, y0 + 20 + j * 60, l, f_sub, TINTA)
    # cierre
    if t > clips[-1]['fin'] + 0.2:
        a = ease((t - clips[-1]['fin'] - 0.2) / 0.6)
        dr.rounded_rectangle((140, 1500, W - 140, 1690), 30, fill=VERDE + (int(240 * a),))
        centrado(dr, W / 2, 1522, '¡Feliz Navidad!', F('InterDisplay-Black', 70), (255, 255, 255, int(255 * a)))
        centrado(dr, W / 2, 1614, 'enpapel.es', f_fecha, (255, 255, 255, int(255 * a)))
    # pie
    dr.rectangle((0, 1740, W, H), fill=CREMA + (235,))
    dr.text((60, 1770), 'Personaje animado con IA · Decorado ilustrativo generado con IA', font=f_pie, fill=TINTA2)
    dr.text((60, 1806), 'Datos: Google Analytics y X de Enpapel, 1 ene–22 dic 2026', font=f_pie, fill=TINTA2)
    return img.convert('RGB')

if __name__ == '__main__':
    salida = sys.argv[2]
    if len(sys.argv) > 3:
        for s in sys.argv[3].split(','): fotograma(int(float(s) * FPS)).save(f'{salida}_{s}.jpg', quality=85)
        print('duración', round(TOTAL, 1), [(c['audio'], round(c['ini'], 1)) for c in clips]); sys.exit()
    ff = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', f'{BASE}/narracion_navidad.wav', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', salida], stdin=subprocess.PIPE)
    for i in range(int(TOTAL * FPS)): ff.stdin.write(fotograma(i).tobytes())
    ff.stdin.close(); ff.wait(); print('ok', salida, round(TOTAL, 1), 's')
