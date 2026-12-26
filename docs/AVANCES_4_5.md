# Avances 4 y 5 — Bin Packing 1D

## Alcance de la demostracion

El proyecto asigna archivos de distintos tamanos a discos de capacidad uniforme y minimiza el numero de discos. Para el **Avance 4** se presenta First Fit Decreasing (FFD); para el **Avance 5**, Branch and Bound como segunda alternativa exacta. Best Fit Decreasing (BFD) queda integrada como comparacion adicional. Las alternativas comparten entrada, validacion y formato de salida.

## Mapa de cumplimiento por objetivo

### Avance 4 — Implementacion del primer algoritmo principal (FFD)

| Objetivo del avance | Donde se implemento | Que mostrar como evidencia |
|---|---|---|
| Implementar FFD dentro de la arquitectura del proyecto | `src/algorithms/approximate.py`, funcion `first_fit_decreasing`; validacion comun desde `src/validation.py` | Abrir la funcion y seguir el recorrido de los archivos ordenados hacia los discos y sus espacios restantes. |
| Cargar o generar una instancia, ejecutar el algoritmo y producir una salida verificable | `src/main.py`, funciones `leer_instancia`, `ejecutar`, `mostrar`; `src/generator.py`, funcion `generar_instancia` | Ejecutar `python src\main.py --instance data\instances\instancia_pequena.json --algorithm ffd`; luego `python src\main.py --generate 10 --capacity 10 --algorithm ffd`. |
| Explicar decisiones, estructuras de datos y correspondencia con pseudocodigo | `src/algorithms/approximate.py`, listas `discos` y `restantes`; explicacion y pseudocodigo en esta guia, seccion “Avance 4” | Relacionar ordenar descendente con `items.sort`, buscar el primer espacio con el ciclo de `restantes` y abrir disco con la rama `else`. |
| Explicar modificaciones frente al diseno inicial | Esta guia, seccion “Cambios respecto al diseno inicial”; `src/main.py` y `src/validation.py` | Mostrar que antes se generaba una instancia que no se procesaba y solo se validaba FFD; ahora la instancia seleccionada llega a la alternativa elegida y se valida la salida. |
| Mostrar pruebas basicas, de limite y adversas | `tests/test_algorithms.py`, pruebas `test_instancia_basica`, `test_vacio_y_archivo_igual_a_capacidad`, `test_referencia_manual_y_caso_adverso`, `test_desbalanceado` | Correr `python -m unittest discover -s tests -v`. La suite contiene 10 pruebas. |
| Validar una solucion por calculo manual o referencia | `tests/test_algorithms.py`, `test_referencia_manual_y_caso_adverso`; `src/algorithms/exact.py`, funcion `bin_packing_exacto`; validacion general en `src/validation.py`, funcion `validate_solution` | Para `[6,6,6,4,4,4]` con capacidad 10, la suma exige al menos 3 discos y FFD construye 3; Branch and Bound confirma que es optimo. |
| Identificar pendientes, errores conocidos y dificultades | Esta guia, seccion “Funcionalidades pendientes y limitaciones conocidas”; proteccion del exacto en `src/algorithms/exact.py`, constante `MAX_ITEMS_EXACT` | Explicar el costo exponencial de la alternativa exacta, el limite predeterminado de 28 archivos y las tareas que siguen fuera de estos avances. |

### Avance 5 — Segunda alternativa e integracion (Branch and Bound)

| Objetivo del avance | Donde se implemento | Que mostrar como evidencia |
|---|---|---|
| Implementar la segunda alternativa con las mismas instancias y salida | `src/algorithms/exact.py`, funcion `bin_packing_exacto`; se reutilizan `src/validation.py` y la salida comun de `src/main.py` | Comparar `--algorithm ffd` y `--algorithm exact` usando el mismo JSON o la misma opcion `--files`. |
| Integrar seleccion y ejecucion mediante una interfaz comun | `src/main.py`, tabla `ALGORITHMS` y funcion `main`, opcion `--algorithm ffd`, `bfd`, `exact` o `compare` | Ejecutar `python src\main.py --instance data\instances\instancia_pequena.json --algorithm compare`. |
| Reutilizar lectura, generacion, validacion, medicion y presentacion | `src/main.py`, funciones `leer_instancia`, `ejecutar`, `mostrar`; `src/generator.py`, `generar_instancia`; `src/validation.py`, `normalize_instance` y `validate_solution` | Mostrar una instancia generada o JSON y confirmar que cada alternativa reporta tiempo, discos, desperdicio, utilizacion y “Validacion: OK”. |
| Manejar entradas invalidas | `src/validation.py`, funciones `_decimal_positivo` y `normalize_instance`; tratamiento de errores en `src/main.py`, `main`; pruebas en `tests/test_algorithms.py`, `test_rechaza_entradas_invalidas` | Probar archivo mayor que la capacidad: `python src\main.py --files 11 --capacity 10 --algorithm ffd`; el programa informa el error y termina sin producir una asignacion invalida. |
| Demostrar una instancia pequena con ambas alternativas y otra propuesta durante la sesion | `data/instances/instancia_pequena.json`, `data/instances/instancia_adversa.json`; tambien entrada `--files` de `src/main.py` | Correr `python src\main.py --instance data\instances\instancia_pequena.json --algorithm compare` y luego `python src\main.py --files 9,8,7,6,5,4,3,2,1 --capacity 10 --algorithm compare`. |
| Comprobar equivalencia o explicar diferencias esperadas | `src/main.py`, bloque final de comparacion de cantidades; pruebas `test_referencia_manual_y_caso_adverso` y `test_desbalanceado` | En instancias mostradas, verificar que FFD no usa menos discos que el optimo exacto. Si usa mas en otra instancia, es una diferencia de calidad propia del aproximado, no un fallo, siempre que ambas salidas pasen la validacion. |
| Explicar cambios de la alternativa exacta respecto del codigo inicial | `src/algorithms/exact.py` y esta guia, seccion “Cambios respecto al diseno inicial y dificultades” | El archivo anterior se llamaba programacion dinamica, pero hacia backtracking; ahora ordena por tamano, usa FFD como cota y elimina ramas equivalentes. |

