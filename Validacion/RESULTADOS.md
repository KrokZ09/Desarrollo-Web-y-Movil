# Registro de ejecuciones y resultados

Se completa **después** de ejecutar. Lo esperado está en `PLAN.md`; aquí se anota **lo observado antes de interpretarlo**.
Los estados válidos son: aprobada, fallida, bloqueada, no_ejecutada. Los mismos estados van en `ejecuciones.csv`.
No se borra ningún resultado: si una prueba falla y se repite, se agrega una nueva ejecución (RUN04, ...) y se conserva la anterior.

## Ficha de cada ejecución

| Campo | RUN01 (escritorio) | RUN02 (móvil emulado) | RUN03 (controles automáticos) |
|---|---|---|---|
| Versión (commit) | (de `contexto.json`) | (de `contexto.json`) | (de `contexto.json`) |
| Fecha y hora con zona horaria | (de `contexto.json`) | (de `contexto.json`) | (de `contexto.json`) |
| Ejecutor | Cristobal Ramirez Lanau | Cristobal Ramirez Lanau | Cristobal Ramirez Lanau |
| Navegador y viewport | | | no aplica |
| Estado inicial | `restaurar_datos.py` + `run_all.py` | `restaurar_datos.py` + `run_all.py` | `restaurar_datos.py` + `run_all.py` |
| Árbol de Git limpio | (de `contexto.json`) | (de `contexto.json`) | (de `contexto.json`) |
| Carpeta de evidencias | `Validacion/evidencias/RUN01/` | `Validacion/evidencias/RUN02/` | `Validacion/evidencias/RUN03/` |

## Resultados por prueba

Para cada celda de "Observado" escribe lo que viste (mensaje, estado, valor), sin interpretarlo. En "Evidencias" pon los nombres de archivo.

### RUN01 (escritorio)

| Prueba | Esperado (resumen) | Observado | Estado | Evidencias |
|---|---|---|---|---|
| P01 | Pedido de $16.300, pago aprobado, queda Pagado tras recargar y nueva sesión; página del proveedor sin botones | | | |
| P02 | Rechazo deja Pendiente de pago; el reintento deja Pagado | | | |
| P03 | A ve su resumen con datos de inventory; B no ve pedidos de A | | | |
| P04 | "Tu sesión expiró", sin datos, `GET /orders` 401 | | | |
| P06 | Cliente y visitante bloqueados en las pantallas de administración | | | |
| P05 | Ñoquis $5.100 visible para el visitante antes y después del reinicio; A ve "En preparación" | | | |
| P07 | Con inventory caído: mensaje de error; al volver, catálogo con precios guardados | | | |

### RUN02 (móvil emulado)

| Prueba | Esperado (resumen) | Observado | Estado | Evidencias |
|---|---|---|---|---|
| P01 | Igual que RUN01 | | | |
| P02 | Igual que RUN01 | | | |
| P03 | Igual que RUN01 | | | |
| P04 | Igual que RUN01 | | | |
| P06 | Igual que RUN01 | | | |
| P05 | Igual que RUN01 | | | |
| P07 | Igual que RUN01 | | | |

### RUN03 (controles automáticos)

| Prueba | Esperado | Observado | Estado | Evidencias |
|---|---|---|---|---|
| C01 | 138 pruebas, 138 pasan | | | |
| C02 | 46 de 46; después del smoke, stock del cuarto producto en 50 | | | |

## Comparación del estado final de las bases

En cada RUN, comparar `bd_fin.txt` con la tabla de la sección 8 de `PLAN.md` y anotar las diferencias.

| RUN | ¿Coincide con lo esperado? | Diferencias |
|---|---|---|
| RUN01 | | |
| RUN02 | | |

## Incidencias nuevas

(Si alguna prueba falla, registrarla en `INCIDENCIAS.md` con su ejecución, la evidencia y los pasos para reproducirla.)

## Indicadores

Se calculan con `python Backend/indicadores.py` y quedan en `Validacion/indicadores.txt`.
