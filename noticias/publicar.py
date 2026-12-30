#!/usr/bin/env python3
"""Publica en Enpapel (WordPress) las noticias que hay en noticias/cola/*.json.

Lo ejecuta GitHub Actions (.github/workflows/publicar-noticia.yml) con estos secretos:
  WP_USER          usuario de WordPress que creó la contraseña de aplicación
  WP_APP_PASSWORD  contraseña de aplicación de WordPress (no la contraseña normal)

Formato de cada fichero de la cola (JSON):
{
  "fecha": "2026-10-11",
  "estado": "publish" | "draft",
  "titulo": "...", "slug": "encuesta-...-29n", "extracto": "...",
  "contenido": "<!-- wp:heading --> ... (HTML en bloques de WordPress)",
  "categorias": [7041, 58], "autor": 4,
  "etiquetas": ["elecciones", "29N", "40dB", ...],
  "imagen": "noticias/imagenes/2026-10-11.png", "imagen_nombre": "encuesta-...png", "imagen_alt": "...",
  "seo": {"frase_clave": "...", "titulo": "...", "descripcion": "...",
          "social_titulo": "...", "social_descripcion": "...", "categoria_principal": 7041}
}
Resultado: noticias/publicadas/<fecha>.json con el enlace, y el fichero sale de la cola.
"""
import base64, glob, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WP = os.environ.get('WP_URL', 'https://enpapel.es').rstrip('/')
USER = os.environ.get('WP_USER', '')
PWD = re.sub(r'\s+', '', os.environ.get('WP_APP_PASSWORD', '')).strip('"\'')
UA = 'Mozilla/5.0 (compatible; EnPapel29N-publicador/1.0; +https://songorka.github.io/EnPapel29N/)'


def api(metodo, ruta, datos=None, crudo=None, cabeceras=None, intentos=3):
    url = WP + '/wp-json/wp/v2/' + ruta.lstrip('/')
    h = {'Authorization': 'Basic ' + base64.b64encode(f'{USER}:{PWD}'.encode()).decode(),
         'User-Agent': UA, 'Accept': 'application/json'}
    cuerpo = None
    if datos is not None:
        cuerpo = json.dumps(datos).encode(); h['Content-Type'] = 'application/json'
    if crudo is not None:
        cuerpo = crudo
    h.update(cabeceras or {})
    for i in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, cuerpo, h, method=metodo), timeout=300) as r:
                return json.loads(r.read().decode() or 'null')
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors='replace')[:500]
            if e.code >= 500 and i < intentos - 1:
                time.sleep(5 * (i + 1)); continue
            pista = ''
            if e.code == 401:
                pista = (f' | Pista: la contraseña recibida tiene {len(PWD)} caracteres (deben ser 24, solo letras y números)'
                         f'{" y contiene caracteres raros" if not PWD.isalnum() else ""}.')
            raise SystemExit(f'ERROR {e.code} en {metodo} {ruta}: {txt}{pista}')
        except urllib.error.URLError as e:
            if i < intentos - 1:
                time.sleep(5 * (i + 1)); continue
            raise SystemExit(f'ERROR de conexión en {metodo} {ruta}: {e}')


def etiqueta_id(nombre):
    r = api('GET', 'tags?per_page=100&search=' + urllib.parse.quote(nombre))
    for t in r:
        if t['name'].strip().lower() == nombre.strip().lower():
            return t['id']
    try:
        return api('POST', 'tags', {'name': nombre})['id']
    except SystemExit as e:
        # Con palabras muy repetidas ("Majadahonda") la búsqueda trae 100 etiquetas que la contienen y la
        # exacta no sale: WordPress responde "term_exists" con su id. Se usa esa en vez de fallar.
        m = re.search(r'"term_id":\s*(\d+)', str(e.code))
        if 'term_exists' in str(e.code) and m:
            return int(m.group(1))
        raise


def categoria_id(c):
    """Las categorías pueden ir por id (45) o por nombre ("Agenda"); si el nombre no existe, se crea."""
    if not isinstance(c, str):
        return c
    import html
    for t in api('GET', 'categories?per_page=100&search=' + urllib.parse.quote(c)):
        if html.unescape(t['name']).strip().lower() == c.strip().lower():
            return t['id']
    try:
        return api('POST', 'categories', {'name': c})['id']
    except SystemExit as e:
        m = re.search(r'"term_id":\s*(\d+)', str(e.code))
        if 'term_exists' in str(e.code) and m:
            return int(m.group(1))
        raise


