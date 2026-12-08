"""Deja el stock de TODOS los productos en un valor (por defecto 50). Para pruebas y demostraciones.

Uso (con run_all.py corriendo, desde la carpeta Backend, con el .venv activo):
    python reponer_stock.py            stock = 50
    python reponer_stock.py --stock 20
Inicia sesión como administrador con la cuenta de auth/.env (los datos no se muestran) y usa la
misma ruta que usará la pantalla de administración (PUT /api/v1/products/{id}/stock).
"""
import argparse
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).parent
API = "http://127.0.0.1:8000/api/v1"


def read_env(path: Path) -> dict:
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=int, default=50)
    args = ap.parse_args()
    if args.stock < 0:
        print("El stock no puede ser negativo.")
        sys.exit(2)

    env = read_env(ROOT / "auth" / ".env")
    try:
        login = httpx.post(
            f"{API}/auth/login",
            json={"email": env["ADMIN_EMAIL"], "password": env["ADMIN_PASSWORD"]},
            timeout=10.0,
        )
    except httpx.HTTPError:
        print("No se pudo conectar con el gateway. Inicia primero: python run_all.py")
        sys.exit(1)
    if login.status_code != 200:
        print(f"No se pudo iniciar sesión como administrador (HTTP {login.status_code}).")
        sys.exit(1)

    headers = {"Authorization": f"Bearer {login.json()['accessToken']}"}
    for product in httpx.get(f"{API}/products", timeout=10.0).json():
        r = httpx.put(f"{API}/products/{product['id']}/stock", json={"stock": args.stock}, headers=headers, timeout=10.0)
        print(f"  {product['nombre']}: " + (f"stock = {args.stock}" if r.status_code == 200 else f"error HTTP {r.status_code}"))


if __name__ == "__main__":
    main()
