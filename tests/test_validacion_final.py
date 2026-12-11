"""Pruebas finales de validación: casos básicos, límite, adversos, escala e integración (Avance 9)."""
import json
import pytest
from src.algorithms.approximate import first_fit_decreasing, best_fit_decreasing
from src.algorithms.exact import bin_packing_exacto
from src.experiments import ejecutar_instancia
from src.generator import generar_instancia
from src.main import main
from src.validation import validar_entrada, verificar_solucion


# ── 1. Casos básicos ──────────────────────────────────────────────────────────

@pytest.mark.parametrize('alg', [first_fit_decreasing, best_fit_decreasing, bin_packing_exacto])
def test_basico_instancia_estandar(alg):
    archivos = [7, 5, 3, 3, 2]
    capacidad = 10
    sol = alg(archivos, capacidad)
    assert verificar_solucion(archivos, capacidad, sol)
    assert len(sol) == 2


# ── 2. Casos límite ───────────────────────────────────────────────────────────

@pytest.mark.parametrize('alg', [first_fit_decreasing, best_fit_decreasing, bin_packing_exacto])
def test_limite_vacio_y_unitario(alg):
    assert alg([], 10) == []
    sol_uno = alg([10], 10)
    assert sol_uno == [[10]]
    assert verificar_solucion([10], 10, sol_uno)


@pytest.mark.parametrize('alg', [first_fit_decreasing, best_fit_decreasing, bin_packing_exacto])
def test_limite_todos_iguales_a_capacidad(alg):
    archivos = [100, 100, 100, 100]
    sol = alg(archivos, 100)
    assert len(sol) == 4
    assert verificar_solucion(archivos, 100, sol)


def test_limite_precision_flotante():
    # 0.1 + 0.2 + 0.7 == 1.0 en suma exacta (fsum), aunque 0.1 + 0.2 > 0.3 en binario
    archivos = [0.7, 0.2, 0.1]
    sol = bin_packing_exacto(archivos, 1.0)
    assert verificar_solucion(archivos, 1.0, sol)
    assert len(sol) == 1


@pytest.mark.parametrize('limite', [0, -0.5])
def test_limite_timeout_invalido(limite):
    with pytest.raises(ValueError):
        bin_packing_exacto([2, 3], 5, limite_segundos=limite)


# ── 3. Casos adversos ─────────────────────────────────────────────────────────

def test_adverso_contraejemplo_heuristicas():
    """FFD y BFD usan 3 discos; el algoritmo exacto certifica 2 discos (brecha 50%)."""
    archivos = [6, 5, 3, 2, 2, 2]
    capacidad = 10
    sol_ffd = first_fit_decreasing(archivos, capacidad)
    sol_bfd = best_fit_decreasing(archivos, capacidad)
    sol_opt = bin_packing_exacto(archivos, capacidad)

    assert verificar_solucion(archivos, capacidad, sol_ffd)
    assert verificar_solucion(archivos, capacidad, sol_bfd)
    assert verificar_solucion(archivos, capacidad, sol_opt)
    assert len(sol_ffd) == 3
    assert len(sol_bfd) == 3
    assert len(sol_opt) == 2


def test_adverso_instancia_dificil_timeout():
    """Instancia de 18 ítems sin ajuste perfecto que agota un timeout muy corto."""
    archivos = generar_instancia(18, 100, semilla=99, familia='uniforme')
    with pytest.raises(TimeoutError):
        bin_packing_exacto(archivos, 100, limite_segundos=1e-6)


# ── 4. Casos de escala ────────────────────────────────────────────────────────

@pytest.mark.parametrize('n', [1000, 3000])
@pytest.mark.parametrize('alg', [first_fit_decreasing, best_fit_decreasing])
def test_escala_heuristicas(n, alg):
    archivos = generar_instancia(n, 100, semilla=42, familia='uniforme')
    sol = alg(archivos, 100)
    assert verificar_solucion(archivos, 100, sol)
    assert len(sol) >= 1


def test_escala_omision_exacto_en_integracion():
    archivos = generar_instancia(50, 100, semilla=11, familia='uniforme')
    filas, soluciones = ejecutar_instancia(
        {'id': 'escala_50', 'capacidad': 100, 'archivos': archivos},
        exact_max=20,
        timeout=0.5,
    )
    estados = {f['algoritmo']: f['estado'] for f in filas}
    assert estados == {'FFD': 'ok', 'BFD': 'ok', 'Exacto': 'omitido_por_tamano'}
    assert 'FFD' in soluciones and 'BFD' in soluciones and 'Exacto' not in soluciones


# ── 5. Integración CLI y JSON ─────────────────────────────────────────────────

def test_integracion_cli_generada_y_archivo(tmp_path):
    salida_gen = tmp_path / 'gen'
    main(['--n', '30', '--capacidad', '100', '--semilla', '42', '--familia', 'pequenos', '--salida', str(salida_gen)])
    data = json.loads((salida_gen / 'ejecucion.json').read_text(encoding='utf-8'))
    assert data['entrada']['id'] == 'generada'
    assert len(data['metricas']) == 3
    assert data['metricas'][2]['estado'] == 'omitido_por_tamano'