def subir_imagen(n):
    ruta = os.path.join(RAIZ, n['imagen'])
    nombre = n.get('imagen_nombre') or os.path.basename(ruta)
    tipo = 'image/jpeg' if nombre.lower().endswith(('.jpg', '.jpeg')) else 'image/png'
    with open(ruta, 'rb') as f:
        m = api('POST', 'media', crudo=f.read(), cabeceras={
            'Content-Type': tipo, 'Content-Disposition': f'attachment; filename="{nombre}"'})
    datos = {'alt_text': n.get('imagen_alt', ''), 'title': n.get('imagen_titulo') or n.get('titulo', '')}
    if n.get('imagen_pie'):
        datos['caption'] = n['imagen_pie']
    if n.get('corregir_id'):
        datos['post'] = n['corregir_id']
    api('POST', f'media/{m["id"]}', datos)
    return m['id']


def meta_seo(n):
    s = n.get('seo') or {}
    m = {
        '_yoast_wpseo_focuskw': s.get('frase_clave', ''),
        '_yoast_wpseo_title': (s['titulo'] + ' %%sep%% %%sitename%%') if s.get('titulo') else '',
        '_yoast_wpseo_metadesc': s.get('descripcion', ''),
        '_yoast_wpseo_opengraph-title': s.get('social_titulo', ''),
        '_yoast_wpseo_opengraph-description': s.get('social_descripcion', ''),
        '_yoast_wpseo_twitter-title': s.get('social_titulo', ''),
        '_yoast_wpseo_twitter-description': s.get('social_descripcion', ''),
        '_yoast_wpseo_schema_article_type': 'NewsArticle',
        '_yoast_wpseo_primary_category': str(s.get('categoria_principal', n['categorias'][0])),
    }
    return {k: v for k, v in m.items() if v}


# ---------- Control de repetidos (noticias y posts de X) ----------
# El bot de tendencias y las publicaciones a mano pasan por aquí, así que el control vale para los dos.
_VACIAS = set('para pero como este esta estos estas desde hasta sobre entre tras ante bajo cada todo toda todos todas '
              'otro otra otros otras sus del los las una unos unas que con por sin hay mas más muy ser son era fue han '
              'nueva nuevo nuevas nuevos primera primer madrid comunidad'.split())


def _slug(url):
    return [x for x in urllib.parse.urlparse(url or '').path.split('/') if x][-1:] or ['']


def ya_en_x(enlace):
    """Devuelve el post de X ya publicado para esa noticia (misma dirección, aunque cambie la sección), o None."""
    s = _slug(enlace)[0]
    if not s:
        return None
    for f in glob.glob(os.path.join(RAIZ, 'noticias', 'publicadas', '*.json')):
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        if isinstance(d, dict) and d.get('x_enlace') and _slug(d.get('enlace'))[0] == s:
            return d['x_enlace']
    return None


def _palabras(t):
    t = re.sub(r'<[^>]+>', ' ', t or '').lower()
    t = t.translate(str.maketrans('áéíóúüñ', 'aeiouun'))
    return {w for w in re.findall(r'[a-z0-9]+', t) if len(w) > 3 and w not in _VACIAS}


def parecido(a, b):
    """0..1: cuántas palabras con contenido comparten dos titulares (sobre el más corto)."""
    A, B = _palabras(a), _palabras(b)
    if len(A) < 3 or len(B) < 3:
        return 0.0
    na, nb = set(re.findall(r'\d+', a or '')), set(re.findall(r'\d+', b or ''))
    if na and nb and na != nb:  # series con cifras o fechas distintas (encuestas, agenda semanal...): no son repetidas
        return 0.0
    comunes = A & B
    return len(comunes) / min(len(A), len(B)) if len(comunes) >= 4 else 0.0


