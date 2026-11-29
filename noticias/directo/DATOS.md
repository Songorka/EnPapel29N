# Datos del directo (web de Interior, solo desde el navegador de Gorka)
- Config: /backend-difu/web/getConfig
- Ámbito + hijos: /backend-difu/scope/data/getScopeData/{scopeId}/1/2/0/1/{nivelHijos}
  - España 00000000000000000000000b (hijos nivel 30 = provincias)
  - Provincia de Madrid 000000000000000000000b0e (hijos nivel 90 = municipios; buscar por nombre en d.mapa)
- Cada ámbito: censoNoche, avances.avances[i] {hora, participacion.pro, porcentajeMesas.pro, avancesAnt[0].participacion.pro (2023)}, escrutinio (desde las 20:00).
- ESCRUTINIO: usar el 4º parámetro = 1 → getScopeData/{scopeId}/1/2/1/1/{nivelHijos}; campo scope.escrutinio (porcMesasEscrutadas, participacion, partidos[{codigo, votos, porcentaje, cargos, partidosEnfrentamiento[0] = 2023}]).
- Siglas: getPartidosColorAgrup → elecciones[eleccion=2].convocatoria['11-26'].partidos[codigo].siglas
- En el navegador está definido window.enp() (si se recarga la página, hay que redefinirlo).
