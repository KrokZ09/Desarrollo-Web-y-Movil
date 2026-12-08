// Dirección del API Gateway (la única entrada pública del backend)
const API_URL = 'http://127.0.0.1:8000/api/v1';
const TOKEN_KEY = 'nonna_token';

// ---------- Sesión ----------
// El token vive en sessionStorage: se borra al cerrar la pestaña y expira a los 30 minutos.
function getToken() {
    return sessionStorage.getItem(TOKEN_KEY);
}

function setToken(token) {
    sessionStorage.setItem(TOKEN_KEY, token);
}

function clearSession() {
    sessionStorage.removeItem(TOKEN_KEY);
}

// Lee los datos del token SOLO para decidir qué mostrar en pantalla.
// No es seguridad: el backend vuelve a verificar el token en cada llamada.
function tokenPayload() {
    const token = getToken();
    if (!token) return null;
    try {
        const part = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
        return JSON.parse(atob(part));
    } catch (_) {
        return null;
    }
}

function isLoggedIn() {
    const payload = tokenPayload();
    return !!payload && payload.exp * 1000 > Date.now();
}

function currentRole() {
    const payload = tokenPayload();
    return payload ? payload.role : null;
}

// ---------- Llamadas al backend ----------
// api('/products')
// api('/auth/login', { method: 'POST', body: { email, password } })
// api('/clients/me', { auth: true })   <- envía el token de la sesión
async function api(path, { method = 'GET', body, auth = false } = {}) {
    const headers = {};
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (auth && getToken()) headers['Authorization'] = 'Bearer ' + getToken();

    const response = await fetch(API_URL + path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
    });

    let data = null;
    try {
        data = await response.json();
    } catch (_) {
        // la respuesta no tenía cuerpo JSON
    }

    if (response.status === 401 && auth) {
        clearSession();
        throw new Error('Tu sesión expiró. Ingresa de nuevo.');
    }
    if (!response.ok) {
        // Los errores del backend traen "detail"; los de GraphQL traen "errors": [{ message }]
        const reason = data && (data.detail || (data.errors && data.errors[0] && data.errors[0].message));
        throw new Error(reason || 'Error ' + response.status);
    }
    return data;
}

// 5900 -> "$5.900"
function formatPrice(value) {
    return '$' + Number(value).toLocaleString('es-CL');
}

// "2026-12-08T12:00:00+00:00" -> "8 dic 2026, 9:00" (en la hora de quien mira la página)
function formatDate(iso) {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return '—';
    return date.toLocaleString('es-CL', { dateStyle: 'medium', timeStyle: 'short' });
}

// Estados del pedido tal como los define el backend, con un texto para mostrar
const ORDER_STATES = {
    PENDIENTE_PAGO: 'Pendiente de pago',
    PAGADO: 'Pagado',
    EN_PREPARACION: 'En preparación',
    DESPACHADO: 'Despachado',
    ENTREGADO: 'Entregado',
    ANULADO: 'Anulado',
};

function stateLabel(code) {
    return Object.prototype.hasOwnProperty.call(ORDER_STATES, code) ? ORDER_STATES[code] : code;
}

// Consulta GraphQL a través del gateway. Devuelve { data, errors? }: puede haber datos Y errores parciales.
async function graphql(query, variables) {
    return api('/graphql', { method: 'POST', auth: true, body: { query, variables } });
}

// Compara lo que se compró con lo que dice el catálogo HOY (dato que entrega el GraphQL desde inventory).
function availabilityNote(item) {
    if (!item.producto) return 'No pudimos consultar el catálogo ahora.';
    if (!item.producto.disponible) return 'Ya no está disponible.';
    if (item.producto.precio !== item.precioUnitario) {
        return 'Hoy cuesta ' + formatPrice(item.producto.precio) + ' (pagaste ' + formatPrice(item.precioUnitario) + ').';
    }
    return '';
}
