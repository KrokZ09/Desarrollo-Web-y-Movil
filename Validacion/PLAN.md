# Plan de validación de la integración frontend–backend (protocolo v1.0)

Caso Ex33 - Pastas frescas "La Nonna". Integrante: Cristobal Ramirez Lanau.
**Este plan se guarda con un commit ANTES de ejecutar cualquier prueba:** la fecha de ese commit es la prueba de que los criterios se fijaron de antemano.
Cambios posteriores al protocolo se anotan en la sección 13, con motivo y pruebas a repetir.

## 1. Alcance y línea base

- **Se valida:** la integración del frontend (`Frontend/`) con los 8 servicios reales de `Backend/`, a través del API Gateway.
- **Versión evaluada:** el commit que `evidencia.py` registra en `contexto.json` de cada ejecución. Debe ser el mismo en RUN01, RUN02 y RUN03.
- **Estado inicial (línea base):** el frontend consume el backend real en el catálogo, la cuenta (registro e inicio de sesión), el carrito y los pedidos,
  Mis pedidos (detalle, anulación, pago y resumen GraphQL) y la administración de productos y pedidos. Es decir, no quedan datos locales que sustituir.
  La pantalla para **editar el perfil (S06) no existe**: queda **fuera de alcance** y se declara como brecha.
- **Problemas conocidos al inicio:** ver `INCIDENCIAS.md` (incidencias ya detectadas y corregidas durante el desarrollo) y la sección 12.
- **No se evalúa el rendimiento** en esta validación: no hay objetivos de tiempo ni de carga en este plan, y por lo tanto no se formulan conclusiones de rendimiento.
  Las mediciones de carga de la Unidad 2 corresponden a otra versión y se citan solo como contexto (README, Módulo 9).

## 2. Entorno y reproducibilidad

| Elemento | Valor |
|---|---|
| Sistema | Windows 11, ejecución local (`localhost`) |
| Python y dependencias | Python 3.12.10; versiones fijadas en `requirements.txt` |
| Navegador RUN01 (escritorio) | Edge o Chrome, viewport de escritorio (el tamaño real se registra con `evidencia.py`) |
| Navegador RUN02 (móvil) | El mismo navegador con la barra de dispositivo móvil (emulación), por ejemplo 390x844. **Es emulación, no un dispositivo físico** |
| Servicios | `python run_all.py` (8 servicios) y frontend en `http://127.0.0.1:5500` (`python -m http.server 5500 --bind 127.0.0.1` desde `Frontend/`) |
| Secretos | `.env` por servicio, creados con `python setup_env.py`; no forman parte de ningún entregable |
| Cuentas por rol | **admin**: `admin@lanonna.test`, clave en `Backend/auth/.env` (no se publica). **Clientes A y B**: se crean durante la prueba con claves ficticias |
| Datos ficticios | `inventory` carga 4 productos (Ravioles 5900, Fettuccine 4500, Ñoquis 4800, Lasaña 5200; stock 50 cada uno) |
| Estado inicial controlado | Con `run_all.py` detenido: `python Backend/restaurar_datos.py` y luego `python run_all.py` (borra las bases, no cambia ningún secreto) |

## 3. Componentes: reales, sandbox y dobles de prueba

| Componente | Tipo | Observación |
|---|---|---|
| API Gateway, Auth Service, clients, inventory, orders, payments, GraphQL Gateway | **Real** (propios, ejecutados) | |
| Administrador de secretos | **Real, versión local** | `.env` + clase `SecretProvider`; no es un gestor de secretos de producción |
| Proveedor de pagos (`provider`) | **Doble de prueba propio** | Reproduce el contrato (registro con llave, página de pago, aviso firmado). Limita las conclusiones de pago **al contrato simulado**: no demuestra interoperabilidad con un proveedor real |
| Analítica y gRPC | **No aplican** | Se mantiene la decisión de la Unidad 2 (ADR-1 y ADR-2 del README, Módulo 9): no hay reportes pesados ni streaming. No se evalúan |
| Navegador móvil | **Emulado** | Ver sección 2 |

## 4. Inventario de flujos

Criticidad según el efecto de un fallo sobre usuarios, datos y negocio.

