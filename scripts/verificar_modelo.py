"""Verificación reproducible del modelo matemático y correspondencia con el código (Avance 8)."""
import json
import math
from collections import Counter
from pathlib import Path
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.algorithms.approximate import first_fit_decreasing, best_fit_decreasing
from src.algorithms.exact import bin_packing_exacto
from src.validation import validar_entrada, verificar_solucion


def reconstruir_variables_modelo(archivos: list, capacidad: float, solucion: list) -> dict:
    """Reconstruye las variables de decisión x_{i,j} e y_j y verifica cada restricción."""
    n = len(archivos)
    m = len(solucion)
    cargas = [math.fsum(d) for d in solucion]
    y = [1 if len(d) > 0 else 0 for d in solucion]

    # Asignar cada ítem original i a un único disco j respetando multiplicidades
    disponibles = [list(d) for d in solucion]
    asignacion_item_a_disco = []
    x = [[0] * m for _ in range(n)]
    for i, s_i in enumerate(archivos):
        asignado = False
        for j in range(m):
            if s_i in disponibles[j]:
                disponibles[j].remove(s_i)
                x[i][j] = 1
                asignacion_item_a_disco.append(j)
                asignado = True
                break
        if not asignado:
            raise AssertionError(f"El archivo {i} (tamaño {s_i}) no fue asignado.")

    # Verificación explícita de restricciones del modelo
    restriccion_particion = all(sum(x[i][j] for j in range(m)) == 1 for i in range(n))
    restriccion_capacidad = all(
        math.fsum(archivos[i] * x[i][j] for i in range(n)) <= capacidad * y[j] + 1e-12
        for j in range(m)
    )
    restriccion_no_vacio = all(sum(x[i][j] for i in range(n)) >= 1 for j in range(m))
    conservacion_multiconjunto = Counter(x_val for d in solucion for x_val in d) == Counter(archivos)

    cota_inferior = math.ceil(math.fsum(archivos) / capacidad) if capacidad > 0 else 0
    funcion_objetivo = sum(y)

    return {
        "n": n,
        "capacidad": capacidad,
        "cota_inferior_L1": cota_inferior,
        "funcion_objetivo_Z": funcion_objetivo,
        "y": y,
        "cargas_por_disco": cargas,
        "asignacion_item_a_disco": asignacion_item_a_disco,
        "restricciones": {
            "particion_unica": restriccion_particion,
            "capacidad_respetada": restriccion_capacidad,
            "discos_no_vacios": restriccion_no_vacio,
            "conservacion_multiplicidades": conservacion_multiconjunto,
        },
    }


def medir_poda_exacto(archivos: list, capacidad: float) -> dict:
    """Instrumenta el árbol de búsqueda exacta para cuantificar el efecto de la poda por simetría."""
    orden = sorted(archivos, reverse=True)

    def contar_nodos(usar_simetria: bool) -> dict:
        mejor = first_fit_decreasing(orden, capacidad)
        discos, cargas = [], []
        nodos = 0
        podas_incumbente = 0
        podas_simetria = 0

        def buscar(idx: int) -> None:
            nonlocal mejor, nodos, podas_incumbente, podas_simetria
            nodos += 1
            if idx == len(orden):
                if len(discos) < len(mejor):
                    mejor = [d[:] for d in discos]
                return
            if len(discos) >= len(mejor):
                podas_incumbente += 1
                return
            archivo = orden[idx]
            vistas = set()
            for i in range(len(discos)):
                if usar_simetria and cargas[i] in vistas:
                    podas_simetria += 1
                    continue
                vistas.add(cargas[i])
                if cargas[i] + archivo <= capacidad:
                    anterior = cargas[i]
                    discos[i].append(archivo)
                    cargas[i] += archivo
                    buscar(idx + 1)
                    cargas[i] = anterior
                    discos[i].pop()
            if len(discos) + 1 < len(mejor):
                discos.append([archivo])
                cargas.append(archivo)
                buscar(idx + 1)
                cargas.pop()
                discos.pop()
            else:
                podas_incumbente += 1

        buscar(0)
        return {
            "optimo_discos": len(mejor),
            "solucion": mejor,
            "nodos_visitados": nodos,
            "podas_incumbente": podas_incumbente,
            "podas_simetria": podas_simetria,
        }

    return {
        "con_poda_simetria": contar_nodos(True),
        "sin_poda_simetria": contar_nodos(False),
    }


def main() -> None:
    instancias = [
        {"id": "contraejemplo", "capacidad": 10, "archivos": [6, 5, 3, 2, 2, 2]},
        {"id": "demostracion", "capacidad": 5, "archivos": [4, 3, 2.5, 2, 1.5, 1]},
    ]
    reporte = {"instancias": []}

    for inst in instancias:
        archivos = inst["archivos"]
        capacidad = inst["capacidad"]
        validar_entrada(archivos, capacidad)

        resultados_alg = {}
        for nombre, fn in [
            ("FFD", first_fit_decreasing),
            ("BFD", best_fit_decreasing),
            ("Exacto", bin_packing_exacto),
        ]:
            sol = fn(archivos, capacidad)
            verificar_solucion(archivos, capacidad, sol)
            resultados_alg[nombre] = {
                "solucion": sol,
                "modelo": reconstruir_variables_modelo(archivos, capacidad, sol),
            }

        reporte["instancias"].append({
            "id": inst["id"],
            "entrada": inst,
            "algoritmos": resultados_alg,
            "analisis_poda_exacto": medir_poda_exacto(archivos, capacidad),
        })

    salida = Path("results/avance8/correspondencia_modelo.json")
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(reporte, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Correspondencia del modelo verificada y guardada en {salida}")


if __name__ == "__main__":
    main()
