# Datos de reparaciones de riego

La app **Reparaciones de Riego** escribe aquí cada servicio levantado en campo.

| Carpeta / archivo | Contenido |
|---|---|
| `registros/AAAA/MM/RR-….json` | Un archivo por servicio, tal como lo envió el teléfono. |
| `fotos/AAAA/MM/RR-…/` | Fotos antes y después de cada servicio. |
| `datos/reparaciones.csv` | Tabla con todos los servicios (se abre en Excel). Se actualiza sola. |
| `datos/reparaciones.geojson` | Capa de puntos con todos los servicios con GPS (se abre en QGIS). Se actualiza sola. |
| `datos/dashboard.html` | Dashboard de seguimiento. Se actualiza solo; descárguelo y ábralo en el navegador. |

No edite `datos/` a mano: se regenera con cada servicio nuevo a partir de `registros/`.

## Dashboard de seguimiento

`scripts/dashboard.py` arma `datos/dashboard.html` con:

- **Indicadores:** servicios, % terminados, abiertos, abiertos de prioridad alta, tiempo promedio y fincas atendidas.
- **Servicios por semana:** según su estado.
- **Mapa** de los servicios con GPS.
- **Tabla de servicios abiertos:** con los días que llevan abiertos.
- **Conteos:** por tipo de daño, causa, acción, finca, técnico, cuadrilla y sistema de riego.
- **Tiempo de reparación** por tipo de daño.
- **Materiales usados:** con la cantidad total de cada uno.
- **Detalle de todos los servicios:** con enlace a las fotos en GitHub.

Se puede filtrar por fechas, zona, finca, cuadrilla, técnico, estado y prioridad.

Para generarlo en su computadora, con una copia del repositorio:

```
python scripts/dashboard.py --repo usuario/repositorio
```

El mapa y los enlaces a fotos necesitan internet. Los enlaces a fotos solo abren para quien tenga acceso al repositorio.

## Mantenimiento: duplicados y servicios anulados

Si un servicio se guardó dos veces o tiene un error, **no borre el archivo**: anúlelo.

1. Abra `datos/dashboard.html`, sección **Posibles duplicados**, o `datos/posibles_duplicados.csv`. Ahí aparecen los servicios con la misma fecha, finca, estación y tipo de daño, guardados con menos de 3 horas de diferencia. El primero de cada grupo se sugiere conservar.
2. Edite `anulados.txt` (lápiz ✏️) y agregue el folio a anular, uno por línea, con el motivo después de un `#`:
   ```
   RR-20261216-28FFF4   # repetido
   ```
3. **Commit changes**. La acción se ejecuta sola y el servicio desaparece de la tabla, la capa y el dashboard.

El registro y sus fotos siguen en el repositorio como respaldo. Para devolver un servicio, borre su línea de `anulados.txt`.

Si de verdad quiere eliminar un registro (por ejemplo, una prueba), borre su archivo en `registros/AAAA/MM/` y su carpeta de fotos (**⋯ → Delete file**); la acción también se ejecuta sola.
