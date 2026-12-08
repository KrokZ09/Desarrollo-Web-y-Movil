"""Prueba de carga simple: varios clientes en paralelo piden una URL durante unos segundos.

Uso (con run_all.py corriendo, desde la carpeta Backend):
    python load_test.py --concurrency 20 --seconds 20 --label "descripción del escenario"
Con --pausa N cada cliente espera, en promedio, N segundos entre solicitudes (entre 0,5 N y 1,5 N)
y arranca en un momento al azar: simula visitantes reales, que no llegan todos a la vez.
Sin --pausa, cada cliente pide sin descanso (prueba de saturación, mucho más exigente).

Igual que un navegador, si el servidor cerró una conexión inactiva, el cliente reintenta UNA vez
en una conexión nueva y lo cuenta aparte ("reconexiones"); no lo cuenta como error.

Solo usa la biblioteca estándar de Python. Si instalas psutil (pip install psutil),
también mide CPU y memoria de los servicios. Los resultados se agregan a load_results.txt.

Limitación: el generador de carga corre en el mismo equipo que los servicios,
así que comparte CPU con ellos. Los números describen ESTE equipo, no un servidor real.
"""
import argparse
import http.client
import os
import platform
import random
import threading
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

try:
    import psutil
except ImportError:
    psutil = None

ROOT = Path(__file__).parent
# Errores que aparecen cuando el servidor ya cerró una conexión que el cliente creía abierta
STALE = (ConnectionError, http.client.BadStatusLine, http.client.CannotSendRequest)


def worker(parsed, stop_at, results, lock, pause):
    path = parsed.path + ("?" + parsed.query if parsed.query else "")

    def connect():
        return http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=10)

    def once(conn):
        conn.request("GET", path)
        response = conn.getresponse()
        response.read()
        return response.status

    if pause:  # arranque escalonado: los visitantes reales no llegan todos juntos
        time.sleep(min(random.uniform(0, pause), max(0.0, stop_at - time.perf_counter())))

    conn, fresh, local = connect(), True, []
    while time.perf_counter() < stop_at:
        start = time.perf_counter()
        code, retried, error = 0, False, None
        try:
            code = once(conn)
        except STALE as exc:
            if fresh:
                error = type(exc).__name__
            else:  # conexión reutilizada que el servidor ya cerró: se reintenta una vez
                conn.close()
                conn, retried = connect(), True
                try:
                    code = once(conn)
                except Exception as exc2:
                    error = type(exc2).__name__
        except Exception as exc:
            error = type(exc).__name__
        if error:
            conn.close()
            conn, fresh = connect(), True
        else:
            fresh = False
        local.append(((time.perf_counter() - start) * 1000, code, retried, error))
        if pause:
            time.sleep(min(random.uniform(0.5 * pause, 1.5 * pause), max(0.0, stop_at - time.perf_counter())))
    conn.close()
    with lock:
        results.extend(local)


def sample_resources(stop_event, samples):
    """Suma CPU y memoria de los procesos uvicorn (los servicios) cada segundo."""
    procs = [p for p in psutil.process_iter(["cmdline"]) if "uvicorn" in " ".join(p.info["cmdline"] or [])]
    for p in procs:
        p.cpu_percent(None)  # la primera lectura solo inicializa el contador
    while not stop_event.wait(1.0):
        cpu = rss = 0.0
        for p in procs:
            try:
                cpu += p.cpu_percent(None)
                rss += p.memory_info().rss
            except psutil.Error:
                pass
        samples.append((cpu, rss / 1024 / 1024))


def percentile(sorted_values, q):
    return sorted_values[min(len(sorted_values) - 1, int(q * (len(sorted_values) - 1)))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000/api/v1/products")
    ap.add_argument("--concurrency", type=int, default=20)
    ap.add_argument("--seconds", type=int, default=20)
    ap.add_argument("--pausa", type=float, default=0.0, help="segundos promedio de espera de cada cliente entre solicitudes")
    ap.add_argument("--label", default="sin descripción")
    ap.add_argument("--objetivo-p95", type=float, default=300.0, help="ms")
    ap.add_argument("--objetivo-errores", type=float, default=1.0, help="porcentaje máximo")
    args = ap.parse_args()
    parsed = urlparse(args.url)

    results, lock = [], threading.Lock()
    stop_at = time.perf_counter() + args.seconds
    stop_event, samples = threading.Event(), []
    if psutil:
        threading.Thread(target=sample_resources, args=(stop_event, samples), daemon=True).start()

    started = time.perf_counter()
    threads = [
        threading.Thread(target=worker, args=(parsed, stop_at, results, lock, args.pausa))
        for _ in range(args.concurrency)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.perf_counter() - started
    stop_event.set()

    total = len(results)
    ok = sorted(ms for ms, code, _, _ in results if 200 <= code < 300)
    limited = sum(1 for _, code, _, _ in results if code == 429)
    others = total - len(ok) - limited
    retries = sum(1 for _, _, retried, _ in results if retried)
    error_pct = 100.0 * (total - len(ok)) / total if total else 100.0
    detail = Counter(error or f"HTTP {code}" for _, code, _, error in results if not 200 <= code < 300 and code != 429)

    lines = [
        f"=== {args.label} | {datetime.now().isoformat(timespec='seconds')} ===",
        f"Entorno: {platform.platform()} | {os.cpu_count()} CPU lógicas | Python {platform.python_version()}",
        f"Carga: {args.concurrency} clientes en paralelo durante {args.seconds} s sobre GET {parsed.path}"
        + (f", con pausa media de {args.pausa:g} s entre solicitudes y arranque escalonado" if args.pausa else ", sin pausas (saturación)"),
        f"Solicitudes: {total} (correctas {len(ok)}, rechazadas por límite 429: {limited}, otros errores: {others})",
    ]
    if detail:
        lines.append("Detalle de otros errores: " + ", ".join(f"{k}: {v}" for k, v in detail.items()))
    if retries:
        lines.append(f"Reconexiones (el servidor había cerrado una conexión inactiva y el cliente reintentó una vez): {retries}")
    lines.append(f"Throughput: {len(ok) / elapsed:.1f} respuestas correctas/s")
    if ok:
        lines.append(
            f"Latencia de las correctas (ms): p50 {percentile(ok, .50):.1f} | p95 {percentile(ok, .95):.1f} | "
            f"p99 {percentile(ok, .99):.1f} | máx {ok[-1]:.1f}"
        )
    if samples:
        lines.append(
            f"Servicios (uvicorn): CPU media {sum(s[0] for s in samples) / len(samples):.0f} % de un núcleo "
            f"(máx {max(s[0] for s in samples):.0f} %) | memoria máx {max(s[1] for s in samples):.0f} MB"
        )
    else:
        lines.append("CPU y memoria: no medidas (instala psutil para medirlas)")
    if ok:
        p95 = percentile(ok, .95)
        meets = p95 <= args.objetivo_p95 and error_pct <= args.objetivo_errores
        lines.append(
            f"Objetivo (p95 <= {args.objetivo_p95:.0f} ms y errores <= {args.objetivo_errores}%): "
            f"{'CUMPLE' if meets else 'NO CUMPLE'} (p95 {p95:.1f} ms, errores {error_pct:.1f}%)"
        )
    text = "\n".join(lines)
    print(text)
    with open(ROOT / "load_results.txt", "a", encoding="utf-8") as f:
        f.write(text + "\n\n")
    print("\nResultado agregado a load_results.txt")


if __name__ == "__main__":
    main()
