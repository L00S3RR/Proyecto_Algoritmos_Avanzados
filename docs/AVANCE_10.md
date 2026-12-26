# Avance 10 — Experimentos definitivos y discusión técnica

## Reproducción y trazabilidad

Desde la raíz: `python -B src/experiments_final.py`. El script genera `results/final/raw.csv` (datos por instancia y algoritmo), `results/final/summary.csv` (agregación por distribución, tamaño y alternativa), `results/final/tiempos.svg` (tiempos en la distribución uniforme) y `results/final/calidad.svg` (brechas de las heurísticas). Las instancias se reconstruyen a partir de distribución, tamaño y semilla; los tamaños exactos se guardan también en `raw.csv`. El CSV registra fecha UTC, versión de Python y sistema operativo.

## Diseño experimental

| Conjunto | Tamaños `n` | Distribuciones | Semillas | Alternativas | Repeticiones |
|---|---|---|---|---|---|
| Calidad y tiempo con referencia exacta | 6, 10, 14, 18 | uniforme 10–90, concentrada 40–60, cercana a capacidad 70–95 | 42–46 | FFD, BFD, exacto | 5 por algoritmo e instancia |
| Escala heurística | 100, 300, 1000 | las mismas tres | 42–46 | FFD, BFD | 5 por algoritmo e instancia |

Capacidad común: 100. Hay 60 instancias pequeñas y 45 de escala; el CSV contiene 270 filas. Se verificó cada resultado después de cada medición. El exacto tiene timeout de 1 segundo por corrida, y no se ejecuta en la serie de escala. No hubo timeouts en el conjunto publicado.

## Resultados observados

En las 60 instancias pequeñas, FFD y BFD igualaron el número de discos del exacto en 59. Ambas necesitaron un disco más en la instancia uniforme de `n=18`, semilla 42. Todas las soluciones publicadas fueron válidas. El gráfico `calidad.svg` muestra las frecuencias y `raw.csv` permite inspeccionar esa instancia.

Medianas globales de los tiempos por instancia pequeña, en milisegundos, sobre esta ejecución: FFD **0.01715**, BFD **0.01870**, exacto **0.04270**. Para la serie de escala, las medianas agregadas sobre distribuciones y semillas fueron:

| `n` | FFD (ms) | BFD (ms) |
|---:|---:|---:|
| 100 | 0.2171 | 0.2731 |
| 300 | 1.1084 | 1.6841 |
| 1000 | 10.8819 | 17.8636 |

El gráfico `tiempos.svg` usa solo la distribución uniforme para mantener comparables sus puntos. La serie de tamaños es logarítmica en ambos ejes; el exacto solo aparece hasta `n=18`. El CSV completo permite comparar las otras distribuciones.

## Contraste con la complejidad

FFD y BFD ordenan en `O(n log n)` y examinan hasta `B` discos por archivo; la implementación tiene peor caso `O(n log n + nB)`, hasta `O(n²)`. El crecimiento medido de las heurísticas entre 100 y 1000 archivos es compatible con una búsqueda que se encarece al aumentar los discos abiertos. BFD crea y recorre una lista de candidatos para cada archivo, lo que ayuda a explicar sus tiempos mayores en estas corridas. El exacto sigue una búsqueda exponencial en el peor caso; la poda y la cota FFD pueden hacerlo rápido en instancias fáciles. Por eso la diferencia medida en `n<=18` no demuestra una razón de crecimiento asintótico ni permite extrapolar a tamaños grandes.

## Variables no controladas y amenazas a la validez

- Los tiempos se midieron en una sola máquina (Python 3.14.5, Windows 11) sin aislamiento de carga de CPU, frecuencia, cachés ni calentamiento previo. Son mediciones preliminares de rendimiento aun dentro del barrido definitivo del curso.
- Cinco semillas por combinación y tres distribuciones sintéticas cubren una fracción pequeña de las posibles instancias; no prueban superioridad universal ni garantía de aproximación.
- Los tiempos son muy cortos, por lo que la resolución del reloj y el ruido del sistema pueden cambiar el orden en diferencias pequeñas.
- Las mismas entradas se reutilizan para las alternativas, pero el orden fijo FFD–BFD–exacto puede influir en caché o calentamiento. Una réplica futura debe alternar ese orden.
- El exacto se mide solo para `n<=18`; los casos con timeout deben quedar sin brecha certificada. No se mezclan los tiempos locales con las ejecuciones de EC2.
- El experimento modela tamaños de archivos, no latencia de red, metadatos ext4 ni rendimiento SFTP. La demostración física en AWS requiere evidencia separada.

## Conclusión técnica

Las heurísticas fueron más rápidas en la muestra y casi siempre igualaron al exacto, pero una instancia mostró una brecha real. Branch and Bound ofrece la referencia óptima solo al completar la búsqueda. Los archivos `raw.csv`, `summary.csv` y ambos SVG están ligados directamente al script para permitir auditoría y repetición; los tiempos pueden cambiar entre equipos aunque los tamaños generados sean reproducibles.
