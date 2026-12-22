"""Une todos los registros JSON del repositorio en una tabla CSV y una capa GeoJSON.

Se ejecuta solo en GitHub Actions cada vez que la app sube un servicio nuevo.
También se puede correr a mano:  python scripts/consolidar.py
"""
import csv, json, pathlib
from mantenimiento import leer_anulados, duplicados

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SALIDA = RAIZ / 'datos'
COLS = ['folio', 'fecha', 'prioridad', 'tecnico', 'cuadrilla', 'zona', 'finca', 'lote', 'motor', 'sistema',
        'lat', 'lon', 'precision_m', 'danos', 'causas', 'descripcion', 'acciones', 'hinicio', 'hfin',
        'duracion_min', 'estado', 'materiales', 'observaciones', 'n_fotos', 'carpeta_fotos',
        'creado', 'enviado', 'dispositivo', 'version', 'id', 'archivo']


def fila(d, ruta):
    g = d.get('gps') or {}
    fotos = d.get('fotos') or []
    return {
        **{k: d.get(k, '') for k in COLS},
        'lat': g.get('lat', ''), 'lon': g.get('lon', ''),
        'precision_m': round(g['prec']) if g.get('prec') is not None else '',
        'danos': '; '.join(d.get('danos') or []), 'causas': '; '.join(d.get('causas') or []),
        'acciones': '; '.join(d.get('acciones') or []),
        'materiales': '; '.join(f"{m.get('material')} {'' if m.get('cantidad') is None else m.get('cantidad')} {m.get('unidad', '')}".strip()
                                for m in d.get('materiales') or []),
        'duracion_min': '' if d.get('duracion_min') is None else d['duracion_min'],
        'n_fotos': len(fotos),
        'carpeta_fotos': str(pathlib.PurePosixPath(fotos[0]['ruta']).parent) if fotos else '',
        'archivo': ruta.relative_to(RAIZ).as_posix(),
    }


def main():
    filas, errores, docs = [], [], []
    anulados = leer_anulados(RAIZ)
    excluidos = 0
    for ruta in sorted((RAIZ / 'registros').rglob('*.json')):
        try:
            d = json.loads(ruta.read_text(encoding='utf-8'))
        except Exception as e:  # un archivo dañado no detiene el resto
            errores.append(f'{ruta.name}: {e}')
            continue
        if str(d.get('folio', '')).upper() in anulados:
            excluidos += 1
            continue
        filas.append(fila(d, ruta))
        docs.append(d)
    filas.sort(key=lambda f: (f['fecha'], f['folio']))
    SALIDA.mkdir(exist_ok=True)
    with open(SALIDA / 'reparaciones.csv', 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(filas)
    feats = [{'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [f['lon'], f['lat']]},
              'properties': {k: v for k, v in f.items() if k not in ('lat', 'lon')}}
             for f in filas if f['lat'] != '' and f['lon'] != '']
    (SALIDA / 'reparaciones.geojson').write_text(
        json.dumps({'type': 'FeatureCollection', 'features': feats}, ensure_ascii=False, indent=1), encoding='utf-8')
    grupos = duplicados(docs)
    with open(SALIDA / 'posibles_duplicados.csv', 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.writer(fh)
        w.writerow(['grupo', 'sugerencia', 'folio', 'fecha', 'finca', 'lote', 'danos', 'tecnico', 'estado', 'creado'])
        for i, g in enumerate(grupos, 1):
            for j, d in enumerate(g):
                w.writerow([i, 'conservar' if j == 0 else 'posible duplicado: anular', d.get('folio'), d.get('fecha'), d.get('finca'),
                            d.get('lote'), '; '.join(d.get('danos') or []), d.get('tecnico') or ', '.join(d.get('tecnicos') or []),
                            d.get('estado'), d.get('creado')])
    print(f'{len(filas)} registros, {len(feats)} con GPS, {excluidos} anulados, {len(grupos)} grupos de posibles duplicados')
    for e in errores:
        print('ERROR', e)


if __name__ == '__main__':
    main()
