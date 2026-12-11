"""Protocolo experimental definitivo y generación de gráficos reproducibles (Avance 10)."""
import csv
import json
import math
import os
import platform
import statistics
import sys
import tempfile
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.algorithms.approximate import first_fit_decreasing, best_fit_decreasing
from src.algorithms.exact import bin_packing_exacto
from src.generator import generar_instancia
from src.validation import validar_entrada, verificar_solucion

ALGORITMOS = {
    'FFD': first_fit_decreasing,
    'BFD': best_fit_decreasing,
    'Exacto': bin_packing_exacto,
}


def generar_adversaria(n: int, capacidad: int = 100) -> list:
    """Genera una instancia adversaria basada en bloques [0.6C, 0.5C, 0.3C, 0.2C, 0.2C, 0.2C]."""
    bloque = [60, 50, 30, 20, 20, 20] if capacidad == 100 else [
        int(0.6 * capacidad), int(0.5 * capacidad), int(0.3 * capacidad),
        int(0.2 * capacidad), int(0.2 * capacidad), int(0.2 * capacidad)
    ]
    items = (bloque * ((n // len(bloque)) + 1))[:n]
    return items


def medir_instancia(data: dict, repeticion: int, exact_max: int, timeout: float, warmup: bool = False) -> tuple[list, dict]:
    archivos, capacidad = data['archivos'], data['capacidad']
    validar_entrada(archivos, capacidad)
    filas, soluciones = [], {}
    cota_inf = math.ceil(math.fsum(archivos) / capacidad) if capacidad > 0 else 0

    for nombre, algoritmo in ALGORITMOS.items():
        fila = dict(
            instancia=data.get('id', 'manual'),
            familia=data.get('familia', 'manual'),
            semilla=data.get('semilla', ''),
            n=len(archivos),
            capacidad=capacidad,
            repeticion=repeticion,
            algoritmo=nombre,
            estado='ok',
            tiempo_ms=None,
            memoria_kib=None,
            discos=None,
            cota_inferior=cota_inf,
            desperdicio=None,
            utilizacion=None,
            brecha_opt_pct=None,
            verificado=False,
        )
        if nombre == 'Exacto' and len(archivos) > exact_max:
            fila['estado'] = 'omitido_por_tamano'
            filas.append(fila)
            continue

        kwargs = {'limite_segundos': timeout} if nombre == 'Exacto' else {}

        if warmup:
            try:
                algoritmo(archivos, capacidad, **kwargs)
            except TimeoutError:
                pass

        inicio = perf_counter_ns()
        try:
            solucion = algoritmo(archivos, capacidad, **kwargs)
            fila['tiempo_ms'] = (perf_counter_ns() - inicio) / 1e6
            verificar_solucion(archivos, capacidad, solucion)

            tracemalloc.start()
            try:
                algoritmo(archivos, capacidad, **kwargs)
                fila['memoria_kib'] = tracemalloc.get_traced_memory()[1] / 1024
            except TimeoutError:
                pass
            finally:
                tracemalloc.stop()

            k = len(solucion)
            suma = math.fsum(archivos)
            fila.update(
                discos=k,
                desperdicio=k * capacidad - suma,
                utilizacion=suma / (k * capacidad) if k else 1.0,
                verificado=True,
            )
            soluciones[nombre] = solucion
        except TimeoutError:
            fila.update(estado='limite_de_tiempo', tiempo_ms=(perf_counter_ns() - inicio) / 1e6)
        filas.append(fila)

    if 'Exacto' in soluciones:
        opt = len(soluciones['Exacto'])
        for fila in filas:
            if fila['estado'] == 'ok':
                fila['brecha_opt_pct'] = 100.0 * (fila['discos'] - opt) / opt if opt else 0.0
    return filas, soluciones


def resumir_definitivo(filas: list) -> list:
    grupos = {}
    for fila in filas:
        grupos.setdefault((fila['familia'], fila['n'], fila['algoritmo']), []).append(fila)

    resumen = []
    for (familia, n, algoritmo), grupo in sorted(grupos.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        ok = [f for f in grupo if f['estado'] == 'ok']

        def media(campo):
            vals = [f[campo] for f in ok if f[campo] is not None]
            return statistics.mean(vals) if vals else None

        tiempos = sorted(f['tiempo_ms'] for f in ok if f['tiempo_ms'] is not None)
        iqr = None
        if len(tiempos) >= 4:
            q = statistics.quantiles(tiempos, n=4)
            iqr = q[2] - q[0]
        elif len(tiempos) >= 2:
            iqr = tiempos[-1] - tiempos[0]

        resumen.append(dict(
            familia=familia,
            n=n,
            algoritmo=algoritmo,
            ejecuciones=len(grupo),
            correctas=len(ok),
            limites=sum(f['estado'] == 'limite_de_tiempo' for f in grupo),
            omitidas=sum(f['estado'] == 'omitido_por_tamano' for f in grupo),
            tiempo_mediana_ms=statistics.median(tiempos) if tiempos else None,
            tiempo_iqr_ms=iqr,
            tiempo_min_ms=min(tiempos) if tiempos else None,
            tiempo_max_ms=max(tiempos) if tiempos else None,
            memoria_media_kib=media('memoria_kib'),
            discos_media=media('discos'),
            utilizacion_media=media('utilizacion'),
            brecha_media_pct=media('brecha_opt_pct'),
        ))
    return resumen


def guardar_csv(ruta: Path, filas: list) -> None:
    if not filas:
        return
    with ruta.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def graficar_definitivo(resumen: list, carpeta: Path) -> None:
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "binpacking-matplotlib"))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    colores = {'FFD': '#1f77b4', 'BFD': '#2ca02c', 'Exacto': '#d62728'}
    marcadores = {'FFD': 'o', 'BFD': 's', 'Exacto': '^'}

    # 1. Tiempos log-log con referencias teóricas O(n log n) y O(n^2)
    familias = ['uniforme', 'pequenos', 'grandes', 'adversaria']
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    for ax, fam in zip(axes.flat, familias):
        for alg in ALGORITMOS:
            datos = sorted(
                [r for r in resumen if r['familia'] == fam and r['algoritmo'] == alg and r['tiempo_mediana_ms'] is not None],
                key=lambda r: r['n'],
            )
            if datos:
                ns = [r['n'] for r in datos]
                ts = [r['tiempo_mediana_ms'] for r in datos]
                ax.plot(ns, ts, marker=marcadores[alg], color=colores[alg], linewidth=1.8, markersize=5, label=alg)

        # Curvas de referencia escaladas al punto n=100 de FFD
        ref_ffd = [r for r in resumen if r['familia'] == fam and r['algoritmo'] == 'FFD' and r['n'] == 100 and r['tiempo_mediana_ms']]
        if ref_ffd:
            t100 = ref_ffd[0]['tiempo_mediana_ms']
            ns_ref = [8, 20, 100, 300, 1000, 2000]
            ref_nlogn = [t100 * (x * math.log2(x)) / (100 * math.log2(100)) for x in ns_ref]
            ref_n2 = [t100 * (x ** 2) / (100 ** 2) for x in ns_ref]
            ax.plot(ns_ref, ref_nlogn, '--', color='#7f7f7f', alpha=0.65, linewidth=1.1, label='Ref. O(n log n)')
            ax.plot(ns_ref, ref_n2, ':', color='#444444', alpha=0.65, linewidth=1.2, label='Ref. O(n²)')

        ax.set(xscale='log', yscale='log', xlabel='Número de archivos (n)', ylabel='Mediana de tiempo (ms)', title=f'Familia: {fam}')
        ax.grid(True, which='both', alpha=0.25)
        ax.legend(fontsize=8)

    fig.suptitle('Escalabilidad temporal: FFD, BFD y Exacto vs. referencias teóricas', fontsize=12, fontweight='bold')
    fig.tight_layout()
    fig.savefig(carpeta / 'tiempos_definitivo.png', dpi=200)
    plt.close(fig)

    # 2. Calidad: Utilización media y Brecha de optimalidad
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    x_pos = list(range(len(familias)))
    ancho = 0.25
    for idx, alg in enumerate(['FFD', 'BFD', 'Exacto']):
        utils = []
        for fam in familias:
            vals = [r['utilizacion_media'] * 100 for r in resumen if r['familia'] == fam and r['algoritmo'] == alg and r['utilizacion_media'] is not None]
            utils.append(statistics.mean(vals) if vals else 0.0)
        ax1.bar([p + (idx - 1) * ancho for p in x_pos], utils, width=ancho, color=colores[alg], label=alg)
    ax1.set_xticks(x_pos)
    ax1.set_xticklabels(familias)
    ax1.set(ylabel='Utilización media (%)', title='Utilización promedio por familia', ylim=(50, 105))
    ax1.grid(axis='y', alpha=0.25)
    ax1.legend()

    for idx, alg in enumerate(['FFD', 'BFD']):
        brechas = []
        for fam in familias:
            vals = [r['brecha_media_pct'] for r in resumen if r['familia'] == fam and r['algoritmo'] == alg and r['brecha_media_pct'] is not None]
            brechas.append(statistics.mean(vals) if vals else 0.0)
        ax2.bar([p + (idx - 0.5) * 0.35 for p in x_pos], brechas, width=0.35, color=colores[alg], label=alg)
    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(familias)
    ax2.set(ylabel='Brecha respecto al óptimo (%)', title='Brecha de optimalidad media (instancias certificadas n ≤ 20)')
    ax2.grid(axis='y', alpha=0.25)
    ax2.legend()

    fig.tight_layout()
    fig.savefig(carpeta / 'calidad_definitivo.png', dpi=200)
    plt.close(fig)

    # 3. Memoria pico Python (tracemalloc)
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    for alg in ALGORITMOS:
        por_n = {}
        for r in resumen:
            if r['familia'] in familias and r['algoritmo'] == alg and r['memoria_media_kib'] is not None:
                por_n.setdefault(r['n'], []).append(r['memoria_media_kib'])
        ns = sorted(por_n)
        mems = [statistics.mean(por_n[n]) for n in ns]
        ax.plot(ns, mems, marker=marcadores[alg], color=colores[alg], linewidth=1.8, label=alg)
    ax.set(xscale='log', yscale='log', xlabel='Número de archivos (n)', ylabel='Memoria pico Python (KiB)',
           title='Consumo de memoria pico (tracemalloc) según tamaño n')
    ax.grid(True, which='both', alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(carpeta / 'memoria_definitivo.png', dpi=200)
    plt.close(fig)


def main() -> None:
    carpeta = Path('results/definitivo')
    carpeta.mkdir(parents=True, exist_ok=True)
    tamanos = (8, 12, 16, 20, 50, 100, 300, 1000, 2000)
    semillas = (11, 42, 99, 123, 256)
    repeticiones = 5
    exact_max = 20
    timeout = 0.5

    instancias = []
    for fam in ('uniforme', 'pequenos', 'grandes'):
        for n in tamanos:
            for sem in semillas:
                instancias.append(dict(
                    id=f'{fam}_{n}_{sem}', familia=fam, semilla=sem,
                    capacidad=100, archivos=generar_instancia(n, 100, sem, fam)
                ))
    for n in tamanos:
        instancias.append(dict(
            id=f'adversaria_{n}', familia='adversaria', semilla=0,
            capacidad=100, archivos=generar_adversaria(n, 100)
        ))
    instancias.extend([
        dict(id='contraejemplo', familia='contraejemplo', semilla='', capacidad=10, archivos=[6, 5, 3, 2, 2, 2]),
        dict(id='vacia', familia='vacia', semilla='', capacidad=10, archivos=[]),
        dict(id='decimales', familia='decimales', semilla='', capacidad=5, archivos=[4, 3, 2.5, 2, 1.5, 1]),
    ])

    todas, evidencia = [], []
    for data in instancias:
        for rep in range(repeticiones):
            filas, soluciones = medir_instancia(data, rep, exact_max, timeout, warmup=(rep == 0))
            todas.extend(filas)
            if rep == 0:
                evidencia.append(dict(instancia=data['id'], soluciones=soluciones))

    resumen = resumir_definitivo(todas)
    guardar_csv(carpeta / 'metricas.csv', todas)
    guardar_csv(carpeta / 'resumen.csv', resumen)

    entorno = dict(
        fecha_utc=datetime.now(timezone.utc).isoformat(),
        python=sys.version,
        plataforma=platform.platform(),
        procesador=platform.processor(),
        tamanos=list(tamanos),
        semillas=list(semillas),
        repeticiones=repeticiones,
        exact_max=exact_max,
        timeout=timeout,
        warmup=True,
        total_instancias=len(instancias),
        total_registros=len(todas),
        medicion='Tiempo con perf_counter_ns tras 1 corrida de calentamiento; memoria pico Python con tracemalloc en corrida separada',
    )
    for nombre, contenido in [('instancias.json', instancias), ('soluciones.json', evidencia), ('entorno.json', entorno)]:
        (carpeta / nombre).write_text(json.dumps(contenido, ensure_ascii=False, indent=2), encoding='utf-8')

    graficar_definitivo(resumen, carpeta)
    print(f'Experimentos definitivos completados: {len(todas)} registros en {carpeta}')


if __name__ == '__main__':
    main()
