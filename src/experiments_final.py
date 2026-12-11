"""Barrido definitivo reproducible: calidad pequena y escala heuristica."""
import csv
import math
import platform
import random
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.algorithms.approximate import first_fit_decreasing, best_fit_decreasing
from src.algorithms.exact import bin_packing_exacto
from src.validation import validate_solution

CAPACITY = 100
SEEDS = (42, 43, 44, 45, 46)
SMALL = (6, 10, 14, 18)
SCALE = (100, 300, 1000)
REPETITIONS = 5
EXACT_TIMEOUT_S = 1.0
ALGORITHMS = {"FFD": first_fit_decreasing, "BFD": best_fit_decreasing,
              "Exacto": bin_packing_exacto}
OUT = ROOT / "results" / "final"


def instance(n, seed, distribution):
    rng = random.Random(seed * 1000003 + n)
    low, high = {"uniforme": (10, 90), "concentrada": (40, 60),
                 "cercana_capacidad": (70, 95)}[distribution]
    return [rng.randint(low, high) for _ in range(n)]


def measure(items, name, algorithm):
    times = []
    solution = None
    for _ in range(REPETITIONS):
        start = perf_counter()
        try:
            solution = (algorithm(items, CAPACITY, timeout_s=EXACT_TIMEOUT_S)
                        if name == "Exacto" else algorithm(items, CAPACITY))
        except TimeoutError:
            return "timeout", "", ""
        times.append(perf_counter() - start)
        valid, message = validate_solution(items, CAPACITY, solution)
        if not valid:
            raise RuntimeError(f"{name}: {message}")
    return "ok", len(solution), statistics.median(times)