## Avance 4: FFD — decisiones, estructuras y pseudocodigo

FFD valida la instancia, ordena los archivos de mayor a menor, y mantiene dos listas paralelas: `discos` contiene los archivos asignados a cada disco y `restantes` contiene la capacidad libre. Para cada archivo se usa el primer disco con espacio suficiente; si no existe, se abre uno nuevo. Al actualizar el espacio libre en cada asignacion no se recalcula la suma completa del disco en cada intento.

```text
FFD(archivos, C):
  validar(archivos, C)
  ordenar archivos de mayor a menor
  discos = []; restantes = []
  para cada archivo a:
    buscar primer indice i con restantes[i] >= a
    si existe: agregar a a discos[i]; restantes[i] -= a
    si no: agregar [a] y C-a
  validar_salida(discos)
  devolver discos
```

Correspondencia: `items.sort(...)` ordena; el ciclo sobre `restantes` busca el primer disco; la rama `else` crea el disco; `validate_solution` comprueba capacidad y asignacion completa.

## Avance 5: Branch and Bound e integracion

Branch and Bound ordena los archivos de mayor a menor y usa listas de discos y espacios restantes para representar una asignacion parcial. Una solucion inicial de FFD establece una cota superior. La busqueda intenta insertar cada archivo en discos existentes, omite discos con espacios restantes identicos y poda ramas que ya no pueden superar la mejor solucion. El peor caso es exponencial; el limite predeterminado es 28 archivos y se puede ajustar con `--max-exact-items`.

La interfaz comun acepta JSON (`{"capacity": 10, "files": [6, 6, 4, 4]}`), tamanos desde argumentos o una instancia sintetica con semilla fija. `--algorithm compare` ejecuta FFD, BFD y exacto sobre la misma entrada. Cada resultado informa cantidad de discos, asignacion, tiempo, desperdicio, utilizacion y validacion.

## Cambios respecto al diseno inicial y dificultades

- El archivo `exact.py` estaba rotulado como programacion dinamica, pero implementaba backtracking. Se reemplazo por Branch and Bound con orden descendente, cota inicial FFD y poda de estados equivalentes.
- El diseno separaba generador, algoritmos y pruebas, pero no tenia una validacion ni una interfaz comun. Se agregaron `src/validation.py` y la seleccion integrada en `src/main.py`.
- Antes el prototipo generaba una instancia que no usaba y solo validaba FFD. Ahora carga o genera la instancia solicitada y valida la salida de cada alternativa.
- El exacto se limita a instancias pequenas por su crecimiento exponencial; las alternativas aproximadas se mantienen disponibles para instancias mayores.

## Comandos para la exposicion

```powershell
python src\main.py --instance data\instances\instancia_pequena.json --algorithm compare
python src\main.py --files 9,8,7,6,5,4,3,2,1 --capacity 10 --algorithm compare
python -m unittest discover -s tests -v
# Si pytest esta instalado:
python -m pytest -q
```

## Funcionalidades pendientes y limitaciones conocidas

- Branch and Bound puede tardar mucho incluso por debajo del limite configurado; el limite no garantiza una duracion maxima.
- La medicion con `perf_counter` depende del equipo; la cantidad de discos es la comparacion principal para estas instancias.
- La carga usa JSON sencillo y argumentos de linea de comandos; aun no hay interfaz grafica.
- Fuera de estos avances quedan la prueba fisica en AWS, los experimentos amplios automatizados y el informe final.

