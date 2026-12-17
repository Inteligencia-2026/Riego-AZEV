"""Funciones de mantenimiento de los registros: servicios anulados y posibles duplicados.

- anulados.txt (en la raíz del repositorio): un folio por línea. Esos servicios no se
  borran, pero quedan fuera de la tabla, la capa y el dashboard. Se puede agregar el
  motivo después de un #, por ejemplo:
      RR-20261216-A1B2C3   # repetido, se guardó dos veces
- Posibles duplicados: servicios con la misma fecha, finca, estación y tipos de daño,
  guardados con menos de VENTANA_HORAS de diferencia.
"""
import datetime as dt
import pathlib

VENTANA_HORAS = 3


def leer_anulados(raiz):
    p = pathlib.Path(raiz) / 'anulados.txt'
    if not p.exists():
        return {}
    anul = {}
    for linea in p.read_text(encoding='utf-8').splitlines():
        folio, _, motivo = linea.partition('#')
        folio = folio.strip()
        if folio:
            anul[folio.upper()] = motivo.strip()
    return anul


def _hora(s):
    try:
        return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except Exception:
        return None


def duplicados(regs):
    """regs: lista de dicts con folio, fecha, finca, lote, danos, creado.
    Devuelve una lista de grupos; cada grupo es una lista de registros ordenada del más
    antiguo al más reciente (el primero es el que se sugiere conservar)."""
    por_clave = {}
    for r in regs:
        clave = (r.get('fecha'), r.get('finca'), str(r.get('lote') or ''), tuple(sorted(r.get('danos') or [])))
        por_clave.setdefault(clave, []).append(r)
    grupos = []
    for rs in por_clave.values():
        if len(rs) < 2:
            continue
        rs = sorted(rs, key=lambda r: str(r.get('creado') or ''))
        actual = [rs[0]]
        for r in rs[1:]:
            a, b = _hora(actual[-1].get('creado')), _hora(r.get('creado'))
            if a is None or b is None or abs((b - a).total_seconds()) <= VENTANA_HORAS * 3600:
                actual.append(r)
            else:
                if len(actual) > 1:
                    grupos.append(actual)
                actual = [r]
        if len(actual) > 1:
            grupos.append(actual)
    return sorted(grupos, key=lambda g: (str(g[0].get('fecha')), str(g[0].get('folio'))))
