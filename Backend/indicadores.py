"""Calcula los indicadores de la validación a partir de Validacion/ejecuciones.csv.

Uso (desde la carpeta Backend):  python indicadores.py
El CSV tiene: ejecucion,prueba,estado,nota   (estado: aprobada | fallida | bloqueada | no_ejecutada)
Reglas de consolidación (fijadas ANTES de ejecutar, ver Validacion/PLAN.md sección 9):
  - una prueba distinta es "aprobada" solo si aprobó en TODAS las ejecuciones planificadas para ella;
  - si falló en alguna ejecución (incluida una intermitencia), cuenta como "fallida";
  - si no falló pero le falta alguna ejecución aprobada, queda "bloqueada" o "no_ejecutada" según corresponda.
"""
import csv
from pathlib import Path

CSV = Path(__file__).parent.parent / "Validacion" / "ejecuciones.csv"
OUT = Path(__file__).parent.parent / "Validacion" / "indicadores.txt"

# prueba -> ejecuciones planificadas, y tipo (ui = recorre el frontend; control = automatizada por API)
PLAN = {
    **{p: (["RUN01", "RUN02"], "ui") for p in ["P01", "P02", "P03", "P04", "P05", "P06", "P07"]},
    "C01": (["RUN03"], "control"),
    "C02": (["RUN03"], "control"),
}
# requisito -> pruebas que lo sustentan
REQUISITOS = {
    "R01": ["P05", "P07"], "R02": ["P01"], "R03": ["P01", "P04"], "R04": ["P01"], "R05": ["P01"], "R06": ["P03"],
    "R07": ["C02"], "R08": ["P01", "P02"], "R09": ["P05"], "R10": ["P05"], "R11": ["P03", "C02"],
    "R12": ["P03", "P04", "P06", "C02"],
}
VALID = {"aprobada", "fallida", "bloqueada", "no_ejecutada"}


def pct(a, b):
    return "no calculable (denominador 0)" if b == 0 else f"{100 * a / b:.1f} %"


def main():
    results = {}
    with open(CSV, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            state = row["estado"].strip()
            if state not in VALID:
                raise SystemExit(f"Estado inválido {state!r} en {row['ejecucion']}/{row['prueba']}. Usa: {', '.join(sorted(VALID))}")
            results.setdefault(row["prueba"], {})[row["ejecucion"]] = state

    consolidated = {}
    for test, (runs, _) in PLAN.items():
        states = [results.get(test, {}).get(r, "no_ejecutada") for r in runs]
        if "fallida" in states:
            consolidated[test] = "fallida"
        elif all(s == "aprobada" for s in states):
            consolidated[test] = "aprobada"
        elif "bloqueada" in states:
            consolidated[test] = "bloqueada"
        else:
            consolidated[test] = "no_ejecutada"

    total = len(PLAN)
    count = lambda s: sum(1 for v in consolidated.values() if v == s)
    ran = count("aprobada") + count("fallida")

    demonstrated, partial = [], []
    for req, tests in REQUISITOS.items():
        all_pass = all(consolidated[t] == "aprobada" for t in tests)
        has_ui = any(PLAN[t][1] == "ui" for t in tests)
        (demonstrated if all_pass and has_ui else partial).append(req)

    lines = ["INDICADORES DE LA VALIDACIÓN", "",
             f"Pruebas planificadas (distintas): {total}",
             f"  aprobadas: {count('aprobada')} | fallidas: {count('fallida')} | bloqueadas: {count('bloqueada')} | no ejecutadas: {count('no_ejecutada')}",
             "", "Detalle por ejecución (ejecución -> estado):"]
    for test in PLAN:
        lines.append(f"  {test}: " + ", ".join(f"{r}={results.get(test, {}).get(r, 'no_ejecutada')}" for r in PLAN[test][0]) + f"  => {consolidated[test]}")
    lines += ["",
              f"Cobertura del diseño:   {len(REQUISITOS)}/{len(REQUISITOS)} requisitos con criterios y pruebas = {pct(len(REQUISITOS), len(REQUISITOS))} (mide planificación, no logro)",
              f"Ejecución del plan:     {ran}/{total} pruebas con resultado aprobado o fallido = {pct(ran, total)}",
              f"Aprobación observada:   {count('aprobada')}/{ran} pruebas distintas aprobadas / ejecutadas = {pct(count('aprobada'), ran)}",
              f"Logro demostrado:       {len(demonstrated)}/{len(REQUISITOS)} requisitos con evidencia suficiente = {pct(len(demonstrated), len(REQUISITOS))}",
              f"  demostrados: {', '.join(demonstrated) or '(ninguno)'}",
              f"  parciales o no demostrados: {', '.join(partial) or '(ninguno)'}",
              "", "Los porcentajes no equivalen a probabilidad de éxito en producción."]
    text = "\n".join(lines)
    print(text)
    OUT.write_text(text + "\n", encoding="utf-8")
    print(f"\nGuardado en {OUT}")


if __name__ == "__main__":
    main()
