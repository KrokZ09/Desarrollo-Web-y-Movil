# Registro de incidencias y correcciones

Incidencias ocurridas durante el desarrollo y la validación previa, con su causa, corrección y nueva comprobación.
**Qué evidencia hay y qué no:** la evidencia de origen de estas incidencias es la **salida de consola** de cada momento (que no se archivó como captura numerada).
Lo que sí es verificable ahora es el código corregido, las pruebas automáticas que lo protegen y el historial de Git.
Para obtener el commit de cada corrección, desde la raíz del repo: `git log --oneline -S"<texto>" -- <archivo>` (el comando está en cada fila).
Las incidencias que surjan en RUN01, RUN02 o RUN03 se agregan al final con su ejecución y evidencia.

| ID | Síntoma e impacto | Causa | Corrección | Nueva validación | Estado |
|---|---|---|---|---|---|
| INC01 | El smoke test dio **42 de 44**: un aviso de pago sin firma y uno con firma falsa devolvían **502** en vez de 401. Impacto medio: el proveedor recibe un código incorrecto; el pedido **no** se pagó (la seguridad se mantuvo) | **Confirmada:** el gateway convertía todo 401 de un servicio interno en 502, también el legítimo del webhook | Excepción para las rutas de tipo "firmada" en `gateway/main.py`. Commit: `git log --oneline -S'route.access != "signed"' -- Backend/gateway/main.py` | Prueba `test_aviso_de_pago_con_firma_invalida_se_entrega_como_401` y smoke **44 de 44** (hoy 46 de 46) | Cerrada |
| INC02 | Prueba de carga: **4,8 respuestas por segundo** y p95 de **7.025 ms** con 20 clientes. Impacto alto en el catálogo bajo carga | **Confirmada por comparación**, no por un perfilado interno: un control sin reenvío (`/health`) dio 2.305 resp/s, así que el gateway no era el cuello; con un cliente HTTP compartido el mismo escenario dio 133,6 resp/s y p95 de 346 ms | Un solo cliente HTTP reutilizado en el gateway. Commit: `git log --oneline -S"def get_client" -- Backend/gateway/main.py` | Medición antes y después (README, Módulo 9); prueba `test_el_gateway_reutiliza_un_solo_cliente_http` | Cerrada para el gateway. **Abierta como mejora:** orders, payments, auth y graphql siguen creando un cliente por llamada (sin medir) |
| INC03 | Dos corridas de carga con pausa mostraron ~41 % de errores con la CPU casi libre. Habría llevado a una conclusión falsa sobre el sistema | **Confirmada:** defecto de la **herramienta** de carga (no reintentaba una conexión inactiva que el servidor cerró). Al corregirla aparecieron 47 y 230 reconexiones y 0 errores | `load_test.py` con reintento y arranque escalonado. Commit: `git log --oneline -S"STALE" -- Backend/load_test.py` | Dos corridas nuevas con 0 errores. Las corridas descartadas se conservan en `load_results.txt` | Cerrada |
| INC04 | Se subió por error al repositorio público un `.rar` con los `.env` y las bases de datos. Impacto alto: secretos expuestos | **Confirmada:** subida desde la web de GitHub, donde `.gitignore` no se aplica | Rotación de todos los secretos con `setup_env.py --force`, retiro del archivo, `*.rar` en `.gitignore`. Commit: `git log --oneline --diff-filter=D -- Backend.rar` | `git ls-files` sin `.env`, `.db` ni `.rar`; smoke 44 de 44 con los secretos nuevos | Cerrada. **Límite:** el archivo sigue en el historial público; por eso se rotaron los secretos |
| INC05 | Tras el smoke test, un producto quedaba con stock **0** y no se podía comprar. Impacto medio en las pruebas siguientes | **Confirmada:** la prueba de stock dejaba un producto en 1 unidad y la gastaba | `smoke_test.py` repone el stock al terminar y existe `reponer_stock.py`. Commit: `git log --oneline -S"Limpieza" -- Backend/smoke_test.py` | Se comprueba en RUN03: `mostrar_datos.py inventario` después del smoke test | **Pendiente de confirmar en RUN03** |
| INC06 | La pantalla Mis pedidos fallaba con `stateLabel is not defined` | **Causa probable, no confirmada:** el navegador usaba una copia en caché de `api.js` (dejó de fallar al evitar la copia guardada) | Mitigación: recarga forzada o ventana privada. Se ofreció un servidor sin caché (`servir.py`), que no se adoptó | La pantalla cargó correctamente | Cerrada como mitigación; causa **no confirmada** |
| INC07 | Ejecutar `pytest` una sola vez desde la raíz dio 121 fallos de 138 (todos 404) | **Confirmada:** los 8 servicios tienen archivos con el mismo nombre y pytest usó el módulo de un solo servicio. Era un uso incorrecto de la herramienta, no un defecto del sistema | `run_tests.py` ejecuta cada servicio en su propio proceso. Commit: `git log --oneline -- Backend/run_tests.py` | `run_tests.py`: 138 de 138 | Cerrada |

## Diferencias de contrato frontend y backend encontradas e integradas

| ID | Diferencia | Decisión y cambio |
|---|---|---|
| CD01 | Un ejemplo de pedido usaba cantidades de 500 y 750, pero el contrato de S07 limita la cantidad a 1..20 | Se corrigió el ejemplo y el carrito del frontend aplica el mismo tope de 20 |
| CD02 | Los errores de GraphQL llegan como `errors[].message` y los de REST como `detail`; el frontend solo leía `detail` | `api.js` lee ambos formatos (prueba con navegador simulado) |
| CD03 | El 401 de un servicio hacia el gateway y el 401 legítimo del webhook o del login se trataban igual | Ver INC01: el gateway distingue las rutas de auth y las firmadas |
| CD04 | La URL de pago era una dirección ficticia que el navegador no podía abrir | Se creó el servicio `provider`, que sirve la página de pago |

## Si en las ejecuciones no aparecen incidencias nuevas

No se inventan. Se declara que la búsqueda se hizo con escenarios de rechazo (P03, P04, P06), fallo controlado (P07), recuperación (P02, P07) y regresión (C01 y C02), y que ese alcance no demuestra la ausencia de defectos.