def save_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def chart(summary):
    sizes = list(SMALL + SCALE)
    names = ("FFD", "BFD", "Exacto")
    colors = {"FFD": "#2563eb", "BFD": "#059669", "Exacto": "#dc2626"}
    values = [float(r["median_ms"]) for r in summary if r["median_ms"] != ""]
    low, high = min(values), max(values)
    loglow, loghigh = math.log10(low), math.log10(high)
    def x(n): return 100 + (math.log10(n) - math.log10(6)) / (math.log10(1000) - math.log10(6)) * 720
    def y(v): return 420 - (math.log10(v) - loglow) / (loghigh - loglow) * 330
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="950" height="540" viewBox="0 0 950 540">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<text x="475" y="30" text-anchor="middle" font-family="Arial" font-size="20">Tiempo mediano por tamaño (distribución uniforme)</text>',
           '<path d="M100 90V420H820" fill="none" stroke="#334155"/>',
           '<text x="460" y="495" text-anchor="middle" font-family="Arial">Archivos n (escala log)</text>',
           '<text transform="translate(25 255) rotate(-90)" text-anchor="middle" font-family="Arial">Milisegundos (escala log)</text>']
    for n in sizes:
        svg.append(f'<text x="{x(n):.1f}" y="445" text-anchor="middle" font-family="Arial" font-size="12">{n}</text>')
    for name in names:
        points = []
        for n in sizes:
            subset = [r for r in summary if r["n"] == n and r["algorithm"] == name and r["distribution"] == "uniforme"]
            if subset and subset[0]["median_ms"] != "":
                points.append((x(n), y(float(subset[0]["median_ms"]))))
        coords = " ".join(f"{xx:.1f},{yy:.1f}" for xx, yy in points)
        svg.append(f'<polyline points="{coords}" fill="none" stroke="{colors[name]}" stroke-width="2.5"/>')
        for xx, yy in points:
            svg.append(f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="4" fill="{colors[name]}"/>')
    for i, name in enumerate(names):
        xx = 310 + 130 * i
        svg.append(f'<line x1="{xx}" y1="470" x2="{xx+20}" y2="470" stroke="{colors[name]}" stroke-width="3"/><text x="{xx+26}" y="475" font-family="Arial" font-size="12">{name}</text>')
    svg.append('</svg>')
    (OUT / "tiempos.svg").write_text("\n".join(svg), encoding="utf-8")


def quality_chart(rows):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="720" height="330" viewBox="0 0 720 330">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<text x="360" y="30" text-anchor="middle" font-family="Arial" font-size="19">Brecha frente al exacto: 60 instancias pequeñas</text>']
    for i, name in enumerate(("FFD", "BFD")):
        group = [r for r in rows if r["algorithm"] == name and r["gap_vs_exact"] != ""]
        equal = sum(r["gap_vs_exact"] == 0 for r in group)
        worse = len(group) - equal
        y = 85 + i * 100
        svg.append(f'<text x="35" y="{y+23}" font-family="Arial" font-size="16">{name}</text>')
        svg.append(f'<rect x="100" y="{y}" width="{equal*8}" height="44" fill="#059669"/>')
        svg.append(f'<rect x="{100+equal*8}" y="{y}" width="{worse*8}" height="44" fill="#dc2626"/>')
        svg.append(f'<text x="590" y="{y+20}" font-family="Arial" font-size="13">igual: {equal}</text>')
        svg.append(f'<text x="590" y="{y+39}" font-family="Arial" font-size="13">+1 disco: {worse}</text>')
    svg.append('<text x="110" y="290" font-family="Arial" font-size="13" fill="#059669">Verde: igual al óptimo</text>')
    svg.append('<text x="370" y="290" font-family="Arial" font-size="13" fill="#dc2626">Rojo: un disco adicional</text>')
    svg.append('</svg>')
    (OUT / "calidad.svg").write_text("\n".join(svg), encoding="utf-8")


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    run_utc = datetime.now(timezone.utc).isoformat()
    for distribution in ("uniforme", "concentrada", "cercana_capacidad"):
        for n in SMALL + SCALE:
            for seed in SEEDS:
                items = instance(n, seed, distribution)
                current = []
                names = ("FFD", "BFD", "Exacto") if n in SMALL else ("FFD", "BFD")
                for name in names:
                    status, bins, median = measure(items, name, ALGORITHMS[name])
                    current.append({"distribution": distribution, "n": n, "seed": seed,
                                    "capacity": CAPACITY, "items": ";".join(map(str, items)),
                                    "algorithm": name, "status": status, "bins": bins,
                                    "median_s_5runs": f"{median:.9f}" if median != "" else "",
                                    "lower_bound": math.ceil(sum(items) / CAPACITY),
                                    "gap_vs_exact": "", "python": platform.python_version(),
                                    "os": platform.platform(), "run_utc": run_utc})
                if n in SMALL and current[-1]["status"] == "ok":
                    optimum = current[-1]["bins"]
                    for row in current:
                        if row["status"] == "ok":
                            row["gap_vs_exact"] = row["bins"] - optimum
                rows.extend(current)
    save_csv(OUT / "raw.csv", rows)
    summary = []
    for distribution in ("uniforme", "concentrada", "cercana_capacidad"):
        for n in SMALL + SCALE:
            for name in ALGORITHMS:
                group = [r for r in rows if r["distribution"] == distribution and r["n"] == n and r["algorithm"] == name]
                if not group:
                    continue
                valid = [r for r in group if r["status"] == "ok"]
                summary.append({"distribution": distribution, "n": n, "algorithm": name,
                                "instances": len(group), "completed": len(valid),
                                "timeouts": len(group) - len(valid),
                                "median_ms": f"{statistics.median(float(r['median_s_5runs']) * 1000 for r in valid):.6f}" if valid else "",
                                "mean_bins": f"{statistics.mean(int(r['bins']) for r in valid):.3f}" if valid else "",
                                "mean_gap_vs_exact": f"{statistics.mean(int(r['gap_vs_exact']) for r in valid if r['gap_vs_exact'] != ''):.3f}" if any(r['gap_vs_exact'] != '' for r in valid) else ""})
    save_csv(OUT / "summary.csv", summary)
    chart(summary)
    quality_chart(rows)
    print(f"{len(rows)} filas; {len(summary)} grupos; {sum(r['status'] == 'timeout' for r in rows)} timeout(s). Salida: {OUT}")
    return rows, summary


if __name__ == "__main__":
    run()