| ID | Req | Objetivo del usuario | Rol | Pantalla | Servicios | Datos afectados | Criticidad | Estado inicial | CA |
|---|---|---|---|---|---|---|---|---|---|
| F01 | R01 | Ver los productos y sus precios | Visitante | P01, P02 | gateway, inventory | Lectura de productos | Media: un fallo deja la tienda sin catálogo, sin pérdida de datos | Integrado | CA01 |
| F02 | R02 | Crear una cuenta | Visitante | P03 | gateway, auth, clients | Credencial y perfil | Alta: identidad y datos personales | Integrado | CA02 |
| F03 | R03 | Iniciar sesión y mantenerla | Cliente, admin | P03 | gateway, auth | Token de sesión | Alta: puerta de acceso | Integrado | CA03 |
| F04 | R04 | Ver mi perfil | Cliente | P03 | gateway, clients | Lectura de perfil | Baja a media | Integrado (la edición S06 no tiene pantalla: fuera de alcance) | CA04 |
| F05 | R05 | Confirmar un pedido | Cliente | P04 | gateway, orders, inventory | Pedido, detalle, stock | Alta: dinero y existencias | Integrado | CA05 |
| F06 | R06 | Ver mis pedidos | Cliente | P05 | gateway, orders | Lectura de pedidos | Alta: privacidad entre clientes | Integrado | CA06 |
| F07 | R07 | Anular un pedido pendiente | Cliente | P05 | gateway, orders, inventory | Estado del pedido y stock | Media | Integrado en interfaz; en este plan solo se comprueba por API (C02) | CA07 |
| F08 | R08 | Pagar un pedido | Cliente | P05 y página del proveedor | gateway, payments, orders, provider | Pago, evento y estado del pedido | Alta: dinero | Integrado con doble de prueba | CA08 |
| F09 | R09 | Administrar productos y stock | Admin | P06 | gateway, inventory | Productos y stock | Alta: afecta lo que se vende | Integrado | CA09 |
| F10 | R10 | Administrar pedidos | Admin | P07 | gateway, orders | Estado de pedidos | Alta: estado visible para el cliente | Integrado | CA10 |
| F11 | R11 | Ver el resumen del pedido con datos actuales | Cliente | P05 | gateway, graphql (REST internos a orders e inventory) | Lectura combinada | Media | Integrado | CA11 |
| F12 | R12 | Que nadie acceda a lo que no le corresponde | Todos | todas | gateway y todos los servicios | Todos | Alta | Integrado | CA12 |

Pantallas: P01 Inicio, P02 Productos, P03 Cuenta, P04 Carrito, P05 Mis pedidos, P06 Admin: productos, P07 Admin: pedidos.

## 5. Recorridos críticos seleccionados

| ID | Recorrido | Cubre | Subsistemas | Justificación |
|---|---|---|---|---|
| RC1 | Compra completa y pago | **Cambio persistente de estado** | clients, inventory, orders, payments | Mueve dinero y existencias; un fallo afecta a clientes y a la tienda |
| RC2 | Acceso protegido a pedidos | **Acceso protegido**, GraphQL | orders, inventory (por GraphQL) | La fuga de un pedido ajeno es el riesgo de privacidad principal |
| RC3 | Administración visible al público | **Lectura** y cambio de estado | inventory, orders | Si lo que cambia el admin no llega al cliente, la tienda opera con datos falsos |

La selección no elimina del alcance los demás flujos (F01 a F12).

## 6. Criterios de aceptación (redactados antes de ejecutar)

