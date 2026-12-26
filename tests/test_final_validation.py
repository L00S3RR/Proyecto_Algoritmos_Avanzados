"""Validacion final independiente y casos de escala."""
import random
import unittest

from src.algorithms.approximate import first_fit_decreasing, best_fit_decreasing
from src.algorithms.exact import bin_packing_exacto
from src.validation import validate_solution


def referencia_exhaustiva(items, capacity):
    """Enumeracion independiente de asignaciones para n pequeno."""
    best = len(items)
    loads = []

    def search(index):
        nonlocal best
        if index == len(items):
            best = min(best, len(loads))
            return
        if len(loads) >= best:
            return
        value = items[index]
        for i in range(len(loads)):
            if loads[i] + value <= capacity:
                loads[i] += value
                search(index + 1)
                loads[i] -= value
        loads.append(value)
        search(index + 1)
        loads.pop()

    if not items:
        return 0
    search(0)
    return best


class TestValidacionFinal(unittest.TestCase):
    def test_exactitud_frente_a_enumeracion_independiente(self):
        for seed in range(10):
            items = [random.Random(seed * 100 + i).randint(1, 10) for i in range(7)]
            with self.subTest(seed=seed):
                expected = referencia_exhaustiva(items, 10)
                exact = bin_packing_exacto(items, 10, timeout_s=2)
                self.assertEqual(len(exact), expected)
                self.assertTrue(validate_solution(items, 10, exact)[0])

    def test_heuristicas_nunca_mejoran_optimo(self):
        items = [6, 6, 4, 4]
        optimum = len(bin_packing_exacto(items, 10))
        for algorithm in (first_fit_decreasing, best_fit_decreasing):
            solution = algorithm(items, 10)
            self.assertGreaterEqual(len(solution), optimum)
            self.assertTrue(validate_solution(items, 10, solution)[0])

    def test_limite_y_entradas_invalidas_para_todos(self):
        for algorithm in (first_fit_decreasing, best_fit_decreasing, bin_packing_exacto):
            with self.subTest(algorithm=algorithm.__name__):
                self.assertEqual(algorithm([], 10), [])
                self.assertEqual(len(algorithm([10, 10], 10)), 2)
                for items, capacity in (([11], 10), ([0], 10), ([1], 0)):
                    with self.assertRaises(ValueError):
                        algorithm(items, capacity)

    def test_escala_heuristicas(self):
        items = [random.Random(i).randint(1, 100) for i in range(1000)]
        for algorithm in (first_fit_decreasing, best_fit_decreasing):
            solution = algorithm(items, 100)
            self.assertTrue(validate_solution(items, 100, solution)[0])
            self.assertGreaterEqual(len(solution), (sum(items) + 99) // 100)


if __name__ == "__main__":
    unittest.main()
