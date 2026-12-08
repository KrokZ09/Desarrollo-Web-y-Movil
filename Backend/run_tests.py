"""Corre las pruebas de cada servicio por separado y muestra un resumen.

Uso (desde la carpeta Backend, con el .venv activo):
    python run_tests.py              todos los servicios
    python run_tests.py gateway      solo uno

Por qué no se corre `pytest` una sola vez desde la raíz: los 8 servicios tienen archivos con el mismo
nombre (main.py, db.py...) y pytest, al mezclarlos en un solo proceso, usaría el módulo equivocado.
Aquí cada servicio se prueba en su propio proceso, dentro de su carpeta.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
SERVICES = ["inventory", "auth", "clients", "orders", "payments", "graphql", "gateway", "provider"]


def parse(output: str):
    """Devuelve (pasan, fallan) a partir de la última línea de resumen de pytest, o None si no hay."""
    summary = [line for line in output.strip().splitlines() if re.search(r"\b(passed|failed|error|errors)\b", line)]
    if not summary:
        return None
    last = summary[-1]
    count = lambda word: int(m.group(1)) if (m := re.search(rf"(\d+) {word}", last)) else 0
    return count("passed"), count("failed") + count("error")


def main():
    wanted = sys.argv[1:] or SERVICES
    unknown = [s for s in wanted if s not in SERVICES]
    if unknown:
        print("Servicio desconocido: " + ", ".join(unknown) + ". Opciones: " + ", ".join(SERVICES))
        sys.exit(2)

    total_ok = total_bad = 0
    problems = []
    for service in wanted:
        folder = ROOT / service
        if not folder.is_dir():
            print(f"  FALTA  {service:<10} no existe la carpeta")
            problems.append(service)
            continue
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=short"], cwd=folder, capture_output=True, text=True
        )
        parsed = parse(result.stdout + result.stderr)
        if parsed is None:
            print(f"  ERROR  {service:<10} pytest no pudo ejecutarse")
            print("\n".join("         " + line for line in (result.stdout + result.stderr).strip().splitlines()[-8:]))
            problems.append(service)
            continue
        ok, bad = parsed
        total_ok += ok
        total_bad += bad
        if bad or result.returncode != 0:
            print(f"  FALLA  {service:<10} {bad} fallan, {ok} pasan")
            print("\n".join("         " + line for line in result.stdout.strip().splitlines()[-15:]))
            problems.append(service)
        else:
            print(f"  OK     {service:<10} {ok} pruebas")

    print(f"\nTotal: {total_ok + total_bad} pruebas, {total_ok} pasan, {total_bad} fallan.")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
