"""Muestra lo que hay guardado en las bases de datos de los servicios (SOLO LECTURA). Sirve para demostrar la persistencia.

Uso (desde la carpeta Backend, con el .venv activo; los servicios pueden estar corriendo):
    python mostrar_datos.py                       todas las secciones
    python mostrar_datos.py pedidos pagos         solo algunas
    python mostrar_datos.py pedidos --ultimos 3   solo las últimas 3 filas de cada tabla
Secciones: auth, clientes, inventario, pedidos, pagos, proveedor.

Los hashes de contraseña se recortan dentro de la propia consulta SQL: nunca se leen completos ni se muestran.
"""
import argparse
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent
WIDTH = 34  # ancho máximo de cada columna en pantalla

# sección -> lista de (título, servicio, archivo, consulta, ¿limitar a las últimas filas?)
SECTIONS = {
    "auth": [("Credenciales (servicio auth)", "auth", "auth.db",
              "SELECT id, email, rol, substr(password_hash, 1, 13) || '… (hash oculto)' AS password_hash FROM credenciales", True)],
    "clientes": [("Perfiles de cliente (servicio clients)", "clients", "clients.db",
                  "SELECT id, nombre, email, telefono FROM clientes", True)],
    "inventario": [("Productos y stock (servicio inventory)", "inventory", "inventory.db",
                    "SELECT id, nombre, precio, disponible, stock FROM products", False)],
    "pedidos": [
        ("Pedidos (servicio orders)", "orders", "orders.db",
         "SELECT id, cliente_id, estado, total, direccion_entrega, creado_en FROM pedidos", True),
        ("Detalle de los pedidos (servicio orders)", "orders", "orders.db",
         "SELECT id, pedido_id, nombre_producto, precio_unitario, cantidad FROM detalles", True),
    ],
    "pagos": [
        ("Pagos (servicio payments)", "payments", "payments.db",
         "SELECT id, pedido_id, cliente_id, estado, monto, referencia FROM pagos", True),
        ("Avisos del proveedor ya procesados (servicio payments)", "payments", "payments.db",
         "SELECT event_id, pago_id, recibido_en FROM eventos_pago", True),
    ],
    "proveedor": [("Pagos del proveedor de prueba (servicio provider)", "provider", "provider.db",
                   "SELECT referencia, pedido_id, monto, estado FROM pagos", True)],
}


def show(title, columns, rows):
    print(f"\n== {title} ==")
    if not rows:
        print("   (sin filas)")
        return
    cells = [[("" if v is None else str(v))[:WIDTH] for v in row] for row in rows]
    widths = [max(len(str(c)), *(len(r[i]) for r in cells)) for i, c in enumerate(columns)]
    print("   " + " | ".join(str(c).ljust(w) for c, w in zip(columns, widths)))
    print("   " + "-+-".join("-" * w for w in widths))
    for row in cells:
        print("   " + " | ".join(v.ljust(w) for v, w in zip(row, widths)))
    print(f"   (filas mostradas: {len(rows)})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("secciones", nargs="*", metavar="sección")
    ap.add_argument("--ultimos", type=int, default=5, help="cuántas filas finales mostrar por tabla (por defecto 5)")
    args = ap.parse_args()
    chosen = args.secciones or list(SECTIONS)
    unknown = [s for s in chosen if s not in SECTIONS]
    if unknown:
        print("Sección desconocida: " + ", ".join(unknown) + ". Opciones: " + ", ".join(SECTIONS))
        raise SystemExit(2)

    for name in chosen:
        for title, service, filename, sql, limited in SECTIONS[name]:
            path = ROOT / service / filename
            if not path.exists():
                print(f"\n== {title} ==\n   (la base {service}/{filename} no existe todavía)")
                continue
            try:
                # mode=ro: la base se abre solo para lectura, aunque el servicio esté corriendo
                conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
                query = sql + (" ORDER BY rowid DESC LIMIT ?" if limited else " ORDER BY rowid")
                cursor = conn.execute(query, (args.ultimos,) if limited else ())
                columns = [d[0] for d in cursor.description]
                rows = cursor.fetchall()
                conn.close()
                show(title, columns, list(reversed(rows)) if limited else rows)
            except sqlite3.Error as error:
                print(f"\n== {title} ==\n   (no se pudo leer: {error})")


if __name__ == "__main__":
    main()
