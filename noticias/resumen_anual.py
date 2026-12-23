#!/usr/bin/env python3
"""Resumen del año para el discurso de Navidad de Papiro: lo más leído (GA4) y lo más compartido en X.
Se lanza a mano (workflow resumen-anual.yml). Deja analytics/resumen-anual.json."""
import glob, json, os, re, sys
from datetime import date, timedelta
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'noticias'))
out = {'generado': date.today().isoformat()}

# 1) Google Analytics: lo más leído del año
try:
    from google.oauth2 import service_account
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import RunReportRequest, DateRange, Dimension, Metric, OrderBy
    cred = service_account.Credentials.from_service_account_info(
        json.loads(os.environ['GA_CREDENTIALS']), scopes=['https://www.googleapis.com/auth/analytics.readonly'])
    c = BetaAnalyticsDataClient(credentials=cred)
    prop = 'properties/' + os.environ['GA_PROPERTY_ID'].strip()
    ayer = (date.today() - timedelta(days=1)).isoformat()
    def rep(dims, mets, limite):
        r = c.run_report(RunReportRequest(property=prop, dimensions=[Dimension(name=d) for d in dims],
            metrics=[Metric(name=m) for m in mets], date_ranges=[DateRange(start_date='2026-01-01', end_date=ayer)],
            order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name=mets[0]), desc=True)], limit=limite))
        return [dict({dims[i]: v.value for i, v in enumerate(row.dimension_values)},
                     **{mets[i]: int(float(v.value)) for i, v in enumerate(row.metric_values)}) for row in r.rows]
    out['ga_total'] = rep([], ['screenPageViews', 'activeUsers'], 1)
    out['ga_paginas'] = rep(['pagePath', 'pageTitle'], ['screenPageViews', 'activeUsers'], 80)
    out['ga_meses'] = rep(['yearMonth'], ['screenPageViews', 'activeUsers'], 13)
except Exception as e:
    out['ga_error'] = repr(e)[:400]

# 2) X: métricas de todos los posts publicados
try:
    import x_publicar as X
    ids, enl = [], {}
    for f in glob.glob(os.path.join(RAIZ, 'noticias', 'publicadas', '*.json')):
        try: d = json.load(open(f))
        except Exception: continue
        for r in (d if isinstance(d, list) else [d]):
            if not isinstance(r, dict): continue
            for u in [r.get('x_enlace')] + list(r.get('x_hilo') or []):
                m = re.search(r'status/(\d+)', str(u or ''))
                if m and m.group(1) not in enl:
                    ids.append(m.group(1)); enl[m.group(1)] = r.get('enlace', '')
    tuits = []
    for i in range(0, len(ids), 100):
        url = 'https://api.x.com/2/tweets'
        q = {'ids': ','.join(ids[i:i+100]), 'tweet.fields': 'public_metrics,created_at,text'}
        res = X._peticion('GET', url, query=q)
        for t in (res or {}).get('data', []):
            t['enlace_noticia'] = enl.get(t['id'], ''); tuits.append(t)
    out['x_posts'] = tuits
    out['x_ids_pedidos'] = len(ids)
except Exception as e:
    out['x_error'] = repr(e)[:400]

json.dump(out, open(os.path.join(RAIZ, 'analytics', 'resumen-anual.json'), 'w'), ensure_ascii=False, indent=1)
print('ok', {k: (len(v) if isinstance(v, list) else v) for k, v in out.items()})
