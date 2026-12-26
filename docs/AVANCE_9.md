# Avance 9 — Validación final y dominio especializado

## Ejecución de las pruebas finales

Desde la raíz: `python -B -m unittest discover -s tests -v`. Resultado de esta revisión: **18 pruebas aprobadas**. Las 14 pruebas previas están en `tests/test_algorithms.py`; cuatro pruebas finales están en `tests/test_final_validation.py`.

| Categoría | Casos y comprobación | Evidencia |
|---|---|---|
| Básicos | Instancias conocidas; FFD, BFD y exacto válidos | `test_instancia_basica`, `test_heuristicas_nunca_mejoran_optimo` |
| Límite | Entrada vacía, archivo igual a capacidad, límite de elementos y timeout del exacto | `test_vacio_y_archivo_igual_a_capacidad`, `test_limite_de_exactos`, `test_timeout_exacto` |
| Adversos / calidad | Instancias desbalanceadas; referencia independiente por enumeración exhaustiva en diez instancias pequeñas | `test_desbalanceado`, `test_exactitud_frente_a_enumeracion_independiente` |
| Inválidos | Cero, negativos, capacidad nula, archivo demasiado grande, NaN | `test_rechaza_entradas_invalidas`, `test_limite_y_entradas_invalidas_para_todos` |
| Integración | CLI con JSON, generación, comparación y plan de transferencia | `test_cli_*`, `test_plan_transferencia_con_tamanos_repetidos` |
| Escala | FFD y BFD con 1000 archivos; validez y cota inferior | `test_escala_heuristicas` |

La referencia exhaustiva de `tests/test_final_validation.py` no llama a Branch and Bound: enumera asignaciones pequeñas y compara el mínimo, reduciendo el riesgo de repetir el mismo error de implementación.

## Técnica avanzada central: Branch and Bound

1. Ordena los archivos de mayor a menor.
2. Usa FFD como primera solución factible y cota superior del número de discos.
3. Explora recursivamente colocar el siguiente archivo en discos existentes o uno nuevo.
4. Poda si el número de discos abiertos ya no puede mejorar la mejor solución.
5. Evita estados simétricos con igual espacio residual en un nivel de búsqueda.
6. Al completar todas las ramas relevantes, devuelve el mínimo; si vence `timeout_s`, informa timeout sin certificar optimalidad.

Requiere tamaños positivos y capacidad uniforme. Sirve como referencia para instancias pequeñas. Su peor caso es exponencial y el límite de 28 archivos no garantiza que termine rápido. FFD y BFD sirven para entradas mayores, pero pueden usar más discos que el óptimo.

## Demostración breve

1. `python src/main.py --files 6,6,4,4 --capacity 10 --algorithm compare`: la cota inferior manual y los tres resultados son dos discos.
2. `python src/main.py --generate 6 --capacity 100 --seed 44 --algorithm compare`: ilustración preliminar de una brecha de un disco.
3. `python -B -m unittest discover -s tests -v`: evidencia de las categorías anteriores.
4. Abrir `src/algorithms/exact.py` y señalar cota FFD, búsqueda recursiva, poda por cantidad y simetría por espacios visitados.

## Contribuciones individuales y preguntas para la defensa

Completar esta matriz con el nombre y la contribución **real** de cada integrante antes de presentar. Cada persona debe poder mostrar la ruta y explicar una decisión propia.

| Integrante | Contribución técnica propia | Evidencia | Pregunta breve que debe poder responder |
|---|---|---|---|
| 1: __________ | __________ | __________ | ¿Por qué FFD da una cota superior válida? |
| 2: __________ | __________ | __________ | ¿Cuándo la poda de Branch and Bound es correcta? |
| 3: __________ | __________ | __________ | ¿Cómo se comprueba asignación única y capacidad? |
| 4: __________ | __________ | __________ | ¿Por qué los tiempos medidos no prueban la complejidad teórica? |

La ejecución real de la transferencia SFTP hacia los discos virtuales de EC2 se documentará solo cuando se conserven salida final, hashes y ocupación de ambos montajes.
