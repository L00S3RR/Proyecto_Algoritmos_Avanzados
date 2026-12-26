"""Simulador local de empaquetamiento con ocupacion inicial."""
import itertools
import time
import math
import sys
from decimal import Decimal

def distribute(files, free, method, timeout=2):
    """Devuelve asignaciones por disco. Las capacidades libres pueden diferir."""
    files = sorted(files, key=lambda x: x[1], reverse=True)
    remaining = list(free)
    bins = [[] for _ in free]
    if method in ("FFD", "BFD"):
        for item in files:
            candidates = [i for i, space in enumerate(remaining) if space >= item[1]]
            if not candidates:
                raise ValueError(f"No hay espacio para {item[0]}")
            i = candidates[0] if method == "FFD" else min(candidates, key=lambda k: remaining[k])
            bins[i].append(item)
            remaining[i] -= item[1]
        return bins
    if not files:
        return bins
    if not free or max(free) <= 0 or sum(x[1] for x in files) > sum(free):
        raise ValueError("No hay espacio total suficiente")
    # Una solución voraz aporta una cota superior inicial.
    lower = math.ceil(sum(x[1] for x in files) / max(free))
    best = None
    best_used = len(free) + 1
    for heuristic in ("FFD", "BFD"):
        try:
            candidate = distribute(files, free, heuristic)
        except ValueError:
            continue
        count = sum(bool(b) for b in candidate)
        if count < best_used:
            best, best_used = candidate, count
    if best_used == lower:
        return best
    if len(files) >= sys.getrecursionlimit() - 50:
        raise ValueError("La búsqueda exacta supera el límite de recursión para esta cantidad de archivos")
    # Explora solo si todavía puede mejorar la solución conocida.
    deadline = time.monotonic() + timeout
    seen = set()
    def search(index):
        nonlocal best, best_used
        if best_used == lower:
            return
        if time.monotonic() > deadline:
            raise TimeoutError("La búsqueda exacta agotó su tiempo")
        used = sum(bool(b) for b in bins)
        if used >= best_used:
            return
        if index == len(files):
            best = [b.copy() for b in bins]
            best_used = used
            return
        key = (index, tuple(sorted((remaining[i], bool(bins[i])) for i in range(len(free)))))
        if key in seen:
            return
        seen.add(key)
        item = files[index]
        visited = set()
        # Prueba primero los discos que dejan menos espacio libre.
        candidates = sorted(range(len(free)), key=lambda i: (not bool(bins[i]), remaining[i]))
        for i in candidates:
            state = (remaining[i], bool(bins[i]))
            if remaining[i] >= item[1] and state not in visited:
                visited.add(state)
                bins[i].append(item)
                remaining[i] -= item[1]
                search(index + 1)
                remaining[i] += item[1]
                bins[i].pop()
    search(0)
    if best is None:
        raise ValueError("No existe una asignación factible")
    return best