- **CA01 (R01).** Un visitante sin sesión ve los productos con el nombre y el precio que están guardados en inventory, y no ve el stock. Si inventory no está disponible, la pantalla muestra un mensaje comprensible y no un catálogo vacío ni datos viejos; al volver el servicio, el catálogo reaparece sin otra acción que recargar.
- **CA02 (R02).** Crear una cuenta con datos válidos guarda una credencial (con la contraseña como hash, nunca en texto) y un perfil con el mismo identificador; la pantalla muestra el perfil creado.
- **CA03 (R03).** Con sesión iniciada se accede a las pantallas protegidas. Con un token inválido, la interfaz informa que la sesión expiró, borra la sesión y no muestra datos.
- **CA04 (R04).** Nombre, correo y teléfono mostrados en el perfil son los guardados en la base de clients.
- **CA05 (R05).** Confirmar el pedido crea un pedido con sus detalles; el total que muestra la pantalla es el que calculó el servidor y coincide con la base; el stock de cada producto baja en la cantidad pedida; el estado inicial es `PENDIENTE_PAGO`.
- **CA06 (R06).** Un cliente ve solo sus pedidos y el detalle coincide con la base. Otro cliente no ve pedidos ajenos (en la lista) y, por API, recibe 403 sin datos.
- **CA07 (R07).** Anular un pedido pendiente conserva el registro con estado `ANULADO` y devuelve el stock (comprobado solo por API, control C02).
- **CA08 (R08).** Pago aprobado: el pedido pasa a `PAGADO`, queda un pago `APROBADO` y un evento registrado, y el estado persiste al recargar y en una sesión nueva. Pago rechazado: el pedido sigue `PENDIENTE_PAGO` y puede reintentarse. Una página de pago ya resuelta no permite pagar de nuevo (sin efecto duplicado).
- **CA09 (R09).** Un cambio de precio hecho por el administrador queda guardado, lo ve un visitante y sigue ahí después de reiniciar el backend. Un cliente no puede usar la pantalla de administración.
- **CA10 (R10).** Cuando el administrador cambia el estado de un pedido, el cliente dueño lo ve al consultarlo y la base refleja el nuevo estado.
- **CA11 (R11).** El resumen de pantalla combina datos de orders (lo comprado) con datos de inventory (descripción actual) en una sola consulta. Controles automáticos: un fallo de inventory se informa como dato parcial y no como información completa; una consulta que excede el límite se rechaza.
- **CA12 (R12).** Sin sesión, las pantallas protegidas piden ingresar. Un rol sin permiso queda denegado. Un recurso ajeno devuelve 403 sin datos. Llamar directo a un servicio privado sin credencial devuelve 401.

## 7. Fichas de prueba

Todas las ejecuciones parten del **estado inicial controlado** (sección 2). Los pasos se hacen en el orden **P01, P02, P03, P04, P06, P05, P07**, dentro de un mismo RUN.
Clientes del RUN: `ana-RUNxx@example.com` (A) y `beto-RUNxx@example.com` (B), clave ficticia `ClaveDePrueba123`.
Las capturas se guardan en `Validacion/evidencias/RUNxx/` con el nombre `RUNxx_Pyy_nn_descripcion.png`.

### P01 - Compra completa y pago aprobado (RC1, exitoso; F02, F03, F04, F05, F08; CA02, CA03, CA04, CA05, CA08)
- **Precondiciones:** estado inicial controlado; sesión cerrada; stock de todos los productos en 50.
- **Procedimiento:** (1) en `cuenta.html`, crear la cuenta A; (2) en `productos.html`, "Agregar a compra" 2 veces Ravioles y 1 vez Fettuccine; (3) en `carrito.html`, anotar el total estimado, escribir la dirección `Calle Falsa 123, Paine` y "Confirmar pedido"; (4) en `pedidos.html`, "Ver detalle" del pedido y "Pagar"; (5) en la página del proveedor, "Pagar con tarjeta de prueba" y "Volver a la tienda"; (6) recargar `pedidos.html`, cerrar sesión, volver a ingresar con A y abrir el pedido; (7) volver con "Atrás" a la página del proveedor y comprobar que no ofrece botones.
- **Esperado:** pantalla "¡Pedido confirmado!" con estado `PENDIENTE_PAGO` y total **$16.300**; tras el pago, estado **Pagado** también después de recargar y de la nueva sesión; la página del proveedor resuelta no permite repetir el pago. Base: stock Ravioles 48 y Fettuccine 49; un pedido con dos detalles y total 16300; un pago `APROBADO` por 16300; un evento registrado; el pago del proveedor `PAGADO`.
- **Verificación:** capturas de cada paso; `bd_inicio.txt` y `bd_fin.txt`; `cadena_solicitudes.txt` (registro de `POST /api/v1/orders` 201, `POST .../payments` 201 y el aviso `POST /api/v1/payments/webhook` 200). El vínculo entre fuentes es el número de pedido y la referencia de pago.

### P02 - Pago rechazado y reintento (RC1, rechazo y recuperación; F05, F08; CA05, CA08)
- **Precondiciones:** P01 terminada; sesión de A iniciada.
- **Procedimiento:** (1) crear un segundo pedido de **1 Lasaña**; (2) "Pagar" y en el proveedor "Rechazar el pago"; (3) volver a la tienda y mirar el estado; (4) "Pagar" otra vez y "Pagar con tarjeta de prueba".
- **Esperado:** tras el rechazo el pedido sigue **Pendiente de pago**; tras el reintento queda **Pagado**. Base: pedido 2 por 5200; tres pagos en total (pedido 1 `APROBADO`; pedido 2 `RECHAZADO` y luego `APROBADO`); tres eventos; stock de Lasaña 49.
- **Verificación:** capturas, `bd_fin.txt`, `cadena_solicitudes.txt`.

