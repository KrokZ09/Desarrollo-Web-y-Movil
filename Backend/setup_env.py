"""Crea el archivo .env de cada servicio con secretos nuevos y CONSISTENTES entre sí.

Uso (desde la carpeta Backend, con el .venv activo):
    python setup_env.py            crea los .env que faltan (no sobrescribe nada)
    python setup_env.py --force    regenera TODOS los .env y borra las bases de datos (*.db)

Cada secreto compartido (por ejemplo GW_INVENTORY, que usan el gateway e inventory) recibe
el mismo valor en los dos archivos. Los valores nunca se muestran en pantalla ni se guardan en
otro lugar: solo quedan en los archivos .env, que Git ignora.
Rotación: ejecutar con --force. Se borran las bases porque la cuenta de administración
se crea solo cuando la base de autenticación está vacía.
"""
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).parent

# Qué secretos necesita cada servicio (los nombres repetidos comparten valor)
SERVICES = {
    "auth": ["GW_AUTH", "AUTH_CLIENTS", "JWT_SIGNING", "ADMIN_PASSWORD"],
    "clients": ["GW_CLIENTS", "AUTH_CLIENTS"],
    "inventory": ["GW_INVENTORY", "ORDERS_INVENTORY", "GRAPHQL_INVENTORY"],
    "orders": ["GW_ORDERS", "PAYMENTS_ORDERS", "GRAPHQL_ORDERS", "ORDERS_INVENTORY"],
    "payments": ["GW_PAYMENTS", "PAYMENTS_ORDERS", "PAYMENTS_WEBHOOK_SECRET"],
    "graphql": ["GW_GRAPHQL", "GRAPHQL_ORDERS", "GRAPHQL_INVENTORY"],
    "gateway": [
        "JWT_SIGNING", "GW_AUTH", "GW_CLIENTS", "GW_INVENTORY", "GW_ORDERS", "GW_PAYMENTS", "GW_GRAPHQL",
    ],
}
# Valores que no son secretos
PLAIN = {"auth": ["ADMIN_EMAIL=admin@lanonna.test"]}


def main():
    force = "--force" in sys.argv
    existing = [s for s in SERVICES if (ROOT / s / ".env").exists()]
    if existing and not force:
        print("Ya existen .env en: " + ", ".join(existing))
        print("No se sobrescribió nada. Para regenerarlos todos: python setup_env.py --force")
        sys.exit(1)

    if force:
        # Primero las bases de datos: en Windows no se pueden borrar si los servicios siguen corriendo
        for db in ROOT.glob("*/*.db"):
            try:
                db.unlink()
                print(f"  base de datos borrada: {db.parent.name}/{db.name}")
            except OSError:
                print(f"  NO se pudo borrar {db.parent.name}/{db.name}: ¿sigue corriendo run_all.py?")
                print("  Detenlo con Ctrl+C y repite el comando. No se cambió ningún .env.")
                sys.exit(1)

    values = {key: secrets.token_urlsafe(32) for keys in SERVICES.values() for key in keys}
    for service, keys in SERVICES.items():
        if not (ROOT / service).is_dir():
            print(f"  (se omite {service}: no existe la carpeta)")
            continue
        lines = [f"{key}={values[key]}" for key in keys] + PLAIN.get(service, [])
        (ROOT / service / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"  .env creado en {service}/  ({len(keys)} secretos)")

    print("\nListo. Los valores no se muestran; están en cada .env (la clave de administración, en auth/.env).")
    print("Si run_all.py estaba corriendo, deténlo (Ctrl+C) y vuelve a iniciarlo.")


if __name__ == "__main__":
    main()