def noticia_parecida(titulo, dias=21, umbral=0.6):
    """Busca en WordPress (publicadas, borradores y programadas de las últimas semanas) un titular muy parecido."""
    desde = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(time.time() - dias * 86400))
    mejor = None
    for pag in (1, 2, 3):
        try:
            lote = api('GET', f'posts?status=publish,draft,future,pending&per_page=100&page={pag}&after={desde}'
                              '&context=edit&_fields=id,title,link,status', intentos=1)
        except BaseException:
            break
        for p in lote or []:
            t = (p.get('title') or {}).get('raw') or ''
            r = parecido(titulo, t)
            if r >= umbral and (not mejor or r > mejor['parecido']):
                mejor = {'id': p['id'], 'titulo': t, 'enlace': p.get('link'), 'estado': p.get('status'), 'parecido': round(r, 2)}
        if not lote or len(lote) < 100:
            break
    return mejor


def a_x(texto_base, enlace, imagen_rel, alt, video_rel=None, etiquetas=('#29N', '#Encuestas'), campana='29n', forzar=False):
    """Publica en X si están los secretos. Nunca hace fallar la publicación en WordPress.
    No repite: si esa noticia ya tiene post en X, no publica otro (salvo forzar=True)."""
    previo = None if forzar else ya_en_x(enlace)
    if previo:
        print(f'X: esta noticia ya estaba en X ({previo}); no se repite.')
        return {'x_enlace': previo, 'x_duplicado': True}  # el bot lo da por hecho y no reintenta
    sys.path.insert(0, os.path.join(RAIZ, 'noticias'))
    import x_publicar as X
    if not X.configurado():
        return {'x': 'sin configurar'}
    try:
        texto = X.texto_post(texto_base, enlace, etiquetas, campana)
        r = X.publicar_en_x(texto, os.path.join(RAIZ, imagen_rel) if imagen_rel else None, alt,
                            os.path.join(RAIZ, video_rel) if video_rel else None)
        return {'x_enlace': r['enlace'], 'x_con_imagen': r['con_imagen'], 'x_con_video': r.get('con_video')}
    except Exception as e:
        return {'x_error': str(e)[:500]}


