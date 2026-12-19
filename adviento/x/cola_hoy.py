"""Deja en noticias/cola el post de X del Calendario de Adviento del día (1-24 dic 2026, hora de Madrid).
No hace nada si hoy no toca o si el post de hoy ya salió. Lo lanza la Action 'Adviento en X' cada mañana."""
import json, os, sys, datetime
from zoneinfo import ZoneInfo
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
hoy = datetime.datetime.now(ZoneInfo('Europe/Madrid')).date()
forzar = os.environ.get('ADVIENTO_DIA')
dia = int(forzar) if forzar else (hoy.day if (hoy.year, hoy.month) == (2026, 12) else 0)
posts = json.load(open(os.path.join(RAIZ, 'adviento', 'x', 'posts.json'), encoding='utf-8'))
if str(dia) not in posts:
    print(f'Hoy ({hoy}) no toca post de Adviento'); sys.exit(0)
clave = f'2026-12-{dia:02d}-adviento-x'
_res = os.path.join(RAIZ, 'noticias', 'publicadas', f'{clave}-x.json')
if os.path.exists(_res) and json.load(open(_res, encoding='utf-8')).get('x_enlace'):
    print(f'El post del día {dia} ya se publicó'); sys.exit(0)
n = dict(fecha=clave, solo_x=True, x_forzar=True, enlace='https://enpapel.es/calendario-adviento-majadahonda/',
         x_texto=posts[str(dia)], imagen=f'adviento/x/dia-{dia:02d}.jpg',
         imagen_alt=f'Calendario de Adviento de Majadahonda, puerta del día {dia}',
         x_etiquetas=['#Majadahonda', '#Navidad'], x_campana='adviento')
os.makedirs(os.path.join(RAIZ, 'noticias', 'cola'), exist_ok=True)
json.dump(n, open(os.path.join(RAIZ, 'noticias', 'cola', f'{clave}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'Post del día {dia} preparado')
with open(os.environ.get('GITHUB_OUTPUT', os.devnull), 'a') as f:
    f.write('hay=1\n')