### P03 - Pedido propio frente a pedido ajeno, con resumen GraphQL (RC2, éxito y rechazo; F06, F11, F12; CA06, CA11, CA12)
- **Precondiciones:** P01 y P02 terminadas.
- **Procedimiento:** (1) con la sesión de A, en `pedidos.html`, abrir el pedido 1 y presionar "Ver resumen con datos actuales"; (2) cerrar sesión, crear la cuenta B y abrir `pedidos.html`.
- **Esperado:** el resumen de A muestra los productos con su descripción de inventory; B ve "Todavía no tienes pedidos" (no aparecen los pedidos de A). Base: los dos pedidos pertenecen al cliente A. La denegación por API (403 sin datos) se comprueba en el control C02.
- **Verificación:** capturas; `cadena_solicitudes.txt` (`POST /api/v1/graphql` 200 con usuario A; `GET /api/v1/orders` 200 con usuario B); `bd_fin.txt`.

### P04 - Sesión inválida (RC2, rechazo; F03, F12; CA03, CA12)
- **Precondiciones:** sesión de B iniciada, en `pedidos.html`.
- **Procedimiento:** (1) abrir las herramientas de desarrollo (`F12`, pestaña Consola) y escribir a mano `sessionStorage.setItem('nonna_token', 'x' + sessionStorage.getItem('nonna_token'))`; (2) recargar `pedidos.html`.
- **Esperado:** la página informa "Tu sesión expiró. Ingresa de nuevo.", borra la sesión y no muestra datos. La base no cambia.
- **Verificación:** captura del mensaje; `cadena_solicitudes.txt` con `GET /api/v1/orders` **401**.
- **Restricción de interpretación:** simula una sesión inválida, **no espera los 30 minutos de la expiración real**; la expiración se cubre con la prueba automática `test_token_expirado_es_401` (control C01).

### P06 - Rol sin permiso y sin sesión (RC3, rechazo; F09, F10, F12; CA09, CA12)
- **Precondiciones:** B ha iniciado sesión nuevamente (cliente).
- **Procedimiento:** (1) como B, abrir `admin.html` y `admin-pedidos.html`; (2) cerrar sesión y abrir `admin.html`.
- **Esperado:** el cliente ve "Esta página es solo para la administración de la tienda."; sin sesión, "Inicia sesión como administrador.". La base no cambia.
- **Verificación:** capturas. **Restricción:** la pantalla bloquea antes de llamar al backend, así que la denegación del servidor (403) se respalda con el control C02, no con esta prueba.

### P05 - Administración visible para el público y persistencia (RC3, lectura y cambio de estado; F01, F09, F10; CA01, CA09, CA10)
- **Precondiciones:** P01 a P04 terminadas. Dos ventanas: una de **administrador** y otra privada de **visitante** (sin sesión).
- **Procedimiento:** (1) el visitante abre `productos.html` y anota el precio de Ñoquis (**$4.800**); (2) el administrador ingresa (`admin@lanonna.test`), abre "Admin: productos" y cambia el precio de Ñoquis a **5100** con "Guardar cambios"; (3) el visitante recarga: debe ver **$5.100**; (4) el administrador abre "Admin: pedidos", abre el pedido 1 y presiona "Pasar a preparación"; (5) A inicia sesión y abre Mis pedidos: debe ver **En preparación**; (6) detener `run_all.py` con `Ctrl+C`, volver a iniciarlo, y repetir (3) y (5).
- **Esperado:** el visitante ve $5.100 antes y después del reinicio; A ve "En preparación" antes y después. Base: Ñoquis con precio 5100; pedido 1 en `EN_PREPARACION`.
- **Verificación:** capturas (visitante antes y después, admin, cliente antes y después del reinicio); `bd_fin.txt`; `cadena_solicitudes.txt` con `PUT /api/v1/products/3` 200 y `PUT /api/v1/orders/1/status` 200 del usuario admin.