def publicar(ruta):
    n = json.load(open(ruta, encoding='utf-8'))
    fecha = n['fecha']; estado = n.get('estado', 'publish')
    if n.get('categorias'):
        n['categorias'] = [categoria_id(c) for c in n['categorias']]
    if isinstance((n.get('seo') or {}).get('categoria_principal'), str):
        n['seo']['categoria_principal'] = categoria_id(n['seo']['categoria_principal'])
    if n.get('papelera_id'):  # mandar una entrada a la papelera de WordPress (se puede recuperar desde ahí)
        api('DELETE', f"posts/{n['papelera_id']}")
        print(f"{fecha}: entrada {n['papelera_id']} enviada a la papelera")
        os.remove(ruta); return
    if n.get('rest_post'):  # cambios puntuales en la API: lista de [ruta, cuerpo]; guarda las respuestas en publicadas/
        res = {}
        for r, cuerpo in n['rest_post']:
            try:
                res[r] = api('POST', r, cuerpo, intentos=1)
            except BaseException as e:
                res[r] = str(e)[:500]
        json.dump(res, open(os.path.join(RAIZ, 'noticias', 'publicadas', f'{fecha}.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        os.remove(ruta); return
    if n.get('rest_get'):  # solo lectura: guarda en publicadas/ la respuesta de unas rutas de la API (para diagnosticar)
        res = {}
        for r in n['rest_get']:
            try:
                res[r] = api('GET', r, intentos=1)
            except BaseException as e:
                res[r] = str(e)[:500]
        json.dump(res, open(os.path.join(RAIZ, 'noticias', 'publicadas', f'{fecha}.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        os.remove(ruta); return
    if n.get('widget_css'):  # añade (o actualiza) un widget HTML con <style> en la zona de widgets del pie, que sale en todas las páginas
        wc = n['widget_css']
        marca = f"<!-- enpapel-css:{wc['nombre']} -->"
        contenido = marca + '\n<style>\n' + wc['css'] + '\n</style>'
        sidebars = api('GET', 'sidebars?context=edit')
        try:
            widgets = api('GET', 'widgets?context=edit&per_page=100', intentos=1)
        except BaseException:
            widgets = []  # algún plugin rompe el listado de widgets; se crea uno nuevo (o se usa wc['id'])
        if wc.get('id'):
            widgets = [{'id': wc['id'], 'rendered': marca}]
        existente = next((w for w in widgets if marca in json.dumps(w.get('instance') or {}, ensure_ascii=False)
                          or marca in (w.get('rendered') or '')), None)
        if existente:
            w = api('POST', f"widgets/{existente['id']}", {'instance': {'raw': {'title': '', 'content': contenido}}})
        else:
            zona = next((s['id'] for s in sidebars if any(x.startswith('jnews_about') for x in s.get('widgets', []))),
                        None) or wc.get('sidebar')
            w = api('POST', 'widgets', {'id_base': 'custom_html', 'sidebar': zona,
                                         'instance': {'raw': {'title': '', 'content': contenido}}})
        res = {'fecha': fecha, 'widget': w.get('id'), 'sidebar': w.get('sidebar'),
               'sidebars': [{'id': s['id'], 'widgets': s.get('widgets', [])} for s in sidebars]}
        json.dump(res, open(os.path.join(RAIZ, 'noticias', 'publicadas', f'{fecha}.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print(f"{fecha}: widget CSS {w.get('id')} en {w.get('sidebar')}")
        os.remove(ruta); return
    if n.get('x_borrar'):  # borrar un post de X ya publicado (p. ej. para rehacerlo con otra imagen)
        import x_publicar
        x_publicar._peticion('DELETE', f"https://api.x.com/2/tweets/{n['x_borrar']}")
        print(f"{fecha}: borrado el post de X {n['x_borrar']}")
        if not n.get('solo_x'):
            os.remove(ruta); return
    if n.get('solo_x'):  # publicar en X una noticia que ya está en Enpapel
        hecho = os.path.join(RAIZ, 'noticias', 'publicadas', f'{fecha}-x.json')
        if os.path.exists(hecho) and json.load(open(hecho, encoding='utf-8')).get('x_enlace'):
            os.remove(ruta); print(f'{fecha}: ya está en X; no se repite.'); return  # p. ej. lanzado a mano antes que el bot
        # x_etiquetas / x_campana: otros usos de la cola (p. ej. el bot de tendencias) sin los hashtags del 29N
        res = dict(fecha=fecha, enlace=n['enlace'], **a_x(n['x_texto'], n['enlace'], n.get('imagen'), n.get('imagen_alt', ''), n.get('x_video'),
                                                          n.get('x_etiquetas', ('#29N', '#Encuestas')), n.get('x_campana', '29n'),
                                                          forzar=bool(n.get('x_forzar') or n.get('x_borrar'))))
        if n.get('x_hilo') and res.get('x_enlace'):  # hilo: respuestas encadenadas al post principal
            import x_publicar as X
            anterior = res['x_enlace'].rsplit('/', 1)[-1]; res['x_hilo'] = []
            for parte in n['x_hilo']:
                try:
                    im = os.path.join(RAIZ, parte['imagen']) if parte.get('imagen') else None
                    r2 = X.publicar_en_x(parte['texto'], im, parte.get('alt', ''), responder_a=anterior)
                    anterior = r2['id']; res['x_hilo'].append(r2['enlace'])
                except Exception as e:
                    res['x_hilo'].append('error: ' + str(e)[:300]); break
        json.dump(res, open(os.path.join(RAIZ, 'noticias', 'publicadas', f'{fecha}-x.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        os.remove(ruta); print(json.dumps(res, ensure_ascii=False)); return
    if n.get('seccion'):  # crear (o completar) una categoría y ponerla la primera en los menús de la cabecera
        sc = n['seccion']; info = {'nombre': sc['nombre'], 'menus': [], 'avisos': []}
        cid = categoria_id(sc['nombre'])
        cat = api('POST', f'categories/{cid}', {k: sc[k] for k in ('slug', 'description') if sc.get(k)})
        info.update(categoria_id=cid, enlace=cat['link'], slug=cat['slug'])
        try:
            ubic = api('GET', 'menu-locations?context=edit')
            info['ubicaciones'] = {k: {'descripcion': v.get('description'), 'menu': v.get('menu')} for k, v in ubic.items()}
            menus = {v['menu'] for k, v in ubic.items() if v.get('menu') and not re.search(r'foot|pie|social|legal', k + ' ' + (v.get('description') or ''), re.I)}
            for mid_ in sorted(menus):
                items = api('GET', f'menu-items?menus={mid_}&per_page=100&context=edit')
                arriba = sorted((i for i in items if not i['parent']), key=lambda i: i['menu_order'])
                ficha = {'menu': mid_, 'antes': [(i['id'], i['title']['raw'] if isinstance(i['title'], dict) else i['title'], i['menu_order']) for i in arriba]}
                if any(i['object'] == 'category' and i['object_id'] == cid for i in items):
                    ficha['ya_estaba'] = True
                elif sc.get('menu') == 'primero':
                    for i in arriba:
                        api('POST', f'menu-items/{i["id"]}', {'menu_order': i['menu_order'] + 1})
                    nuevo = api('POST', 'menu-items', {'title': sc['nombre'], 'type': 'taxonomy', 'object': 'category', 'object_id': cid,
                                                         'menus': mid_, 'parent': 0, 'menu_order': min([i['menu_order'] for i in arriba] or [1]), 'status': 'publish'})
                    ficha['anadido'] = nuevo['id']
                info['menus'].append(ficha)
        except SystemExit as e:
            info['avisos'].append(f'Menú no tocado: {e.code}')
        os.makedirs(os.path.join(RAIZ, 'noticias', 'publicadas'), exist_ok=True)
        json.dump(info, open(os.path.join(RAIZ, 'noticias', 'publicadas', f'{fecha}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        os.remove(ruta); print(json.dumps(info, ensure_ascii=False)); return
    if n.get('menu_cambios'):  # borrar elementos de menú y fijar el orden de otros: {"borrar": [id], "orden": {"id": n}}
        mc = n['menu_cambios']
        for iid in mc.get('borrar', []):
            api('DELETE', f'menu-items/{iid}?force=true')
        for iid, orden in (mc.get('orden') or {}).items():
            api('POST', f'menu-items/{iid}', {'menu_order': orden})
        os.remove(ruta); print('Menú corregido', mc); return
    if n.get('inspeccionar_id'):  # deja en noticias/publicadas/ un informe de la noticia y su foto destacada (sin cambiar nada)
        pid = n['inspeccionar_id']
        p = api('GET', f'posts/{pid}?context=edit')
        info = {'id': pid, 'estado': p['status'], 'titulo': p['title']['raw'], 'slug': p['slug'], 'enlace': p['link'],
                'categorias': p['categories'], 'etiquetas': [api('GET', f'tags/{t}')['name'] for t in p['tags']],
                'featured_media': p['featured_media'],
                'yoast': {k: v for k, v in (p.get('meta') or {}).items() if 'yoast' in k and v}, 'medios': []}
        ids = {p['featured_media']} | {m['id'] for m in api('GET', f'media?parent={pid}&context=edit&per_page=50')}
        for mid_ in sorted(i for i in ids if i):
            m = api('GET', f'media/{mid_}?context=edit')
            info['medios'].append({'id': m['id'], 'destacada': m['id'] == p['featured_media'], 'archivo': m['source_url'],
                                   'slug': m['slug'], 'titulo': m['title']['raw'], 'alt': m['alt_text'],
                                   'pie': m['caption']['raw'], 'descripcion': m['description']['raw'],
                                   'ancho': m['media_details'].get('width'), 'alto': m['media_details'].get('height'),
                                   'tamano_kb': round((m['media_details'].get('filesize') or 0) / 1024)})
            if m['id'] == p['featured_media']:
                ext = os.path.splitext(urllib.parse.urlparse(m['source_url']).path)[1] or '.jpg'
                req = urllib.request.Request(m['source_url'], headers={'User-Agent': UA})
                with urllib.request.urlopen(req, timeout=120) as r, open(os.path.join(RAIZ, 'noticias', 'publicadas', f'inspeccion-{pid}{ext}'), 'wb') as f:
                    f.write(r.read())
        os.makedirs(os.path.join(RAIZ, 'noticias', 'publicadas'), exist_ok=True)
        json.dump(info, open(os.path.join(RAIZ, 'noticias', 'publicadas', f'inspeccion-{pid}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        os.remove(ruta); print('Inspeccionada', pid); return
    if n.get('medio_id'):  # corregir los datos SEO de una imagen ya subida: alt, título, pie, descripción
        cambios = {k_wp: n[k] for k, k_wp in (('alt', 'alt_text'), ('titulo_imagen', 'title'), ('pie', 'caption'), ('descripcion', 'description')) if k in n}
        m = api('POST', f'media/{n["medio_id"]}', cambios)
        os.remove(ruta); print('Imagen corregida', m['id']); return
    if n.get('fotos_cuerpo'):  # fotos dentro del texto: se suben y van donde ponga {{FOTO_1}}, {{FOTO_2}}...
        for i, foto in enumerate(n['fotos_cuerpo'], 1):
            with open(os.path.join(RAIZ, foto['ruta']), 'rb') as f:
                m = api('POST', 'media', crudo=f.read(), cabeceras={
                    'Content-Type': 'image/jpeg', 'Content-Disposition': f'attachment; filename="{foto.get("nombre") or os.path.basename(foto["ruta"])}"'})
            api('POST', f'media/{m["id"]}', {'alt_text': foto.get('alt', ''), 'caption': foto.get('pie', '')})
            alt = foto.get('alt', '').replace('"', '&quot;')
            pie = f'<figcaption class="wp-element-caption">{foto["pie"]}</figcaption>' if foto.get('pie') else ''
            figura = (f'<!-- wp:image {{"id":{m["id"]},"sizeSlug":"large"}} -->\n<figure class="wp-block-image size-large">'
                      f'<img src="{m["source_url"]}" alt="{alt}" class="wp-image-{m["id"]}"/>{pie}</figure>\n<!-- /wp:image -->')
            n['contenido'] = n['contenido'].replace(f'{{{{FOTO_{i}}}}}', figura)
    salida = os.path.join(RAIZ, 'noticias', 'publicadas', f'{fecha}.json')
    if n.get('corregir_id'):  # corregir el titular (u otros campos) de una noticia ya publicada; no toca X
        cambios = {k_wp: n[k] for k, k_wp in (('titulo', 'title'), ('extracto', 'excerpt'), ('estado', 'status'), ('contenido', 'content')) if n.get(k)}
        if n.get('slug'):
            cambios['slug'] = n['slug']
        if n.get('etiquetas'):
            cambios['tags'] = [etiqueta_id(t) for t in n['etiquetas']]
        if n.get('imagen'):  # nueva foto destacada
            cambios['featured_media'] = subir_imagen(n)
        if n.get('video') and cambios.get('content'):  # vídeo: se sube a la mediateca y se inserta donde ponga {{VIDEO_URL}}
            with open(os.path.join(RAIZ, n['video']), 'rb') as f:
                v = api('POST', 'media', crudo=f.read(), cabeceras={
                    'Content-Type': 'video/mp4', 'Content-Disposition': f'attachment; filename="{os.path.basename(n["video"])}"'})
            cambios['content'] = cambios['content'].replace('{{VIDEO_URL}}', v['source_url'])
        if n.get('seo'):
            if not n.get('categorias'):
                n['categorias'] = api('GET', f'posts/{n["corregir_id"]}?context=edit')['categories']
            cambios['meta'] = meta_seo(n)
        p = api('POST', f'posts/{n["corregir_id"]}', cambios)
        if 'featured_media' in cambios:  # segundo guardado: Yoast rehace la vista previa (og:image) con la foto nueva
            p = api('POST', f'posts/{p["id"]}', {'status': p['status']})
        if os.path.exists(salida):
            res = json.load(open(salida, encoding='utf-8'))
            if res.get('id') == p['id'] and n.get('titulo'):
                res['titulo'] = n['titulo']; res['corregido'] = True
                json.dump(res, open(salida, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if n.get('estado') == 'publish' and not os.path.exists(salida):  # un borrador que se publica después
            json.dump({'fecha': fecha, 'estado': p['status'], 'id': p['id'], 'enlace': p['link'],
                       'titulo': (p.get('title') or {}).get('raw') or n.get('titulo', '')},
                      open(salida, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        elif n.get('estado') and os.path.exists(salida):
            res = json.load(open(salida, encoding='utf-8'))
            if res.get('id') == p['id']:
                res.update(estado=p['status'], enlace=p['link'])
                json.dump(res, open(salida, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        os.remove(ruta); print('Corregida', p['id'], p['status'], p['link']); return
    if estado == 'publish' and os.path.exists(salida) and json.load(open(salida)).get('estado') == 'publish':
        print(f'{fecha}: ya hay una noticia publicada hoy; no se publica otra.')
        os.remove(ruta); return
    for campo in ('titulo', 'contenido', 'categorias', 'imagen'):
        if not n.get(campo):
            raise SystemExit(f'{ruta}: falta el campo {campo}')
    if not n.get('permitir_duplicado'):  # no crear otra vez una noticia que ya está (publicada o en borrador)
        igual = noticia_parecida(n['titulo'])
        if igual:
            aviso = {'fecha': fecha, 'titulo': n['titulo'], 'no_creada': 'parece repetida', 'parecida_a': igual}
            json.dump(aviso, open(os.path.join(RAIZ, 'noticias', 'publicadas', f'{fecha}-duplicado.json'), 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
            print(f"{fecha}: NO se crea, se parece a «{igual['titulo']}» ({igual['enlace']})")
            os.remove(ruta); return
    tags = [etiqueta_id(t) for t in n.get('etiquetas', [])]
    media = subir_imagen(n)
    if n.get('video'):  # vídeo de la semana: se sube a la mediateca y se inserta donde ponga {{VIDEO_URL}}
        with open(os.path.join(RAIZ, n['video']), 'rb') as f:
            v = api('POST', 'media', crudo=f.read(), cabeceras={
                'Content-Type': 'video/mp4', 'Content-Disposition': f'attachment; filename="{os.path.basename(n["video"])}"'})
        api('POST', f'media/{v["id"]}', {'title': n['titulo']})
        n['contenido'] = n['contenido'].replace('{{VIDEO_URL}}', v['source_url']).replace('{{POSTER_URL}}', api('GET', f'media/{media}')['source_url'])
    datos = {'title': n['titulo'], 'content': n['contenido'], 'excerpt': n.get('extracto', ''),
             'status': estado, 'categories': n['categorias'], 'tags': tags, 'featured_media': media,
             'author': n.get('autor', 4), 'comment_status': 'open'}
    if n.get('slug'):
        datos['slug'] = n['slug']
    if n.get('fecha_publicacion'):  # p. ej. "2026-10-18T10:00:00" (hora de Madrid) con estado "future" = programada
        datos['date'] = n['fecha_publicacion']
    meta = meta_seo(n)
    p = api('POST', 'posts', dict(datos, meta=meta) if meta else datos)
    # segunda pasada: Yoast recalcula con los campos SEO ya guardados
    p = api('POST', f'posts/{p["id"]}', {'meta': meta} if meta else {'excerpt': n.get('extracto', '')})
    res = {'fecha': fecha, 'estado': p['status'], 'id': p['id'], 'enlace': p['link'], 'titulo': n['titulo'],
           'imagen_id': media, 'seo_aplicado': bool(p.get('meta', {}).get('_yoast_wpseo_metadesc'))}
    if estado == 'publish' and p['status'] == 'publish' and n.get('x_texto'):
        res.update(a_x(n['x_texto'], p['link'], n['imagen'], n.get('imagen_alt', ''), n.get('x_video'),
                       n.get('x_etiquetas', ('#29N', '#Encuestas')), n.get('x_campana', '29n')))
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    if estado == 'draft':
        salida = salida.replace('.json', '-borrador.json')
    json.dump(res, open(salida, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.remove(ruta)
    print(json.dumps(res, ensure_ascii=False))


def main():
    if not USER or not PWD:
        raise SystemExit('Faltan los secretos WP_USER y WP_APP_PASSWORD en GitHub.')
    cola = sorted(glob.glob(os.path.join(RAIZ, 'noticias', 'cola', '*.json')))
    if not cola:
        print('No hay noticias en la cola.'); return
    for ruta in cola:
        publicar(ruta)


if __name__ == '__main__':
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0):
            # deja el motivo en el repositorio (sin datos secretos) para poder revisarlo
            os.makedirs(os.path.join(RAIZ, 'noticias', 'publicadas'), exist_ok=True)
            with open(os.path.join(RAIZ, 'noticias', 'publicadas', 'ultimo-error.txt'), 'w', encoding='utf-8') as f:
                f.write(time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()) + '\n' + str(e.code) + '\n')
        raise
