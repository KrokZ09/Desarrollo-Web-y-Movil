"""Reúne la evidencia técnica de UNA ejecución (RUNxx) de la validación.

Uso (con run_all.py corriendo, desde la carpeta Backend, con el .venv activo):
    python evidencia.py inicio RUN01 --navegador "Edge 131" --viewport 1366x768
    ... se ejecutan las pruebas en el navegador (y se guardan las capturas en Validacion/evidencias/RUN01/) ...
    python evidencia.py fin RUN01

`inicio` registra versión (commit), hora con zona horaria, entorno y el estado de las bases ANTES.
`fin` guarda el estado de las bases DESPUÉS, los logs de cada servicio SOLO de ese intervalo y una tabla con la cadena
de solicitudes que pasó por el gateway (identificador de correlación, ruta, estado, usuario). Todo sin secretos:
los hashes de contraseña salen recortados y cualquier token que apareciera en un log se reemplaza por [OCULTO].
Si la ejecución es en un móvil emulado, agrega --emulacion.
"""
import argparse
import json
import os
import platform
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).parent
REPO = BACKEND.parent
OUT = REPO / "Validacion" / "evidencias"
SERVICES = ["gateway", "auth", "clients", "inventory", "orders", "payments", "graphql", "provider"]
TOKEN = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*")
HEADERS = re.compile(r"(X-Service-Token|X-Signature|X-Api-Key|Authorization|Bearer)(\s*[:=]\s*|\s+)\S+", re.I)
CHAIN = re.compile(
    r"(?P<cid>[0-9a-f]{16}) (?:(?P<id>[A-Z]\d{2}) )?(?P<method>GET|POST|PUT|DELETE) (?P<path>\S+) -> (?P<status>\d{3})(?: \(usuario (?P<user>[^)]+)\))?"
)


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def git(*args: str) -> str:
    result = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else "(git no disponible)"


def redact(text: str) -> str:
    return HEADERS.sub(r"\1: [OCULTO]", TOKEN.sub("[OCULTO]", text))


def snapshot(path: Path):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run(
        [sys.executable, str(BACKEND / "mostrar_datos.py"), "--ultimos", "50"],
        capture_output=True, text=True, encoding="utf-8", env=env,
    )
    path.write_text(result.stdout + result.stderr, encoding="utf-8")


def log_size(service: str) -> int:
    path = BACKEND / "logs" / f"{service}.log"
    return path.stat().st_size if path.exists() else 0


def start(args):
    folder = OUT / args.run
    if folder.exists():
        print(f"{folder} ya existe: no se sobrescribe. Usa otro identificador de ejecución.")
        sys.exit(1)
    clean = git("status", "--porcelain") == ""
    folder.mkdir(parents=True)
    context = {
        "ejecucion": args.run,
        "inicio": now(),
        "commit": git("rev-parse", "--short", "HEAD"),
        "arbol_limpio": clean,
        "sistema": platform.platform(),
        "python": platform.python_version(),
        "navegador": args.navegador,
        "viewport": args.viewport,
        "emulacion_movil": args.emulacion,
        "ejecutor": args.ejecutor,
        "offsets_logs": {s: log_size(s) for s in SERVICES},
    }
    (folder / "contexto.json").write_text(json.dumps(context, indent=2, ensure_ascii=False), encoding="utf-8")
    snapshot(folder / "bd_inicio.txt")
    print(f"Ejecución {args.run} iniciada: {context['inicio']} | commit {context['commit']} | {args.navegador} {args.viewport}")
    if not clean:
        print("AVISO: hay cambios sin guardar con commit; la versión registrada puede no describir el código que se ejecuta.")
    print(f"Guarda las capturas en: {folder}  (nómbralas RUNxx_Pyy_paso.png)\nCuando termines: python evidencia.py fin {args.run}")


def finish(args):
    folder = OUT / args.run
    path = folder / "contexto.json"
    if not path.exists():
        print(f"No existe {path}. ¿Ejecutaste antes `python evidencia.py inicio {args.run}`?")
        sys.exit(1)
    context = json.loads(path.read_text(encoding="utf-8"))
    context["fin"] = now()
    snapshot(folder / "bd_fin.txt")

    chain, written = [], []
    for service in SERVICES:
        log = BACKEND / "logs" / f"{service}.log"
        if not log.exists():
            continue
        with open(log, "rb") as f:
            f.seek(min(context["offsets_logs"].get(service, 0), log.stat().st_size))
            text = redact(f.read().decode("utf-8", errors="replace"))
        if text.strip():
            (folder / f"logs_{service}.txt").write_text(text, encoding="utf-8")
            written.append(service)
        if service == "gateway":
            for line in text.splitlines():
                m = CHAIN.search(line)
                if m:
                    chain.append((line[:19], m["cid"], m["id"] or "-", m["method"], m["path"], m["status"], m["user"] or "-"))

    rows = ["hora                | correlación      | ruta | método | ruta externa                      | estado | usuario",
            "--------------------+------------------+------+--------+-----------------------------------+--------+--------"]
    rows += [f"{h:<19} | {c} | {i:<4} | {m:<6} | {p:<33} | {s:<6} | {u}" for h, c, i, m, p, s, u in chain]
    (folder / "cadena_solicitudes.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    context["solicitudes_en_gateway"] = len(chain)
    path.write_text(json.dumps(context, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Ejecución {args.run} cerrada: {context['inicio']}  ->  {context['fin']}")
    print(f"  solicitudes registradas por el gateway: {len(chain)}  (tabla en cadena_solicitudes.txt)")
    print(f"  logs guardados de: {', '.join(written) or 'ninguno'}")
    print(f"  carpeta de evidencias: {folder}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="orden", required=True)
    a = sub.add_parser("inicio")
    a.add_argument("run")
    a.add_argument("--navegador", default="(completar)")
    a.add_argument("--viewport", default="(completar)")
    a.add_argument("--ejecutor", default="Cristobal Ramirez Lanau")
    a.add_argument("--emulacion", action="store_true", help="el viewport móvil es emulado en el navegador de escritorio")
    b = sub.add_parser("fin")
    b.add_argument("run")
    args = ap.parse_args()
    start(args) if args.orden == "inicio" else finish(args)


if __name__ == "__main__":
    main()
