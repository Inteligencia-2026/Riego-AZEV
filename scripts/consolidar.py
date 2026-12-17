"""Une todos los registros JSON del repositorio en una tabla CSV y una capa GeoJSON.

Se ejecuta solo en GitHub Actions cada vez que la app sube un servicio nuevo.
También se puede correr a mano:  python scripts/consolidar.py
"""
import csv, json, pathlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SALIDA = RAIZ / 'datos'
COLS = ['folio', 'fecha', 'prioridad', 'tecnico', 'cuadrilla', 'zona', 'finca', 'lote', 'sistema',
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
    filas, errores = [], []
    for ruta in sorted((RAIZ / 'registros').rglob('*.json')):
        try:
            filas.append(fila(json.loads(ruta.read_text(encoding='utf-8')), ruta))
        except Exception as e:  # un archivo dañado no detiene el resto
            errores.append(f'{ruta.name}: {e}')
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
    print(f'{len(filas)} registros, {len(feats)} con GPS')
    for e in errores:
        print('ERROR', e)


if __name__ == '__main__':
    main()
