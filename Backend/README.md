# la Nonna — Integracion backend y frontend (Evaluación 3)

Backend del sitio de pastas frescas "la Nonna": un API Gateway como única entrada pública, seis servicios privados y un proveedor de pagos de prueba, todos en Python
(FastAPI); cada servicio de negocio tiene su propia base de datos SQLite y credenciales distintas.

- **Caso:** Ex33 - Pastas frescas "La Nonna" - ravioles, lasañas y tallarines
- **Integrantes:** Cristobal Ramirez Lanau
- **Versión del frontend:** carpeta `Frontend/`, rama `Backend`, commit `1b07f77` (frontend: resumen de pedido por GraphQL y comprar de nuevo)
- **Integración con el frontend:** el frontend ya consume el backend en el catálogo, el registro y el inicio de sesión, el carrito
  y la creación de pedidos, "Mis pedidos" (detalle, anulación y resumen con datos actuales por GraphQL) y el pago con el proveedor
  de prueba (todo probado a mano en el navegador), y la administración de productos y de pedidos. Queda para la entrega 3 la
  edición del perfil, que ya existe en el backend (S06) pero todavía no tiene pantalla (ver [limitaciones declaradas](#limitaciones-declaradas)).

## Índice

[Cómo ejecutar](#cómo-ejecutar) · [Arquitectura](#arquitectura) · [Módulo 1](#módulo-1--servicios-derivados-del-frontend) ·
[2](#módulo-2--clases-y-cardinalidades) · [3](#módulo-3--sistemas-e-integraciones) · [4](#módulo-4--stakeholders-y-permisos-http) ·
[5](#módulo-5--api-gateway) · [6](#módulo-6--rutas-y-secretos-de-integración) · [7](#módulo-7--datos-sensibles-y-secretos-del-cliente) ·
[8](#módulo-8--separación-privada-y-agregación-graphql) · [9](#módulo-9--analítica-y-grpc) · [10](#módulo-10--integración-y-pruebas) ·
[Limitaciones](#limitaciones-declaradas)

## Cómo ejecutar

Probado con Python 3.12.10 en Windows 11 (PowerShell). Todo corre en `localhost`.

```powershell
# 1. Una sola vez, desde la raíz del repositorio
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. Crear los .env de cada servicio con secretos aleatorios y consistentes (no se muestran en pantalla)
cd Backend
python setup_env.py

# 3. Iniciar los 8 servicios en esta terminal (Ctrl+C los detiene)
python run_all.py
```

| Servicio | Puerto | Acceso |
|---|---|---|
| gateway | 8000 | **único punto de entrada público** |
| auth | 8001 | privado |
| clients | 8002 | privado |
| inventory | 8003 | privado |
| orders | 8004 | privado |
| payments | 8005 | privado |
| graphql | 8006 | privado |
| provider | 8007 | proveedor de pagos de prueba: el navegador abre su página de pago, como la de uno real |

- **Frontend:** en otra terminal, `cd Frontend` y `python -m http.server 5500 --bind 127.0.0.1`; abrir `http://127.0.0.1:5500/productos.html`.
- **Cuenta de administración:** correo `admin@lanonna.test`; la clave está en `auth/.env` (variable `ADMIN_PASSWORD`).
- **Datos de prueba ficticios:** `inventory` crea 4 productos al iniciar con la base vacía; los precios son inventados.
- **Persistencia:** una base SQLite por servicio (`<servicio>/<servicio>.db`), creada por el `init_db()` de su `db.py` con `CREATE TABLE IF NOT EXISTS`. Las bases y los `.env` no se suben a Git.
- **Health checks:** `GET /health` en cada servicio. **Logs:** `Backend/logs/<servicio>.log`, con identificador de correlación y sin tokens, claves, contraseñas ni cuerpos de solicitudes.
- **Pruebas unitarias y de integración:** cada servicio se prueba en su propio proceso, porque todos tienen archivos con el mismo
  nombre (`main.py`, `db.py`...) y mezclarlos en un solo `pytest` usaría el módulo equivocado. Con el `.venv` activo:

```powershell
cd Backend
python run_tests.py              # los 8 servicios, con un resumen
python run_tests.py gateway      # solo uno
```

- **Prueba de extremo a extremo** contra los servicios reales (con `run_all.py` corriendo): `python smoke_test.py` → `smoke_results.txt`.
- **Prueba de carga:** `python load_test.py --help` (resultados y metodología en el [Módulo 9](#módulo-9--analítica-y-grpc)).
- **Secretos:** `python setup_env.py` crea los `.env` que faltan; `python setup_env.py --completar` agrega solo los valores nuevos sin tocar los existentes; `python setup_env.py --force` (con `run_all.py` detenido) rota todos y borra las bases.
- **Reponer el stock de prueba:** `python reponer_stock.py` (con el backend corriendo) deja todos los productos en 50 unidades.

## Arquitectura

```mermaid
flowchart LR
    NAV["Navegador<br/>Frontend :5500"] -->|HTTP + token del usuario| GW["API Gateway :8000"]
    NAV -->|página de pago| PROV["Proveedor de pagos de prueba :8007"]
    PROV -->|aviso firmado| GW
    subgraph PRIV["Servicios privados: solo aceptan una credencial de servicio"]
        GW --> AUTH["auth :8001"]
        GW --> CLI["clients :8002"]
        GW --> INV["inventory :8003"]
        GW --> ORD["orders :8004"]
        GW --> PAY["payments :8005"]
        GW --> GQL["graphql :8006"]
        AUTH --> CLI
        ORD --> INV
        PAY --> ORD
        PAY -->|registra el pago| PROV
        GQL --> ORD
        GQL --> INV
    end
    ENV[(".env por servicio<br/>SecretProvider")] -.-> GW
```

Las flechas son llamadas de red. Cada tramo usa una credencial distinta (ver [Módulo 6](#módulo-6--rutas-y-secretos-de-integración)).

---

## Módulo 1 — Servicios derivados del frontend

Pantallas: **P01** Inicio (`index.html`: carrusel de productos y horarios), **P02** Productos (`productos.html`: catálogo y modal de producto),
**P03** Cuenta (`cuenta.html`: ingresar, crear cuenta y perfil), **P04** Carrito (`carrito.html`: revisar productos, dirección y confirmar el pedido),
**P05** Mis pedidos (`pedidos.html`: lista, detalle, anular, pagar y resumen con datos actuales por GraphQL), **P06** Admin: productos (`admin.html`: crear, editar, retirar y ajustar stock),
**P07** Admin: pedidos (`admin-pedidos.html`: lista con filtro, detalle y cambio de estado). "Horarios Tienda" es contenido estático y no necesita servicio.
La edición del perfil (S06) todavía no tiene pantalla: es la única brecha que queda para la entrega 3.

| ID | Sistema | Pantalla y acción | Verbo y ruta | Acceso | Entrada | Salida | Errores | Datos | En el frontend |
|---|---|---|---|---|---|---|---|---|---|
| S01 | inventory | P01/P02: cargar catálogo | `GET /api/v1/products` | Anónimo | Query `available` (boolean, opcional) | 200: lista de `{id, nombre, descripcion, precio, disponible}`; `[]` si no hay | 400 filtro inválido | Públicos | Integrado (P02) |
| S02 | inventory | P02: abrir modal de producto | `GET /api/v1/products/{id}` | Anónimo | Ruta `id` (entero) | 200: producto | 404 | Públicos | Integrado |
| S03 | auth | P03: crear cuenta | `POST /api/v1/auth/register` | Anónimo | `nombre`, `email`, `password` (8 a 128), `telefono` (opcional) | 201: `{id, nombre, email}` sin contraseña | 400, 409 correo ya registrado, 503 | Personales; `password` es credencial | Integrado |
| S04 | auth | P03: ingresar | `POST /api/v1/auth/login` | Anónimo | `email`, `password` | 200: `{accessToken, tokenType, expiresIn}` | 400, 401 (mismo mensaje si el correo no existe o la clave falla), 429 | Credencial y sesión | Integrado |
| S05 | clients | P03: ver perfil | `GET /api/v1/clients/me` | Cliente | Cabecera `Authorization` | 200: `{id, nombre, email, telefono}` | 401, 403, 404 | Personales | Integrado |
| S06 | clients | Editar perfil | `PUT /api/v1/clients/me` | Cliente | `nombre`, `telefono` | 200: perfil actualizado (el correo no cambia) | 400, 401 | Personales | Entrega 3 |
| S07 | orders | "Agregar a compra": confirmar pedido | `POST /api/v1/orders` | Cliente | `items[{productId, cantidad 1..20}]`, `direccionEntrega` | 201: `{id, estado, total, items, ...}`; el total lo calcula el servidor | 400, 401, 409 sin stock, 422 no disponible, 503 | Dirección restringida | Integrado (P04) |
| S08 | orders | Mis pedidos | `GET /api/v1/orders` | Cliente (solo los propios) | Query `page`, `size` (≤ 50) | 200: lista `{id, estado, total, creadoEn}` | 401 | Restringidos | Integrado (P05) |
| S09 | orders | Detalle de pedido | `GET /api/v1/orders/{id}` | Dueño o admin | Ruta `id` | 200: pedido completo | 401, 403, 404 | Restringidos | Integrado (P05) |
| S10 | orders | Anular pedido | `DELETE /api/v1/orders/{id}` | Dueño, si `PENDIENTE_PAGO` | Ruta `id` | 200: pedido con `estado: ANULADO` (el registro se conserva) | 401, 403, 404, 409, 503 | Restringidos | Integrado (P05) |
| S11 | payments | Pagar pedido | `POST /api/v1/orders/{id}/payments` | Dueño | Ruta `id`; sin monto en el cuerpo | 201: `{paymentId, estado, urlPago}` | 401, 403, 404, 409, 503 | Monto tomado de orders | Integrado (P05 y página del proveedor) |
| S12 | payments | Sin pantalla: aviso del proveedor | `POST /api/v1/payments/webhook` | Proveedor (firma) | Cabecera `X-Signature`; `eventId`, `orderId`, `status`, `amount` (opcional) | 200 si la firma es válida (también si es duplicado) | 400, 401, 404, 409, 503 | Interno | No aplica |
| S13 | inventory | Admin: crear producto | `POST /api/v1/products` | Admin | `nombre`, `descripcion`, `precio`, `stock` | 201: producto | 400, 401, 403 | Públicos; `stock` interno | Integrado (P06) |
| S14 | inventory | Admin: editar o retirar producto | `PUT /api/v1/products/{id}` | Admin | `nombre`, `descripcion`, `precio`, `disponible` | 200: producto | 400, 401, 403, 404 | Públicos | Integrado (P06) |
| S15 | inventory | Admin: ajustar stock | `PUT /api/v1/products/{id}/stock` | Admin | `stock` (entero ≥ 0) | 200: `{id, stock}` | 400, 401, 403, 404 | Interno | Integrado (P06) |
| S16 | orders | Admin: listar pedidos | `GET /api/v1/admin/orders` | Admin | Query `estado`, `page`, `size` | 200: lista con `clienteId` | 400, 401, 403 | Restringidos | Integrado (P07) |
| S17 | orders | Admin: cambiar estado | `PUT /api/v1/orders/{id}/status` | Admin | `estado` | 200: pedido actualizado | 400, 401, 403, 404, 409 transición inválida | Restringidos | Integrado (P07) |
| S18 | inventory | Admin: ver los productos con su stock | `GET /api/v1/admin/products` | Admin | Sin cuerpo | 200: lista de `{id, nombre, descripcion, precio, disponible, stock}` | 401, 403 | Públicos y `stock` interno | Integrado (P06) |
| G01 | graphql | Resumen de pedido | `POST /api/v1/graphql` | Cliente o admin | Consulta GraphQL (`resumenPedido`) | 200: `{data, errors?}` | 400, 401, 504 | Ver Módulo 8 | Integrado (P05) |

**Reglas transversales**

- El navegador nunca envía precios, totales ni estados de pago: el servidor los calcula (si llegan, se ignoran).
- No existe `DELETE` de productos: un producto se retira con `disponible=false` (S14). No se inventaron operaciones destructivas.
- Estados del pedido: `PENDIENTE_PAGO → PAGADO → EN_PREPARACION → DESPACHADO → ENTREGADO`. `ANULADO` se alcanza desde `PENDIENTE_PAGO`
  (el cliente o el admin) y desde `PAGADO` (solo el admin). Solo `payments` puede pasar un pedido a `PAGADO`.
- Pagos duplicados: `payments` registra cada `eventId`; un aviso repetido responde 200 sin reprocesarse.
- Todos los errores de validación del servidor responden `{"detail": "..."}` sin detalles internos.

**Ejemplos con datos ficticios**

S01, respuesta:

```json
[{ "id": 1, "nombre": "Ravioles", "descripcion": "Pasta fresca rellena, lista para cocinar.", "precio": 5900, "disponible": true }]
```

S03, entrada y salida:

```json
{ "nombre": "Ana Pérez", "email": "ana@example.com", "password": "ClaveDePrueba123", "telefono": "+56911111111" }
```

```json
{ "id": 7, "nombre": "Ana Pérez", "email": "ana@example.com" }
```

S04, entrada y salida:

```json
{ "email": "ana@example.com", "password": "ClaveDePrueba123" }
```

```json
{ "accessToken": "<jwt>", "tokenType": "Bearer", "expiresIn": 1800 }
```

S07, entrada (si trae `total` o `estado`, se ignoran):

```json
{
  "items": [
    { "productId": 1, "cantidad": 2 },
    { "productId": 2, "cantidad": 3 }
  ],
  "direccionEntrega": "Calle Falsa 123, Paine"
}
```

S12, entrada (con la cabecera `X-Signature`, HMAC-SHA256 del cuerpo exacto):

```json
{
  "eventId": "evt_123456",
  "orderId": 15,
  "status": "PAID"
}
```

---

## Módulo 2 — Clases y cardinalidades

Decisiones de modelado:

- **No hay carrito en el servidor.** El carrito vivirá en el navegador y el pedido se crea al confirmar, con al menos un ítem; por eso no existe un pedido vacío.
- **El historial no cambia si un producto se retira.** `DetallePedido` guarda una copia del nombre y del precio unitario al momento de la compra.
- **Modelo interno distinto de los DTO.** `Producto.stock` nunca sale en el catálogo (`ProductoDTO`); `Credencial.passwordHash` no sale en ninguna respuesta.
- **Una sola identidad.** `Cliente.id` es el mismo número que `Credencial.id`. Auth guarda credenciales y rol; `clients` guarda el perfil. Los administradores tienen credencial y no tienen perfil.

```mermaid
classDiagram
    direction LR

    class Credencial {
        +int id
        +string email
        -string passwordHash
        +string rol
    }
    class Cliente {
        +int id
        +string nombre
        +string email
        +string telefono
    }
    class Producto {
        +int id
        +string nombre
        +string descripcion
        +int precio
        +bool disponible
        -int stock
    }
    class Pedido {
        +int id
        +int clienteId
        +string estado
        +int total
        +string direccionEntrega
        +string creadoEn
    }
    class DetallePedido {
        +int id
        +int productoId
        +string nombreProducto
        +int precioUnitario
        +int cantidad
    }
    class Pago {
        +int id
        +int pedidoId
        +int clienteId
        +string estado
        +int monto
        +string referencia
    }
    class EventoPago {
        +string eventId
        +string recibidoEn
    }
    class ProductoDTO {
        +int id
        +string nombre
        +string descripcion
        +int precio
        +bool disponible
    }
    class PedidoDTO {
        +int id
        +string estado
        +int total
        +List items
    }

    class AuthService {
        <<service>>
        +S03_registrar()
        +S04_login()
    }
    class ClientService {
        <<service>>
        +S05_verPerfil()
        +S06_editarPerfil()
    }
    class ProductService {
        <<service>>
        +S01_listarProductos()
        +S02_verProducto()
        +S13_crearProducto()
        +S14_editarProducto()
        +S15_ajustarStock()
        +S18_listarProductosAdmin()
    }
    class OrderService {
        <<service>>
        +S07_crearPedido()
        +S08_listarMisPedidos()
        +S09_verPedido()
        +S10_anularPedido()
        +S16_listarPedidosAdmin()
        +S17_cambiarEstado()
    }
    class PaymentService {
        <<service>>
        +S11_iniciarPago()
        +S12_recibirAviso()
    }
    class GraphQLGateway {
        <<service>>
        +G01_resumenPedido()
    }

    Credencial "1" --> "0..1" Cliente
    Cliente "1" --> "0..*" Pedido
    Pedido "1" *-- "1..*" DetallePedido
    DetallePedido "0..*" --> "1" Producto
    Pedido "1" --> "0..*" Pago
    Pago "1" *-- "0..*" EventoPago

    AuthService ..> Credencial
    ClientService ..> Cliente
    ProductService ..> Producto
    ProductService ..> ProductoDTO
    OrderService ..> Pedido
    OrderService ..> DetallePedido
    OrderService ..> PedidoDTO
    PaymentService ..> Pago
    PaymentService ..> EventoPago
    GraphQLGateway ..> PedidoDTO
    GraphQLGateway ..> ProductoDTO
```

Leyenda: `*--` composición (la parte no existe sin el todo), `-->` asociación, `..>` dependencia (el servicio usa la clase; no es una relación entre registros). `+` público, `-` interno.

| Origen | Destino | Multiplicidades | Regla que la justifica |
|---|---|---|---|
| Credencial | Cliente | 1 — 0..1 | Un cliente tiene una credencial; un administrador tiene credencial sin perfil de cliente |
| Cliente | Pedido | 1 — 0..* | Un cliente recién registrado no tiene pedidos; cada pedido pertenece a un solo cliente |
| Pedido | DetallePedido | 1 — 1..* | Un pedido confirmado tiene al menos un ítem; cada ítem pertenece a un solo pedido (composición) |
| DetallePedido | Producto | 0..* — 1 | Un producto puede estar en muchos detalles o en ninguno; cada detalle apunta a un producto (con copia de nombre y precio) |
| Pedido | Pago | 1 — 0..* | Un pedido puede tener varios intentos de pago; como máximo uno queda aprobado (índice único en la base). Cada pago es de un solo pedido |
| Pago | EventoPago | 1 — 0..* | Cada aviso del proveedor se registra por `eventId` para no procesarlo dos veces |

No existe relación directa Cliente–Pago: el pago se alcanza a través del pedido, para no duplicar el dato. La correspondencia entre operación UML y servicio está en el
nombre de cada operación (`S01_…` a `S18_…`, `G01_…`).

---

## Módulo 3 — Sistemas e integraciones

| Sistema | Responsabilidad | Datos bajo su autoridad | Servicios | Dependencias | Contrato de integración | Credencial | Respuesta ante fallos |
|---|---|---|---|---|---|---|---|
| auth | Registro de credenciales, login y emisión de tokens | `Credencial` (hash y rol) | S03, S04 | clients (crea el perfil al registrar) | REST vía gateway; `POST /internal/clients` hacia clients | `JWT_SIGNING`, `AUTH_CLIENTS` | Login falla con 401 genérico; si clients no responde en 3 s, devuelve 503 y borra la credencial recién creada |
| clients | Perfil del cliente | `Cliente` | S05, S06 | ninguna | REST; ruta interna `POST /internal/clients` (solo auth) | `GW_CLIENTS`, `AUTH_CLIENTS` | 404 si no hay perfil; 503 si su base falla |
| inventory | Catálogo, disponibilidad y stock | `Producto` | S01, S02, S13–S15, S18 y rutas internas de stock | ninguna | REST; interno `POST /internal/stock/reserve` y `/release` (solo orders) | `GW_INVENTORY`, `ORDERS_INVENTORY`, `GRAPHQL_INVENTORY` | La reserva es atómica: descuenta solo si hay stock para todos los ítems |
| orders | Pedidos y su ciclo de vida; **estado oficial del pedido** | `Pedido`, `DetallePedido` | S07–S10, S16, S17 | inventory | REST; interno `GET /internal/orders/{id}` y `POST /internal/orders/{id}/mark-paid` (solo payments) | `GW_ORDERS`, `PAYMENTS_ORDERS`, `GRAPHQL_ORDERS`, `ORDERS_INVENTORY` | Si inventory no responde en 3 s: 503 y no crea el pedido. Si falla al anular, el pedido no cambia |
| payments | Inicio de pagos, validación del aviso; **estado oficial del pago** | `Pago`, `EventoPago` | S11, S12 | orders; proveedor de pagos de prueba (servicio `provider`) | REST; llamada al proveedor con llave propia; webhook firmado con HMAC-SHA256 | `GW_PAYMENTS`, `PAYMENTS_ORDERS`, `PAYMENTS_WEBHOOK_SECRET`, `PROVIDER_API_KEY` | Si orders no responde al aviso: 503 y el evento no se registra, para que el proveedor reintente |
| graphql | Agregaciones de solo lectura | ninguno | G01 | orders, inventory | GraphQL interno hacia REST interno | `GW_GRAPHQL`, `GRAPHQL_ORDERS`, `GRAPHQL_INVENTORY` | Error parcial: si inventory cae, entrega el pedido con `producto: null` y un error |
| provider (proveedor de prueba) | Registrar pagos, mostrar la página de pago y avisar el resultado a la tienda con un mensaje firmado | Pagos que cobra (referencia, pedido, monto, estado) | Ninguno de la tienda; expone `POST /payments` y `/checkout/{referencia}` | Ninguna (payments lo llama; él llama al webhook del gateway) | REST; aviso firmado a `POST /api/v1/payments/webhook` | `PROVIDER_API_KEY`, `PAYMENTS_WEBHOOK_SECRET` | Si la tienda no acepta el aviso, el pago sigue pendiente y el reintento usa el mismo `eventId` |

**Reglas de consistencia**

- **Stock:** orders pide la reserva a inventory al crear el pedido (descuento atómico). Si el pedido se anula, orders pide liberar el stock. Así no se confirman unidades que ya no existen.
- **Pagos:** el frontend nunca marca un pedido como pagado. `payments` valida la firma del aviso y solo `orders` cambia el estado a `PAGADO`, cuando `payments` se lo pide por la ruta interna.
- **Aviso duplicado:** responde 200 sin volver a llamar a orders. **Monto alterado:** responde 409 y no marca pagado. **Pedido ya anulado:** el pago queda en `REVISION_MANUAL`.
- **Identidad entre sistemas:** cada llamada interna lleva `X-Service-Token`; el servicio receptor decide qué rutas permite a cada llamador.

Secuencia: crear un pedido y pagarlo.

```mermaid
sequenceDiagram
    participant N as Navegador
    participant G as API Gateway
    participant O as orders
    participant I as inventory
    participant P as payments
    participant V as Proveedor

    N->>G: POST /api/v1/orders (token)
    G->>G: verificar token y quitar cabeceras de identidad del cliente
    G->>O: POST /orders (X-User-Id, X-Service-Token)
    O->>I: POST /internal/stock/reserve
    I-->>O: 200 reservado, con precios
    O-->>N: 201 PENDIENTE_PAGO (total calculado)
    N->>G: POST /api/v1/orders/15/payments
    G->>P: POST /orders/15/payments
    P->>O: GET /internal/orders/15 (monto y dueño)
    P->>V: POST /payments (llave del proveedor, monto del pedido)
    P-->>N: 201 urlPago (página del proveedor)
    N->>V: abre la página de pago y elige Pagar
    V->>G: POST /api/v1/payments/webhook (firma)
    G->>P: reenvío con el cuerpo exacto
    P->>P: validar firma, monto y eventId
    P->>O: POST /internal/orders/15/mark-paid
    O-->>P: 200 PAGADO
    P-->>V: 200
```

---

## Módulo 4 — Stakeholders y permisos HTTP

| Stakeholder | Interés | Rol asociado | Uso de información |
|---|---|---|---|
| Visitante | Ver los productos | `visitante` (sin sesión) | Catálogo público |
| Cliente | Comprar y seguir sus pedidos | `cliente` | Sus datos, sus pedidos y sus pagos |
| Administrador de la tienda | Gestionar catálogo, stock y pedidos | `admin` | Todos los pedidos y el catálogo |
| Repartidor | Recibir pedidos por despachar | Sin permisos operativos | Recibe la información desde el administrador |
| Dueño del negocio | Supervisar ventas | Sin permisos operativos | Recibe reportes a través del administrador |
| Proveedor de pagos | Informar el resultado de un pago | Identidad técnica (firma del aviso) | Solo envía avisos de pago |
| Gateway y servicios internos | Operar el sistema | Identidades técnicas (`X-Service-Token`) | Llamadas internas autorizadas por ruta |

**P** = permitido, **—** = denegado. Un verbo permitido en una ruta no autoriza otras.

| ID | Verbo y ruta | Visitante | Cliente | Admin | Proveedor | Condición | Dónde se verifica |
|---|---|---|---|---|---|---|---|
| S01 | GET `/api/v1/products` | P | P | P | — | Solo campos públicos | inventory |
| S02 | GET `/api/v1/products/{id}` | P | P | P | — | Solo campos públicos | inventory |
| S03 | POST `/api/v1/auth/register` | P | P | P | — | El rol siempre es `cliente`; no viene del cuerpo | auth |
| S04 | POST `/api/v1/auth/login` | P | P | P | — | Límite de 10 intentos por minuto | gateway y auth |
| S05 | GET `/api/v1/clients/me` | — | P | — | — | El id sale del token | gateway y clients |
| S06 | PUT `/api/v1/clients/me` | — | P | — | — | Solo el propio perfil | clients |
| S07 | POST `/api/v1/orders` | — | P | — | — | Precios y total los calcula el servidor | gateway y orders |
| S08 | GET `/api/v1/orders` | — | P | — | — | Solo pedidos con `clienteId` = id del token | orders |
| S09 | GET `/api/v1/orders/{id}` | — | P | P | — | Cliente: solo si es dueño. Admin: cualquiera | orders |
| S10 | DELETE `/api/v1/orders/{id}` | — | P | — | — | Dueño y estado `PENDIENTE_PAGO` (anula, no borra) | orders |
| S11 | POST `/api/v1/orders/{id}/payments` | — | P | — | — | Pedido propio en `PENDIENTE_PAGO` | payments (consulta a orders) |
| S12 | POST `/api/v1/payments/webhook` | — | — | — | P | Firma válida y `eventId` no repetido | payments |
| S13 | POST `/api/v1/products` | — | — | P | — | Rol `admin` | gateway e inventory |
| S14 | PUT `/api/v1/products/{id}` | — | — | P | — | Rol `admin` | gateway e inventory |
| S15 | PUT `/api/v1/products/{id}/stock` | — | — | P | — | Rol `admin` | gateway e inventory |
| S16 | GET `/api/v1/admin/orders` | — | — | P | — | Rol `admin` | gateway y orders |
| S17 | PUT `/api/v1/orders/{id}/status` | — | — | P | — | Rol `admin` y transición válida | gateway y orders |
| S18 | GET `/api/v1/admin/products` | — | — | P | — | Rol `admin` | gateway e inventory |
| G01 | POST `/api/v1/graphql` | — | P | P | — | Autorización por operación y por campo (Módulo 8) | gateway y graphql; propiedad en orders |

Casos explícitos de denegación (todos comprobados, ver [Módulo 7](#módulo-7--datos-sensibles-y-secretos-del-cliente)):

- Cliente autenticado que llama `PUT /api/v1/products/{id}` (S14): 403. Poder ver el catálogo no da permisos de administración.
- Cliente que consulta el pedido de otro (S09): 403 sin devolver datos. El gateway no conoce la propiedad; la comprueba `orders`.
- Visitante sin token que llama `POST /api/v1/orders` (S07): 401 en el gateway.
- Ocultar un botón en el frontend no sustituye estas comprobaciones: el backend las aplica siempre.
- Anular un pedido no lo borra: queda con `estado = ANULADO` para conservar el historial.

---

## Módulo 5 — API Gateway

**Decisión: un solo gateway.** Las rutas se separan por políticas (anónima, autenticada con rol, firmada). Más de uno añadiría complejidad sin una razón concreta en una tienda de este tamaño.
El GraphQL Gateway es un componente aparte y privado: solo se llega a él a través del API Gateway.

```mermaid
classDiagram
    direction LR

    class ApiGateway {
        +handle(request)
    }
    class RouteDefinition {
        +string id
        +string method
        +string pattern
        +string access
        +tuple roles
        +string service
        +string internal
        +string bucket
    }
    class AuthenticationPolicy {
        +verify(authorization)
    }
    class AuthorizationPolicy {
        +check(route, role)
    }
    class RateLimitPolicy {
        +allow(key, limit)
    }
    class ServiceTarget {
        +string name
        +string base_url
        +string token
    }
    class SecretProvider {
        +get_secret(ref)
    }
    class GraphQLGateway {
        +execute(query, identity)
    }
    class Schema {
        +types
    }
    class Resolver {
        +resolve(field, identity)
    }

    ApiGateway "1" *-- "1..*" RouteDefinition
    ApiGateway "1" --> "1" AuthenticationPolicy
    ApiGateway "1" --> "1" AuthorizationPolicy
    ApiGateway "1" --> "1" RateLimitPolicy
    RouteDefinition "0..*" --> "1" ServiceTarget
    GraphQLGateway "1" *-- "1" Schema
    Schema "1" *-- "1..*" Resolver
    Resolver "0..*" --> "1..*" ServiceTarget
    ApiGateway ..> SecretProvider
    GraphQLGateway ..> SecretProvider
```

Cada `RouteDefinition` lleva los roles permitidos y `AuthorizationPolicy` los evalúa. Un `ServiceTarget` toma su credencial de `SecretProvider` (variables de entorno cargadas desde `.env`); el código no contiene valores secretos.

**Fronteras de confianza**

- **Navegador → gateway:** no confiable. El gateway **descarta** cualquier cabecera `X-User-*` que venga del navegador y construye cabeceras nuevas con la identidad sacada del token verificado, más la credencial de servicio del destino. El token del usuario no se reenvía.
- **Gateway → servicios privados:** confiable solo con `X-Service-Token`. Los servicios rechazan cualquier llamada sin él, aunque se haga directo a su puerto.
- **Qué valida el gateway:** token (firma, expiración y algoritmo), rol por ruta, lista permitida de rutas y verbos, límite de solicitudes (10 por minuto en registro y login, 120 en el resto, por IP), tamaño del cuerpo (64 KB), plazo de 5 s por llamada interna, CORS (solo `http://127.0.0.1:5500` y `http://localhost:5500`) y errores controlados.
- **Qué valida cada servicio:** credencial de servicio y qué llamadores admite cada ruta, propiedad del recurso, reglas de negocio, transiciones de estado y validación de datos.
- **Errores y logs:** respuestas sin detalles internos (un 401 de un servicio hacia el gateway se entrega como 502, salvo el de auth —credenciales incorrectas— y el del webhook —firma inválida—, que se entregan tal cual); los logs llevan un identificador de correlación y nunca tokens, contraseñas ni cuerpos.

**Solicitud autorizada:** `GET /api/v1/orders/15` con el token del cliente 7. El gateway verifica el token, descarta cabeceras de identidad ajenas, agrega `X-User-Id: 7`, `X-User-Role: cliente` y la credencial `GW_ORDERS`, y reenvía a orders. Orders comprueba que el pedido 15 pertenece al cliente 7 y responde 200.

**Solicitud denegada:** el mismo pedido con el token del cliente 8. El gateway lo deja pasar (token válido y rol correcto), pero orders detecta que el pedido no es del cliente 8 y responde 403 sin datos. Sin token, el gateway responde 401. Una llamada directa al puerto de orders sin `X-Service-Token` también responde 401.

---

## Módulo 6 — Rutas y secretos de integración

Todas las rutas externas llevan el prefijo `/api/v1`. Las rutas internas no se publican. Lo que no está en esta lista, el gateway lo rechaza con 404 (definida en `gateway/routes.py`).

| ID | Verbo | Ruta externa | Acceso | Destino interno | Controles | Referencia |
|---|---|---|---|---|---|---|
| S01 | GET | `/products` | Anónimo | inventory `GET /products` | Validación de filtros, límite de solicitudes | `GW_INVENTORY` |
| S02 | GET | `/products/{id}` | Anónimo | inventory `GET /products/{id}` | Límite de solicitudes | `GW_INVENTORY` |
| S03 | POST | `/auth/register` | Anónimo | auth `POST /register` | Validación de cuerpo, límite estricto | `GW_AUTH` |
| S04 | POST | `/auth/login` | Anónimo | auth `POST /login` | Límite estricto de intentos | `GW_AUTH` |
| S05 | GET | `/clients/me` | Cliente | clients `GET /clients/me` | Token válido | `GW_CLIENTS` |
| S06 | PUT | `/clients/me` | Cliente | clients `PUT /clients/me` | Token, validación de cuerpo | `GW_CLIENTS` |
| S07 | POST | `/orders` | Cliente | orders `POST /orders` | Token, validación de cuerpo | `GW_ORDERS` |
| S08 | GET | `/orders` | Cliente | orders `GET /orders` | Token | `GW_ORDERS` |
| S09 | GET | `/orders/{id}` | Cliente o admin | orders `GET /orders/{id}` | Token; propiedad en orders | `GW_ORDERS` |
| S10 | DELETE | `/orders/{id}` | Cliente | orders `DELETE /orders/{id}` | Token; propiedad y estado en orders | `GW_ORDERS` |
| S11 | POST | `/orders/{id}/payments` | Cliente | payments `POST /orders/{id}/payments` | Token; propiedad verificada con orders | `GW_PAYMENTS` |
| S12 | POST | `/payments/webhook` | Proveedor | payments `POST /payments/webhook` | Firma HMAC, `eventId` único | `GW_PAYMENTS` y `PAYMENTS_WEBHOOK_SECRET` |
| S13 | POST | `/products` | Admin | inventory `POST /products` | Token, rol admin | `GW_INVENTORY` |
| S14 | PUT | `/products/{id}` | Admin | inventory `PUT /products/{id}` | Token, rol admin | `GW_INVENTORY` |
| S15 | PUT | `/products/{id}/stock` | Admin | inventory `PUT /products/{id}/stock` | Token, rol admin | `GW_INVENTORY` |
| S16 | GET | `/admin/orders` | Admin | orders `GET /admin/orders` | Token, rol admin | `GW_ORDERS` |
| S17 | PUT | `/orders/{id}/status` | Admin | orders `PUT /orders/{id}/status` | Token, rol admin | `GW_ORDERS` |
| S18 | GET | `/admin/products` | Admin | inventory `GET /admin/products` | Token, rol admin | `GW_INVENTORY` |
| G01 | POST | `/graphql` | Cliente o admin | graphql `POST /graphql` | Token; autorización por operación y campo; profundidad y costo máximos | `GW_GRAPHQL` |

Rutas **solo internas** (no aparecen en el gateway): inventory `POST /internal/stock/reserve` y `/release`; orders `GET /internal/orders/{id}` y `POST /internal/orders/{id}/mark-paid`; clients `POST /internal/clients`.

**GraphQL:** operación `Query.resumenPedido(id)`; resolver sobre orders (`GET /orders/{id}`, reenviando la identidad) e inventory (`GET /products`); detalle en el [Módulo 8](#módulo-8--separación-privada-y-agregación-graphql).
**gRPC:** no se usa (ver ADR del [Módulo 9](#módulo-9--analítica-y-grpc)).

**Inventario de secretos.** El nombre es el de la variable de entorno; los valores solo existen en los `.env` (ignorados por Git) y no aparecen en este documento.

| Referencia | Tipo | Emisor | Consumidor | Finalidad | Ubicación | Alcance |
|---|---|---|---|---|---|---|
| `JWT_SIGNING` | Clave simétrica HS256 | auth | auth (firma) y gateway (verifica) | Firmar y verificar el token del usuario | `.env` de auth y gateway | Solo esos dos componentes |
| `GW_AUTH` | Token de servicio | auth | gateway | Autenticar al gateway ante auth | `.env` de auth y gateway | `/register`, `/login` |
| `GW_CLIENTS` | Token de servicio | clients | gateway | Autenticar al gateway ante clients | `.env` de clients y gateway | `/clients/me` |
| `GW_INVENTORY` | Token de servicio | inventory | gateway | Autenticar al gateway ante inventory | `.env` de inventory y gateway | Rutas de catálogo y administración |
| `GW_ORDERS` | Token de servicio | orders | gateway | Autenticar al gateway ante orders | `.env` de orders y gateway | Rutas de pedidos |
| `GW_PAYMENTS` | Token de servicio | payments | gateway | Autenticar al gateway ante payments | `.env` de payments y gateway | Pago y webhook |
| `GW_GRAPHQL` | Token de servicio | graphql | gateway | Autenticar al gateway ante graphql | `.env` de graphql y gateway | `/graphql` |
| `AUTH_CLIENTS` | Token de servicio | clients | auth | Crear el perfil al registrar | `.env` de clients y auth | Solo `POST /internal/clients` |
| `ORDERS_INVENTORY` | Token de servicio | inventory | orders | Reservar y liberar stock | `.env` de inventory y orders | Solo `/internal/stock/*` |
| `PAYMENTS_ORDERS` | Token de servicio | orders | payments | Consultar monto y dueño; marcar pagado | `.env` de orders y payments | Solo `/internal/orders/*` |
| `GRAPHQL_ORDERS` | Token de servicio | orders | graphql | Leer un pedido con la identidad del usuario | `.env` de orders y graphql | Solo `GET /orders/{id}` |
| `GRAPHQL_INVENTORY` | Token de servicio | inventory | graphql | Leer el catálogo | `.env` de inventory y graphql | Solo `GET /products` |
| `PAYMENTS_WEBHOOK_SECRET` | Secreto de firma HMAC-SHA256 | Proveedor de pagos (en pruebas: el servicio `provider`) | provider (firma) y payments (verifica) | Firmar y verificar los avisos de pago | `.env` de provider y payments | Solo `POST /payments/webhook` |
| `PROVIDER_API_KEY` | Llave de API | provider | payments | Registrar en el proveedor el pago que se va a cobrar | `.env` de provider y payments | Solo `POST /payments` del proveedor |
| `ADMIN_PASSWORD` | Credencial inicial | Equipo | auth | Crear la cuenta de administración al iniciar con la base vacía | `.env` de auth | Solo el sembrado inicial |

Cada secreto lo conocen solo los dos extremos del tramo que protege; no hay un secreto común a todos los sistemas. La credencial de la base de datos no existe: SQLite es un archivo local del servicio dueño.

- **Gestor de secretos:** en localhost es la clase `SecretProvider` (`secrets_provider.py`), que lee variables de entorno desde el `.env` de cada servicio. Si falta un secreto, el servicio **no arranca** (falla cerrado). En producción se reemplazaría por un gestor real.
- **Emisión y rotación:** `python setup_env.py` genera todos los valores con `secrets.token_urlsafe(32)`; `python setup_env.py --force` rota todos a la vez. Rotar `JWT_SIGNING` invalida las sesiones activas.
- **Si se filtra una clave:** rotar con `--force`, reiniciar los servicios y revisar los logs del tramo afectado.
- **Incidente real y respuesta:** durante el desarrollo se subió por error a este repositorio un `.rar` que incluía los `.env` y las bases de datos. Se rotaron todos los secretos, se borraron las bases y se retiró el archivo del repositorio; `.gitignore` ahora excluye `*.rar`.

---

## Módulo 7 — Datos sensibles y secretos del cliente

| Dato o credencial | Finalidad | Clasificación | Sistema custodio | Roles autorizados | Representación en el frontend | Protección | Retención |
|---|---|---|---|---|---|---|---|
| Nombre, correo, teléfono | Identificar y contactar al cliente | Personal | clients | Solo el titular (el id sale del token) | P03: perfil del titular | Nunca en el catálogo ni en logs; se devuelve solo al titular | Mientras exista la cuenta; no hay endpoint de eliminación (limitación) |
| Contraseña | Autenticar | Credencial | auth | Nadie la lee: no se devuelve nunca | Campo del formulario; no se guarda en el navegador | Hash **scrypt** (N=2^15, r=8, p=1) con sal aleatoria de 16 bytes por usuario; límite de 128 caracteres; login con el mismo error si el correo no existe | Mientras exista la cuenta |
| Rol (`cliente` o `admin`) | Autorizar | Interno | auth (va dentro del token) | — | Solo decide qué opciones se muestran | El rol viene de la base de datos, nunca del cuerpo de la solicitud | — |
| Token de sesión | Mantener la sesión | Credencial de sesión | Emitido por auth; lo guarda el navegador | Titular | `sessionStorage` (se borra al cerrar la pestaña) | Firma HS256, expira a los 30 minutos, no se reenvía a los servicios internos, no aparece en logs | 30 minutos; sin revocación individual (limitación) |
| Dirección de entrega | Despachar el pedido | Personal | orders | Dueño y admin (REST); solo admin (GraphQL) | Formulario del carrito (P04) | No sale en el catálogo; GraphQL la oculta al cliente y la retira del dato antes de resolver; no está en logs | Con el pedido; anular no la borra |
| Pedidos y totales | Seguimiento e historial | Restringido | orders | Dueño y admin | Mis pedidos (P05) | Propiedad verificada por orders en cada consulta | Con el pedido (el historial se conserva) |
| Pagos (monto, estado, referencia) | Conciliar | Restringido | payments | Sistema; el dueño lo ve a través del pedido | Botón Pagar en Mis pedidos y página del proveedor | El sistema no recibe ni guarda datos de tarjeta; avisos firmados; monto tomado de orders | Con el pago |
| Catálogo (nombre, descripción, precio, disponible) | Mostrar productos | **Público** | inventory | Todos | P01 y P02 | Solo campos públicos | — |
| Stock | Gestionar inventario | Interno | inventory | Admin | Página de administración de productos (P06) | No sale en el catálogo público; solo S18 lo entrega, y solo al admin | — |
| Credenciales entre servicios, secreto del webhook, clave de firma de tokens, clave inicial del admin | Integración | Secreto de integración | `.env` de cada servicio | Solo los dos extremos de cada tramo | Nunca llegan al navegador | Fuera del repositorio, del código y de los logs; el servicio no arranca si falta alguna | Hasta su rotación |

**Decisión sobre secretos del cliente: no se custodian.** La única credencial del cliente es su contraseña, y solo se guarda su hash (no se puede recuperar). El sistema no maneja claves de API del cliente ni datos de tarjeta: el pago se delega en el proveedor (aquí, el servicio de prueba `provider`) y el backend solo guarda la referencia. Si el proveedor real entregara tokens de pago o claves publicables, se documentarían aparte según su contrato, sin confundirlos con la clave secreta del comercio.

**Sesiones y tokens.** El token dura 30 minutos y se guarda en `sessionStorage`. Cerrar sesión lo borra del navegador, pero no se puede revocar uno individual antes de que expire; rotar `JWT_SIGNING` invalida todos. Un script inyectado en la página podría leer `sessionStorage`; se mitiga mostrando los datos del servidor siempre con `textContent` (nunca como HTML). Lo ideal sería una cookie `HttpOnly`, lo que exigiría cambios en el backend. El navegador no contiene ninguna clave compartida: la clave de firma solo existe en auth y gateway.

**Recorrido de un dato restringido: la dirección de entrega.** (1) Se captura en el formulario de compra → (2) viaja al gateway, que no lo guarda ni lo registra → (3) orders valida el largo (5 a 200 caracteres) y lo guarda en `orders.db` → (4) solo se devuelve al dueño del pedido o a un admin → (5) por GraphQL solo la obtiene el admin → (6) se conserva junto al pedido; no existe borrado automático ni eliminación de cuenta (limitación declarada).

### Casos de validación (ejecutados contra el backend real)

Se ejecutan con `python smoke_test.py`, que arranca contra los servicios reales a través del gateway y guarda el resultado en `smoke_results.txt`.

| # | Caso | Entrada | Identidad | Resultado esperado | Componente que lo verifica | Resultado | Evidencia |
|---|---|---|---|---|---|---|---|
| 1 | Acceso anónimo al catálogo | `GET /api/v1/products` | Ninguna | 200, solo campos públicos (sin `stock`) | gateway (ruta anónima) e inventory | Correcto | "Catálogo anónimo por el gateway", "El catálogo público no expone stock" |
| 2 | Operación protegida sin sesión válida | `GET /api/v1/orders` sin token, y con token falso | Ninguna / falsa | 401 | gateway | Correcto | "Operación protegida sin sesión", "Token falso rechazado" |
| 3 | Administración desde un rol sin permiso | `PUT /api/v1/products/1` | Cliente | 403 | gateway (rol) e inventory | Correcto | "Cliente no puede editar productos", "Cliente no puede listar todos los pedidos" |
| 4 | Consulta de un pedido ajeno | `GET /api/v1/orders/{id}` del cliente A | Cliente B | 403 sin datos del pedido | orders | Correcto | "Cliente B no ve el pedido de A", "GraphQL: pedido ajeno no se entrega" |
| 5 | Acceso directo al backend sin identidad autorizada | Llamada a cada puerto privado (8001 a 8006) sin `X-Service-Token`, y con el token del usuario | Ninguna / usuario | 401 | cada servicio | Correcto | Seis líneas "Acceso directo a … sin credencial de servicio", "El token del usuario no sirve contra el servicio directo" |
| 6 | Confirmar un pago con datos alterados | Aviso sin firma, con firma falsa, y firmado con monto distinto | Proveedor falso | 401 / 401 / 409; el pedido sigue `PENDIENTE_PAGO` | payments | Correcto | "Aviso de pago sin firma rechazado", "… con firma falsa rechazado", "… monto alterado no paga el pedido" |

Además, cada servicio tiene sus pruebas automatizadas propias (ver [Módulo 10](#módulo-10--integración-y-pruebas)).

---

## Módulo 8 — Separación privada y agregación GraphQL

| Servicio | Naturaleza | Responsabilidad | Datos propios | Contrato | Dependencias | Justificación de la separación |
|---|---|---|---|---|---|---|
| gateway | Entrada | Autenticación, rol por ruta, límites, enrutamiento | Ninguno | REST público | Todos | Es lo único expuesto; concentra las políticas de borde |
| auth | Transaccional | Identidad y tokens | `Credencial` | REST | clients | Las credenciales tienen un nivel de protección distinto del resto de los datos |
| clients | Transaccional | Perfil del cliente | `Cliente` | REST | — | Datos personales separados de pedidos y catálogo |
| inventory | Transaccional (de lectura intensa) | Catálogo y stock | `Producto` | REST | — | El catálogo es lo más consultado; el stock exige atomicidad |
| orders | Transaccional | Pedidos y estados | `Pedido`, `DetallePedido` | REST | inventory | Autoridad única del estado del pedido |
| payments | Transaccional | Pagos y avisos | `Pago`, `EventoPago` | REST + webhook firmado | orders | Aísla la integración con el proveedor y su secreto |
| graphql | Agregación (solo lectura) | Combinar datos de varios servicios | Ninguno | GraphQL | orders, inventory | Entrega una vista al frontend sin exponer los servicios ni duplicar reglas |

No se creó un servicio de analítica ni de alta demanda separado (ver ADR del Módulo 9). Ningún servicio lee la base de otro: las colaboraciones usan contratos explícitos con credencial propia. No se dividió un servicio por tabla ni por pantalla.

### Schema (`graphql/schema.graphql`)

```graphql
"""
Schema del GraphQL Gateway. Solo lectura: las reglas transaccionales
(crear pedidos, pagar, anular) siguen en los servicios REST de negocio.
"""
type Query {
  "Resumen de un pedido: estado e ítems (orders) con datos públicos del producto (inventory)."
  resumenPedido(id: Int!): ResumenPedido
}

type ResumenPedido {
  id: Int!
  estado: String!
  total: Int!
  creadoEn: String!
  "Dato restringido: solo lo puede obtener el rol admin."
  direccionEntrega: String
  items: [ItemResumen!]!
}

type ItemResumen {
  productId: Int!
  nombre: String!
  precioUnitario: Int!
  cantidad: Int!
  "Datos públicos actuales del producto. Es null si inventory no responde."
  producto: ProductoPublico
}

type ProductoPublico {
  id: Int!
  nombre: String!
  descripcion: String!
  precio: Int!
  disponible: Boolean!
}
```

| Campo | Resolver | Fuente |
|---|---|---|
| `Query.resumenPedido(id)` | `resolve_resumen_pedido` | orders `GET /orders/{id}`, reenviando la identidad verificada |
| `ItemResumen.producto` | `resolve_producto` | inventory `GET /products` (una sola llamada por consulta, con caché en la consulta) |
| `ResumenPedido.direccionEntrega` | `resolve_direccion` | dato de orders, solo para admin |
| Resto de los campos | resolver por defecto | respuesta de orders |

**Matriz de autorización**

| Elemento | Visitante | Cliente | Admin | Lo aplica |
|---|---|---|---|---|
| Operación `POST /api/v1/graphql` | — | P | P | gateway |
| `resumenPedido(id)` | — | solo un pedido propio | cualquiera | orders (devuelve 403 si no es suyo) |
| `estado`, `total`, `creadoEn`, `items` | — | P (propio) | P | orders |
| `ItemResumen.producto` | — | P | P | inventory (solo campos públicos) |
| `direccionEntrega` | — | — (`null` con error) | P | graphql: resolver, y el dato se retira antes de resolver |
| Introspección (`__schema`, `__type`) | — | — | — | graphql (rechazada) |
| Mutaciones y suscripciones | No existen | | | schema y `limits.py` |

**Límites:** profundidad máxima de 5 niveles, 40 campos por consulta (los alias cuentan, contra consultas gigantes), 2.000 caracteres, plazo total de 8 s, 3 s por llamada interna, introspección y mutaciones rechazadas con 400. No hay campos de lista, así que no se necesita paginación; los ítems de un pedido están acotados a 20.
**Batching:** el catálogo se pide una sola vez por consulta (una llamada a inventory, sin importar cuántos ítems tenga el pedido); hay una prueba que lo cuenta. **Errores parciales:** si inventory no responde, el pedido se entrega con `producto: null` y un error en ese campo; si orders no responde o el pedido es ajeno, `resumenPedido` es `null` con un mensaje controlado. Los errores inesperados se ocultan como "Error interno".

**Consulta de prueba**

```graphql
query { resumenPedido(id: 15) { estado total items { nombre cantidad producto { descripcion disponible } } } }
```

**Respuesta ficticia esperada**

```json
{
  "data": {
    "resumenPedido": {
      "estado": "PAGADO",
      "total": 16300,
      "items": [
        { "nombre": "Ravioles", "cantidad": 2, "producto": { "descripcion": "Pasta fresca rellena, lista para cocinar.", "disponible": true } },
        { "nombre": "Fettuccine", "cantidad": 1, "producto": { "descripcion": "Fettuccine fresco.", "disponible": true } }
      ]
    }
  }
}
```

**Evidencia:** 20 pruebas automatizadas en `graphql/test_graphql.py` y seis comprobaciones de extremo a extremo a través del gateway (combina orders e inventory, el cliente no obtiene la dirección, el admin sí, pedido ajeno no se entrega, introspección deshabilitada, sin sesión). 

**Evidencia desde una pantalla real (P05, Mis pedidos).** En el detalle de cada pedido, el botón "Ver resumen con datos actuales" envía esta consulta por el
API Gateway (`POST /api/v1/graphql`, con la sesión del cliente):

```graphql
query ($id: Int!) {
  resumenPedido(id: $id) {
    estado
    total
    items { productId nombre cantidad precioUnitario producto { descripcion precio disponible } }
  }
}
```

- **Qué combina:** orders aporta lo que se compró (estado, cantidades y el precio pagado); inventory aporta lo que dice el catálogo hoy. Con eso la pantalla muestra, por ítem, la descripción actual y avisos que ningún servicio da por sí solo: "Ya no está disponible" o "Hoy cuesta $X (pagaste $Y)".
- **Errores parciales:** si inventory no responde, el pedido igual se muestra y la pantalla avisa que algunos datos del catálogo no están disponibles.
- **Campos restringidos:** la pantalla no pide `direccionEntrega` (en GraphQL solo la obtiene el administrador; el cliente la ve en el detalle normal por REST).
- **"Comprar de nuevo":** agrega al carrito los ítems que siguen disponibles hoy, usando los datos de la misma respuesta.
- **Sin acceso directo:** el navegador solo habla con el gateway; GraphQL y los servicios que consulta no son accesibles desde fuera (comprobado en el Módulo 7).
- **Cómo se probó:** a mano en el navegador, cambiando el precio y retirando un producto desde la administración y viendo cómo el resumen cambia, y el cliente que no es dueño del pedido recibe un error sin datos (pruebas automatizadas y de extremo a extremo).

---

## Módulo 9 — Analítica y gRPC

### Matriz de necesidades

Todas las cifras de volumen y concurrencia son una **proyección** para una tienda pequeña, no una medición del negocio real.

| Necesidad | Volumen proyectado | Concurrencia | Mensajes | Latencia esperada | Streaming | Decisión |
|---|---|---|---|---|---|---|
| Consulta de catálogo | 4 a 50 productos | 20 visitantes simultáneos en un pico, una consulta cada 5 s (≈ 4 solicitudes por segundo) | Menos de 2 KB | p95 ≤ 300 ms | No | REST sobre HTTP, con límite de solicitudes |
| Pedidos y pagos | Hasta 50 pedidos por día | Ráfagas de pocos usuarios | Menos de 2 KB | Segundos | No | REST |
| Reportes del administrador | Listados paginados (≤ 50 por página) | 1 usuario | Pequeños | Segundos | No | Consulta paginada en orders (S16); sin analítica separada |
| Seguimiento de despacho | Cambios manuales de estado (S17) | 1 usuario | Pequeños | No crítica | No requerido por el backend | Sin streaming |

### ADR-1: servicio de analítica — no se implementa

- **Contexto:** los reportes necesarios son listados paginados de pedidos; los volúmenes proyectados son pequeños y no hay procesamiento intensivo.
- **Alternativas:** (A) un servicio de analítica separado, con su propia copia de los datos y actualización periódica; (B) consultas de agregación sobre la base de orders cuando se necesiten; (C) no hacer nada más.
- **Decisión:** no implementar un servicio de analítica. Se cubre con el listado paginado de S16.
- **Consecuencias:** menos componentes y menos copias de datos personales. Si el caso pidiera reportes de ventas, se agregaría primero una consulta de solo lectura en orders (opción B); un servicio aparte solo se justificaría si esa consulta compitiera con las transacciones.

### ADR-2: gRPC — no se implementa

- **Contexto:** las comunicaciones internas son seis integraciones de petición y respuesta con mensajes pequeños (orders→inventory, payments→orders, payments→proveedor, auth→clients, graphql→orders y graphql→inventory). No hay flujos de eventos ni transferencias grandes.
- **Alternativas:** (A) gRPC con llamadas `unary` y contratos `.proto`; (B) gRPC con streaming del servidor para estados de despacho; (C) REST con JSON, plazos máximos y credencial por tramo.
- **Decisión:** (C). Cada llamada interna lleva un plazo (3 s) y una credencial de servicio; los contratos están documentados en este README y fijados por las pruebas.
- **Consecuencias:** se pierden los mensajes tipados que daría un `.proto`. gRPC no reduce por sí solo el consumo de CPU ni de memoria, y aquí agregaría herramientas, certificados y generación de código sin una necesidad medida. Se reevaluaría si se exigiera seguimiento de despacho en tiempo real (streaming) o si la carga interna llegara a ser un cuello de botella medido.

### ADR-3: un solo cliente HTTP compartido en el gateway — decisión tomada con una medición

La primera prueba de carga mostró un cuello de botella en el reenvío del gateway. Se corrigió reutilizando un único cliente HTTP en lugar de crear uno por solicitud. El efecto se midió (tabla siguiente).

### Prueba de carga

- **Herramienta:** `load_test.py` (Python estándar; con `psutil` mide CPU y memoria de los servicios). Resultados completos en `load_results.txt`.
- **Entorno:** Windows 11, 16 CPU lógicas, Python 3.12.10. El generador de carga corre en el mismo equipo que los servicios, así que comparte CPU con ellos: los números describen **este equipo**, no un servidor real. Los 7 servicios corren con un proceso cada uno.
- **Datos:** el catálogo de prueba (4 productos). Ruta medida: `GET /api/v1/products` por el gateway.
- **Objetivo (proyección):** con 20 visitantes simultáneos que consultan el catálogo cada 5 s, p95 ≤ 300 ms y errores ≤ 1 %.
- **Límites:** los escenarios de capacidad usaron `RATE_LIMIT_DEFAULT=100000` (en una sola terminal), porque el límite normal es por IP y todos los clientes salen del mismo equipo. En producción cada visitante tendría su propia IP.

| Escenario | Clientes | Duración | Solicitudes | Correctas | 429 | Errores | Resp./s | p50 (ms) | p95 (ms) | p99 (ms) | CPU media | Mem. máx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Antes de corregir: un cliente HTTP por solicitud, sin pausas, límite normal | 20 | 10 s | 51 | 51 | 0 | 0 | 4,8 | 4158,7 | 7025,0 | 7437,2 | 101 % | 436 MB |
| Control: `GET /health` del gateway (no reenvía) | 20 | 10 s | 23.048 | 23.048 | 0 | 0 | 2305,0 | 8,5 | 10,0 | 11,7 | 105 % | 428 MB |
| Después de corregir, límite normal | 20 | 10 s | 18.823 | 120 | 18.703 | 0 | 12,0 (1) | 175,2 | 495,8 | 609,9 | 94 % | 395 MB |
| Saturación, límite elevado | 20 | 30 s | 4.017 | 4.017 | 0 | 0 | 133,6 | 121,1 | 346,3 | 484,7 | 121 % | 401 MB |
| Saturación, límite elevado | 50 | 30 s | 3.662 | 3.662 | 0 | 0 | 121,0 | 305,9 | 1080,0 | 1573,4 | 119 % | 408 MB |
| **Uso proyectado**: 20 visitantes, 1 consulta cada 5 s | 20 | 30 s | 121 | 121 | 0 | 0 | 4,0 | 6,6 | 29,8 | 30,7 | 3 % | 422 MB |
| **Uso proyectado ×5**: 100 visitantes, 1 consulta cada 5 s | 100 | 30 s | 605 | 605 | 0 | 0 | 20,2 | 6,5 | 28,7 | 31,5 | 14 % | 428 MB |

(1) Solo se contaron las 120 respuestas que el límite dejó pasar; el resto se rechazó con 429.

**Lectura de los resultados**

- **Mejora medida:** con los mismos 20 clientes sin pausa, el sistema pasó de 4,8 a 133,6 respuestas por segundo (unas 28 veces más) y el p95 bajó de 7.025 ms a 346 ms (unas 20 veces menos). La primera medición duró 10 s y la segunda 30 s.
- **El gateway no era el cuello de botella:** el control sin reenvío respondió 2.305 veces por segundo con un p95 de 10 ms. La causa estaba en el reenvío.
- **El límite de solicitudes funciona bajo carga:** de 18.823 solicitudes, el gateway dejó pasar exactamente 120 y rechazó las demás con 429, sin otros errores.
- **Uso proyectado:** **cumple** el objetivo con amplio margen (p95 de 29,8 ms y 0 % de errores a unas 4 solicitudes por segundo) y también con 5 veces esa carga (p95 de 28,7 ms).
- **Límite de capacidad en este equipo:** unas 120 a 135 respuestas por segundo. Con 20 clientes sin pausa (carga mucho mayor que la proyectada) el p95 es de 346 ms, por encima de los 300 ms, y con 50 clientes sube a 1.080 ms porque las solicitudes hacen fila. Se informa como límite de estrés, no se oculta.
- **Mediciones descartadas por un defecto de la herramienta:** dos corridas con pausa de 5 s (20 clientes: 120 solicitudes, 50 errores; 100 clientes: 600 solicitudes, 249 errores) mostraron cerca de 41 % de errores con la CPU casi libre. La causa era que `load_test.py` no reintentaba cuando el servidor cerraba una conexión inactiva, algo que un navegador sí hace. Al corregir la herramienta, los errores desaparecieron y quedaron registradas 47 y 230 reconexiones (alrededor del 38 % de las solicitudes), coherente con esas tasas. Las corridas descartadas permanecen en `load_results.txt` por transparencia.

**Limitaciones de la medición:** solo se midió la lectura del catálogo; los flujos de escritura (pedidos, pagos) no se midieron. Orders, payments, auth y graphql siguen creando un cliente HTTP por llamada interna, la misma ineficiencia que se corrigió en el gateway; no se midió su efecto, y queda como mejora pendiente. Un solo proceso por servicio, un solo equipo.

**Cómo reproducirla**

```powershell
# Con límites normales (demuestra el límite de solicitudes)
python load_test.py --concurrency 20 --seconds 10 --label "límite normal"

# Capacidad: reiniciar run_all.py con el límite elevado, solo en esa terminal
$env:RATE_LIMIT_DEFAULT = "100000"
python run_all.py
python load_test.py --concurrency 20 --seconds 30 --label "saturación, 20 clientes"
python load_test.py --concurrency 20 --seconds 30 --pausa 5 --label "uso proyectado"
```

---

## Módulo 10 — Integración y pruebas

**Pruebas automatizadas por servicio:** 138 en total (inventory 13, auth 10, clients 11, orders 21, payments 22, graphql 20, gateway 27, provider 14), más 46 comprobaciones de extremo a extremo con `smoke_test.py`. El frontend no tiene pruebas automatizadas: se verificó a mano en el navegador.

| Requisito | Pantalla | Servicio | Prueba | Resultado | Evidencia |
|---|---|---|---|---|---|
| R01 Ver el catálogo | P01, P02 | S01, S02 | `test_inventory` (catálogo sin stock, filtro inválido); smoke del catálogo | Correcto | pytest inventory 13/13; `smoke_results.txt`; navegador |
| R02 Crear cuenta | P03 | S03 | `test_auth` (registro, duplicado, hash, rol no elegible, sin credencial huérfana); smoke de registro | Correcto | pytest auth 10/10; navegador |
| R03 Iniciar sesión | P03 | S04 | `test_auth` (login, mismo error, admin); `test_gateway` (límite de intentos); smoke | Correcto | pytest auth 10/10 y gateway 25/25; navegador |
| R04 Ver y editar el perfil | P03 (ver) y entrega 3 (editar) | S05, S06 | `test_clients` (solo el propio, 404, rol); smoke del perfil | Correcto en backend (S06 sin pantalla) | pytest clients 11/11 |
| R05 Crear un pedido con precio y stock del servidor | P04 Carrito | S07 | `test_orders` (total del servidor, sin stock, inventory caído); smoke | Correcto (probado en el navegador) | pytest orders 21/21 |
| R06 Consultar pedidos propios | P05 Mis pedidos | S08, S09 | `test_orders` (propiedad, 403 sin datos); smoke | Correcto (probado en el navegador) | pytest orders 21/21 |
| R07 Anular un pedido | P05 Mis pedidos | S10 | `test_orders` (conserva registro, devuelve stock, no si está pagado); smoke | Correcto (probado en el navegador) | pytest orders 21/21 |
| R08 Pagar | P05 y página del proveedor | S11, S12 | `test_payments` (firma, duplicado, monto alterado, reintento, anulado); smoke | Correcto (proveedor de prueba; probado en el navegador) | pytest payments 22/22 y provider 14/14 |
| R09 Administrar el catálogo y el stock | P06 Admin: productos | S13 a S15 y S18 | `test_inventory` (admin, no cliente, reserva atómica); smoke | Correcto (probado en el navegador) | pytest inventory 13/13 |
| R10 Administrar pedidos | P07 Admin: pedidos | S16, S17 | `test_orders` (transiciones válidas, no marcar pagado a mano) | Correcto (probado en el navegador) | pytest orders 21/21 |
| R11 Resumen de pedido agregado | P05 Mis pedidos | G01 | `test_graphql` (agregación, campos, límites, errores parciales); smoke | Correcto (probado en el navegador) | pytest graphql 20/20 |
| R12 Seguridad transversal | — | gateway y servicios | `test_gateway` (token, rol, cabeceras falsas, 404, CORS); smoke (6 casos del Módulo 7) | Correcto | pytest gateway 27/27; `smoke_results.txt` |
| R13 Rendimiento del catálogo | P02 | S01 | `load_test.py` | Cumple el objetivo proyectado | Módulo 9; `load_results.txt` |

**Cumplimiento de la consigna del módulo**

- Persistencia real: una base SQLite por servicio, con esquema creado por scripts (`db.py`), datos de prueba ficticios y validaciones del servidor.
- Permisos, estados y errores: roles por ruta, propiedad de recursos, transiciones de estado e idempotencia de pagos, todo comprobado en pruebas.
- Integración de gateway, auth, GraphQL y servicios privados, con identidad verificada propagada y secretos fuera del código y del navegador.
- Instrucciones de inicio y detención, creación de secretos y datos, health checks y logs con identificador de correlación: ver [Cómo ejecutar](#cómo-ejecutar). Las dependencias están fijadas en `requirements.txt`.

---

## Limitaciones declaradas

1. **Integración parcial con el frontend.** Están integrados el catálogo, el registro, el inicio de sesión, el menú, el carrito, la creación de pedidos, Mis pedidos (detalle, anulación, pago y resumen por GraphQL) y la administración de productos y de pedidos. Falta la pantalla para editar el perfil (S06), que se hace en la entrega 3.
2. **Flujos complementarios del caso** (despacho, boletas, mensajería): no están implementados. Los estados `DESPACHADO` y `ENTREGADO` existen y los cambia el administrador (S17), pero no hay un servicio de despacho ni de boletas. (Completar según los requisitos del caso elegido.)
3. **Sin TLS.** Las comunicaciones usan HTTP sobre `localhost`. En un despliegue real, el gateway terminaría TLS y las llamadas internas usarían TLS o mTLS.
4. **Separación pública y privada por credenciales, no por red.** Todos los servicios escuchan en `127.0.0.1`; la separación se demuestra porque llamar directo a un servicio privado sin credencial devuelve 401. No se usan redes de contenedores.
5. **Sesiones:** sin revocación individual de tokens (duran 30 minutos); el token en `sessionStorage` podría ser leído por un script inyectado.
6. **Proveedor de pagos de prueba:** es un servicio propio (`provider`), no una pasarela real. Reproduce el contrato (registro servidor a servidor con llave, página de pago, aviso firmado) pero no procesa tarjetas: el botón "Pagar" solo simula el resultado. Un pago de verdad exigiría reemplazarlo por un proveedor real, con sus credenciales de pruebas.
7. **Datos personales:** no hay eliminación de cuenta ni política de retención automática. Registrar un correo existente responde 409, lo que permite saber qué correos están registrados (decisión conocida y aceptada para esta tienda).
8. **Límite de solicitudes** en memoria, por IP y por proceso; no es distribuido.
9. **Rendimiento:** solo se midió la lectura del catálogo, y los demás servicios crean un cliente HTTP por llamada interna (mejora pendiente, sin medir).
10. **Gestor de secretos:** son archivos `.env` leídos por una clase `SecretProvider`; en producción se usaría un gestor real.
11. **Sin pruebas automatizadas del frontend.**
12. **Sin devoluciones:** el administrador puede anular un pedido ya pagado, pero el sistema no gestiona la devolución del dinero; la pantalla lo advierte antes de confirmar.