### P07 - Dependencia privada caída y recuperación (RC3, fallo controlado; F01; CA01)
- **Precondiciones:** P05 terminada y backend en marcha.
- **Procedimiento:** (1) en PowerShell, detener solo inventory: `$p = (Get-NetTCPConnection -LocalPort 8003 -State Listen).OwningProcess; Stop-Process -Id $p`; (2) el visitante recarga `productos.html`; (3) volver a iniciar inventory: en otra terminal, `cd Backend\inventory` y `python -m uvicorn main:app --host 127.0.0.1 --port 8003`; (4) el visitante recarga.
- **Esperado:** con inventory caído, "No pudimos cargar los productos. Intenta de nuevo más tarde."; después de reiniciarlo, el catálogo reaparece con los precios guardados (Ñoquis $5.100).
- **Verificación:** capturas; `cadena_solicitudes.txt` con `GET /api/v1/products` **503** y luego **200**.
- **Si el comando para detener inventory está bloqueado por el sistema:** anotar la prueba como **bloqueada** con ese motivo; no se reemplaza por otra.

### Controles automáticos (RUN03)
- **C01.** `python Backend/run_tests.py`. Esperado: **138 pruebas, 138 pasan**. Evidencia: salida completa.
- **C02.** `python Backend/smoke_test.py` con los servicios en marcha. Esperado: **46 de 46** comprobaciones, incluyendo: acceso directo a cada servicio privado sin credencial (401), cliente B no ve el pedido de A (403), cliente no edita productos (403), aviso de pago sin firma, con firma falsa y con monto alterado rechazados, aviso duplicado no se procesa dos veces, GraphQL sin dato restringido para el cliente, introspección rechazada, y "anular devuelve el stock". Evidencia: `smoke_results.txt`. Después, `python Backend/mostrar_datos.py inventario` debe mostrar el stock del cuarto producto en **50** (cierre de la incidencia INC05). Son controles **por API**: sirven de apoyo, no sustituyen el recorrido por el frontend.

## 8. Estado final esperado de las bases al terminar P01 a P07 de un RUN

Sirve para comparar lo esperado con lo observado en `bd_fin.txt`.

| Servicio | Contenido esperado |
|---|---|
| auth | 3 credenciales: administrador, cliente A y cliente B |
| clients | 2 perfiles (A y B) |
| inventory | Ravioles stock 48; Fettuccine 49; Ñoquis 50 y precio 5100; Lasaña 49 |
| orders | Pedido 1: `EN_PREPARACION`, total 16300, 2 detalles (Ravioles x2 a 5900; Fettuccine x1 a 4500). Pedido 2: `PAGADO`, total 5200, 1 detalle (Lasaña x1 a 5200). Ambos del cliente A |
| payments | 3 pagos (pedido 1 `APROBADO` 16300; pedido 2 `RECHAZADO` 5200; pedido 2 `APROBADO` 5200) y 3 eventos |
| provider | 3 pagos (`PAGADO`, `RECHAZADO`, `PAGADO`) |

## 9. Reglas de ejecución, estados e indicadores (fijadas antes de ejecutar)

- **Estados de una ejecución de prueba:** aprobada, fallida, bloqueada (no pudo ejecutarse por un impedimento, con motivo) o no ejecutada (con motivo).
  Los casos de rechazo previstos cuentan como **aprobados cuando el sistema rechaza correctamente**.
- **Repeticiones:** P01 a P07 se ejecutan en **dos ejecuciones independientes** desde el estado inicial controlado: RUN01 en escritorio y RUN02 en móvil emulado. C01 y C02 se ejecutan en RUN03.
- **Resultados intermitentes:** una prueba que falla en cualquiera de sus ejecuciones cuenta como **fallida** en el consolidado; se conservan ambos resultados. Una prueba es **aprobada** solo si aprueba en **todas** sus ejecuciones planificadas.
- **Indicadores** (los calcula `python Backend/indicadores.py` desde `ejecuciones.csv`): cobertura del diseño (requisitos con criterios y pruebas / total), ejecución del plan (pruebas distintas aprobadas o fallidas / planificadas; las bloqueadas y no ejecutadas se informan aparte), aprobación observada (aprobadas / ejecutadas) y logro demostrado (requisitos con todas sus pruebas aprobadas y al menos una prueba de interfaz / total). Un requisito sustentado solo por controles por API cuenta como **parcial**.
- **Requisitos en alcance:** R01 a R12. R13 (rendimiento) queda fuera de esta validación (ver sección 1).

## 10. Procedimiento de una ejecución (RUN)

