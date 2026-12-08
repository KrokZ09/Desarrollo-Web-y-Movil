"""Escribe en la portada del README el commit más reciente que cambió la carpeta Frontend.

Uso (desde cualquier carpeta del repo, DESPUÉS de guardar con commit los cambios del frontend):
    python Backend/poner_hash.py
Se puede repetir las veces que haga falta: reemplaza siempre la misma línea ("Versión del frontend").
Después hay que guardar el README con su propio commit (el README no puede llevar el hash de su propio commit).
"""
import re
import subprocess
import sys
from pathlib import Path

README = Path(__file__).parent / "README.md"
LINE = re.compile(r"^- \*\*Versión del frontend:\*\*.*$", re.MULTILINE)


def git(*args: str) -> str:
    result = subprocess.run(["git", "-C", str(README.parent), *args], capture_output=True, text=True)
    if result.returncode != 0:
        print("No se pudo ejecutar git: " + result.stderr.strip())
        sys.exit(1)
    return result.stdout.strip()


def main():
    root = Path(git("rev-parse", "--show-toplevel"))
    pending = git("status", "--porcelain", "--", str(root / "Frontend"))
    if pending:
        print("Hay cambios del Frontend sin guardar con commit:\n" + pending)
        print("\nGuárdalos primero (git add Frontend, git commit) y repite este comando.")
        sys.exit(1)

    short = git("log", "-1", "--format=%h", "--", str(root / "Frontend"))
    subject = git("log", "-1", "--format=%s", "--", str(root / "Frontend"))
    if not short:
        print("No hay commits que hayan tocado la carpeta Frontend.")
        sys.exit(1)

    text = README.read_text(encoding="utf-8")
    if not LINE.search(text):
        print('No encontré la línea "- **Versión del frontend:**" en el README.')
        sys.exit(1)
    new_line = f"- **Versión del frontend:** carpeta `Frontend/`, rama `Backend`, commit `{short}` ({subject})"
    README.write_text(LINE.sub(lambda _: new_line, text, count=1), encoding="utf-8")
    print(f"Listo: la portada ahora dice commit {short} ({subject}).")
    print("Guarda el README: git add Backend/README.md ; git commit -m \"README: versión del frontend\" ; git push")


if __name__ == "__main__":
    main()
