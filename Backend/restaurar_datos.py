"""Restaura el estado inicial de los DATOS (borra las bases *.db) SIN tocar los secretos.

Uso (con run_all.py DETENIDO, desde la carpeta Backend, con el .venv activo):
    python restaurar_datos.py
    python run_all.py        <- al arrancar, cada servicio recrea su base; inventory carga los 4 productos
                                de prueba (stock 50) y auth recrea la cuenta de administración con la clave de auth/.env
Es el "estado inicial controlado" de la validación. A diferencia de `setup_env.py --force`, no cambia ninguna clave.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).parent


def main():
    databases = sorted(ROOT.glob("*/*.db"))
    if not databases:
        print("No hay bases de datos: ya es un estado inicial. Inicia: python run_all.py")
        return
    for db in databases:
        try:
            db.unlink()
            print(f"  borrada: {db.parent.name}/{db.name}")
        except OSError:
            print(f"  NO se pudo borrar {db.parent.name}/{db.name}: ¿sigue corriendo run_all.py?")
            print("  Detenlo con Ctrl+C y repite el comando.")
            sys.exit(1)
    print("\nListo. Los secretos no se tocaron. Ahora inicia: python run_all.py")


if __name__ == "__main__":
    main()
