"""Directo 29N. Uso: python3 directo.py [draft|publish|update] > cola.json
estado.json: {"post_id":..., "cuadro":[[etiqueta, valor],...], "noroeste":[[municipio, part, primero, ...]] , "entradas":[{"hora":"08:30","titulo":"..","texto":"<p>..</p>"}]}"""
import json, sys, html
sys.path.insert(0, '/home/claude/enpapel29n/noticias')
from preparar import bloque_p, bloque_h2, CIERRE
import os
E = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'estado.json')))
modo = sys.argv[1]
OFI = 'https://resultados.29neleccionesgenerales.es/'
def tabla(cab, filas, pie=''):
    th = ''.join(f'<th>{c}</th>' for c in cab)
    tr = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in f) + '</tr>' for f in filas)
    cap = f'<figcaption class="wp-element-caption">{pie}</figcaption>' if pie else ''
    return ('<!-- wp:table {"className":"is-style-stripes"} -->\n<figure class="wp-block-table is-style-stripes"><table>'
            f'<thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>{cap}</figure>\n<!-- /wp:table -->')
out = []
out.append('<!-- wp:paragraph {"style":{"color":{"background":"#11512a","text":"#ffffff"},"spacing":{"padding":{"top":"10px","bottom":"10px","left":"16px","right":"16px"}}}} -->\n'
           f'<p class="has-text-color has-background" style="color:#ffffff;background-color:#11512a;padding:10px 16px">{('✅ <strong>DIRECTO FINALIZADO</strong> · Última actualización: ' + E['actualizado'] + '. Resultados provisionales del Ministerio del Interior.') if E.get('cerrado') else ('🔴 <strong>EN DIRECTO</strong> · Última actualización: ' + E['actualizado'] + '. Esta página se actualiza a lo largo de la jornada; recárguela para ver lo último.')}</p>\n<!-- /wp:paragraph -->')
if E.get('cuadro'):
    out.append(bloque_h2(E.get('cuadro_titulo', 'Los datos clave')))
    out.append(tabla(['', 'Dato'], E['cuadro'], E.get('cuadro_pie', 'Fuente: Ministerio del Interior.')))
if E.get('noroeste'):
    out.append(bloque_h2('El noroeste'))
    out.append(tabla(E['noroeste_cab'], E['noroeste'], 'Fuente: Ministerio del Interior.'))
out.append(bloque_h2('Minuto a minuto'))
for e in reversed(E['entradas']):
    out.append(bloque_p(f'<strong>{e["hora"]} · {e["titulo"]}</strong>'))
    out.append(e['texto'] if e['texto'].startswith('<!--') else bloque_p(e['texto']))
out.append(bloque_p(f'<em>Datos oficiales: <a href="{OFI}" target="_blank" rel="noopener">web de resultados del Ministerio del Interior</a>. Los resultados de la noche son provisionales; los definitivos llegan con el escrutinio general, a partir del miércoles, que incluye el voto de los residentes en el extranjero.</em>'))
out.append(bloque_p(CIERRE))
c = '\n\n'.join(out)
if modo == 'draft':
    n = {'fecha': '2026-11-29-directo-29n', 'estado': 'draft', 'titulo': E['titulo'], 'slug': 'directo-elecciones-29n-majadahonda-resultados',
         'extracto': E['extracto'], 'contenido': c, 'categorias': [7041, 45, 50, 58], 'autor': 4,
         'etiquetas': ['29N', 'elecciones generales', 'Majadahonda', 'resultados', 'directo', 'noroeste'],
         'imagen': E['imagen'], 'imagen_nombre': 'directo-elecciones-29n.jpg', 'imagen_alt': E['imagen_alt'], 'imagen_pie': E.get('imagen_pie', ''),
         'seo': {'frase_clave': 'elecciones Majadahonda', 'titulo': 'Elecciones 29N en Majadahonda: resultados en directo',
                 'descripcion': 'Sigue en directo la jornada electoral del 29N en Majadahonda y el noroeste: participación, resultados y escaños.',
                 'social_titulo': E['titulo'], 'social_descripcion': E['extracto'], 'categoria_principal': 45}}
else:
    n = {'fecha': f'2026-11-29-directo-{E["actualizado"].replace(":","")}', 'corregir_id': E['post_id'], 'contenido': c,
         'titulo': E['titulo'], 'extracto': E['extracto']}
    if modo == 'publish': n['estado'] = 'publish'; n['slug'] = 'directo-elecciones-29n-majadahonda-resultados'
    if E.get('imagen_nueva'): n.update({'imagen': E['imagen_nueva'], 'imagen_alt': E['imagen_nueva_alt'], 'imagen_pie': E.get('imagen_nueva_pie', '')})
print(json.dumps(n, ensure_ascii=False))
