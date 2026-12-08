"""Genera la bitácora de integración (Validacion/BITACORA.md) a partir del historial de Git.

Uso (desde cualquier carpeta del repo):  python Backend/bitacora.py
Cada fila es un commit: fecha, versión, qué cambió (mensaje) y qué áreas tocó. Las columnas de contrato y pruebas
se completan a mano para los incrementos que lo ameriten (ver la sección de diferencias de contrato de INCIDENCIAS.md).
"""
import subprocess
from pathlib import Path

REPO = Path(__file__).parent.parent
OUT = REPO / "Validacion" / "BITACORA.md"


def git(*args):
    result = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise SystemExit("No se pudo ejecutar git: " + result.stderr.strip())
    return result.stdout


def main():
    raw = git("log", "--reverse", "--date=format:%Y-%m-%d %H:%M", "--format=@@%h|%ad|%an|%s", "--name-only")
    rows = []
    for block in raw.split("@@")[1:]:
        head, *files = block.strip().splitlines()
        short, date, author, subject = head.split("|", 3)
        names = [f for f in files if f.strip()]
        areas = sorted({f.split("/")[0] for f in names if "/" in f} | ({"(raíz)"} if any("/" not in f for f in names) else set()))
        rows.append((date, short, author, subject.replace("|", "/"), ", ".join(areas) or "-", len(names)))
    lines = [
        "# Bitácora de integración (generada desde el historial de Git)", "",
        f"Total de commits: {len(rows)}. Cada fila es una versión identificable; `git show <commit>` muestra su contenido.", "",
        "| Fecha | Versión | Autor | Cambio | Áreas | Archivos |", "|---|---|---|---|---|---|",
    ]
    lines += [f"| {d} | `{h}` | {a} | {s} | {ar} | {n} |" for d, h, a, s, ar, n in rows]
    authors = {}
    for _, _, a, *_ in rows:
        authors[a] = authors.get(a, 0) + 1
    lines += ["", "## Contribuciones (commits por autor)", ""] + [f"- {a}: {n}" for a, n in sorted(authors.items(), key=lambda x: -x[1])]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Escrito {OUT} con {len(rows)} commits.")


if __name__ == "__main__":
    main()