1. Detener `run_all.py` (`Ctrl+C`).
2. `python Backend/restaurar_datos.py` y luego `python Backend/run_all.py` (esperar las 8 líneas `OK`).
3. `python Backend/evidencia.py inicio RUNxx --navegador "<navegador y versión>" --viewport <ancho>x<alto>` (en RUN02 agregar `--emulacion`).
4. Ejecutar las fichas en el orden indicado, guardando las capturas en `Validacion/evidencias/RUNxx/`.
5. `python Backend/evidencia.py fin RUNxx`.
6. Registrar en `RESULTADOS.md` lo observado y en `ejecuciones.csv` el estado de cada prueba.
7. **No abrir ni mostrar ningún `.env`** y comprobar que las capturas no muestran la clave del administrador.

## 11. Matriz de trazabilidad

| Requisito | Flujo | Pantalla | Rol | Servicio | Criterio | Pruebas | Ejecuciones | Evidencias | Conclusión |
|---|---|---|---|---|---|---|---|---|---|
| R01 Ver catálogo | F01 | P01, P02 | Visitante | S01, S02 | CA01 | P05, P07 | RUN01, RUN02 | `evidencias/RUNxx/` | Ver CONCLUSIONES.md |
| R02 Crear cuenta | F02 | P03 | Visitante | S03 | CA02 | P01 | RUN01, RUN02 | `evidencias/RUNxx/` | Ver CONCLUSIONES.md |
| R03 Sesión | F03 | P03 | Cliente, admin | S04 | CA03 | P01, P04 | RUN01, RUN02 | `evidencias/RUNxx/` | Ver CONCLUSIONES.md |
| R04 Ver perfil | F04 | P03 | Cliente | S05 | CA04 | P01 | RUN01, RUN02 | `evidencias/RUNxx/` | Ver CONCLUSIONES.md |
| R05 Crear pedido | F05 | P04 | Cliente | S07 | CA05 | P01 | RUN01, RUN02 | `evidencias/RUNxx/` | Ver CONCLUSIONES.md |
| R06 Mis pedidos | F06 | P05 | Cliente | S08, S09 | CA06 | P03 | RUN01, RUN02 | `evidencias/RUNxx/` | Ver CONCLUSIONES.md |
| R07 Anular pedido | F07 | P05 | Cliente | S10 | CA07 | C02 | RUN03 | `smoke_results.txt` | Ver CONCLUSIONES.md |
| R08 Pagar | F08 | P05, proveedor | Cliente | S11, S12 | CA08 | P01, P02 | RUN01, RUN02 | `evidencias/RUNxx/` | Ver CONCLUSIONES.md |
| R09 Admin productos | F09 | P06 | Admin | S13 a S15, S18 | CA09 | P05 | RUN01, RUN02 | `evidencias/RUNxx/` | Ver CONCLUSIONES.md |
| R10 Admin pedidos | F10 | P07 | Admin | S16, S17 | CA10 | P05 | RUN01, RUN02 | `evidencias/RUNxx/` | Ver CONCLUSIONES.md |
| R11 Resumen GraphQL | F11 | P05 | Cliente | G01 | CA11 | P03, C02 | RUN01, RUN02, RUN03 | `evidencias/RUNxx/`, `smoke_results.txt` | Ver CONCLUSIONES.md |
| R12 Seguridad | F12 | todas | Todos | Todos | CA12 | P03, P04, P06, C02 | RUN01 a RUN03 | `evidencias/RUNxx/`, `smoke_results.txt` | Ver CONCLUSIONES.md |

## 12. Amenazas a la validez conocidas de antemano

- **Quien ejecuta es quien implementó el sistema** y es la única persona del equipo: no hay observador independiente.
- **Datos pequeños y sintéticos**, y un solo equipo con todos los servicios locales.
- **Móvil emulado**, no dispositivos físicos.
- **Proveedor de pagos simulado:** las conclusiones de pago valen solo para el contrato simulado.
- **Sesión expirada simulada** con un token inválido, no esperando la expiración real.
- **La denegación del servidor** (403) y los límites de GraphQL se comprueban por API (control C02), no desde la pantalla.
- **Vinculación entre fuentes:** el identificador de correlación llega a los logs del gateway y a la cabecera de respuesta, pero los servicios internos no lo registran; el vínculo con ellos es el número de pedido, la referencia de pago y la hora.
- **Sin pruebas automatizadas del frontend**: la interfaz se valida de forma manual siguiendo estas fichas.

## 13. Control de cambios del protocolo

| Versión | Fecha | Cambio | Motivo | Pruebas a repetir |
|---|---|---|---|---|
| 1.0 | (la del commit que guarda este archivo) | Versión inicial | - | - |
