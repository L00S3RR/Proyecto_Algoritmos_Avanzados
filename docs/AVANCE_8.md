# Avance 8 — Consolidación técnica y modelo computacional

## Estado integrado

El sistema resuelve Bin Packing 1D para archivos indivisibles y discos de capacidad uniforme. FFD, BFD y Branch and Bound comparten entrada, validación y presentación mediante `src/main.py`. La transferencia de archivos reales hacia EC2 está implementada en `src/upload_to_ec2.py`, pero no se incluye como ejecución final verificada sin la salida completa del servidor.

## Modelo matemático

- **Entrada:** `n` archivos con tamaños positivos `s_i` y capacidad común positiva `C`, con `s_i <= C`.
- **Variables:** `x_ij = 1` si el archivo `i` se coloca en el disco candidato `j`; `y_j = 1` si se utiliza ese disco. Son binarias, con `j = 1,...,n`.
- **Objetivo:** minimizar `sum_j y_j`.
- **Asignación única:** `sum_j x_ij = 1` para todo archivo `i`.
- **Capacidad:** `sum_i s_i x_ij <= C y_j` para cada disco `j`.
- **Salida:** lista de discos, cada uno con sus archivos, y número de discos utilizados. Para `n=0`, la salida es una lista vacía.
- **Supuestos:** archivos indivisibles, tamaños medidos en una misma unidad, capacidad uniforme, sin compresión ni metadatos del sistema de archivos dentro del modelo. En AWS, se usa capacidad lógica menor que la disponibilidad física de ext4.
- **Cota inferior:** `ceil(sum_i s_i / C)`. Una solución válida que alcanza esa cota es óptima.

## Correspondencia modelo–código

| Elemento del modelo | Implementación concreta | Cómo mostrarlo |
|---|---|---|
| `s_i`, `C`, formatos de entrada | `src/main.py:leer_instancia`; `src/generator.py:generar_instancia` | Cargar un JSON o usar `--files` y `--capacity`. |
| Dominio `0 < s_i <= C` | `src/validation.py:normalize_instance` | Probar un archivo mayor que la capacidad. |
| Variables `x_ij`, `y_j` | Implícitas en `discos`: pertenencia del archivo a un disco y cantidad de listas abiertas | Mostrar cada disco y sus elementos en la consola. |
| Restricción de capacidad | `restantes` en `src/algorithms/approximate.py` y `src/algorithms/exact.py`; `validate_solution` | Relacionar espacio residual con `C - suma del disco`. |
| Asignación única | `src/validation.py:validate_solution` compara los multiconjuntos de tamaños | Mostrar `Validacion: OK` y la prueba de duplicación/omisión. |
| Objetivo y óptimo | `src/algorithms/exact.py:bin_packing_exacto`; `src/main.py` informa brecha | Comparar discos de cada heurística con el exacto. |
| Medición y resultados | `src/main.py:ejecutar`; `src/experiments_final.py` | Mostrar tiempo, utilización, CSV y gráfico. |

## Instancia pequeña reproducible

Ejecutar desde la raíz: `python src/main.py --files 6,6,4,4 --capacity 10 --algorithm compare`. La suma es 20, así que la cota inferior es dos discos. Los algoritmos devuelven `[6,4]` y `[6,4]`: cada carga es 10, cada archivo aparece una vez y se alcanza la cota. En la representación binaria, dos variables `y_j` toman valor 1 y cada archivo tiene exactamente una variable `x_ij` activa.

## Decisiones y límites del modelo

FFD y BFD construyen soluciones válidas, sin certificar optimalidad general. Branch and Bound certifica el mínimo solo cuando termina su búsqueda; si vence el timeout, la interfaz omite la referencia exacta. El validador trabaja con tamaños, por lo que dos archivos del mismo tamaño son indistinguibles en el núcleo matemático; el módulo de transferencia conserva su identidad por nombre al reconstruir el plan.
