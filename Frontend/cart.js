// Carrito de compras: vive en el navegador (localStorage) y solo guarda qué producto y cuántas unidades.
// Los precios NUNCA se guardan: se piden al backend al mostrar el carrito, y el total final lo calcula el servidor.
const CART_KEY = 'nonna_cart';
const MAX_PER_PRODUCT = 20; // igual que el límite del backend

// Lee el carrito y descarta cualquier cosa que no tenga el formato esperado (alguien pudo editar el almacenamiento).
function readCart() {
    try {
        const raw = JSON.parse(localStorage.getItem(CART_KEY) || '[]');
        if (!Array.isArray(raw)) return [];

        const byProduct = new Map();
        for (const item of raw) {
            if (!item || !Number.isInteger(item.productId) || item.productId <= 0) continue;
            if (!Number.isInteger(item.cantidad)) continue;
            const quantity = Math.min(Math.max(item.cantidad, 1), MAX_PER_PRODUCT);
            byProduct.set(item.productId, Math.min((byProduct.get(item.productId) || 0) + quantity, MAX_PER_PRODUCT));
        }
        return [...byProduct].map(([productId, cantidad]) => ({ productId, cantidad }));
    } catch (_) {
        return [];
    }
}

function writeCart(items) {
    try {
        localStorage.setItem(CART_KEY, JSON.stringify(items));
    } catch (_) {
        // almacenamiento bloqueado: el carrito no se podrá guardar
    }
}

// Agrega unidades y devuelve cuántas hay ahora de ese producto
function addToCart(productId, quantity = 1) {
    const items = readCart();
    const found = items.find(item => item.productId === productId);
    if (found) {
        found.cantidad = Math.min(found.cantidad + quantity, MAX_PER_PRODUCT);
    } else {
        items.push({ productId, cantidad: Math.min(quantity, MAX_PER_PRODUCT) });
    }
    writeCart(items);
    return items.find(item => item.productId === productId).cantidad;
}

// Cambia la cantidad; con 0 o menos, quita el producto
function setQuantity(productId, quantity) {
    const items = readCart().filter(item => item.productId !== productId);
    if (quantity > 0) items.push({ productId, cantidad: Math.min(quantity, MAX_PER_PRODUCT) });
    writeCart(items);
}

function removeFromCart(productId) {
    setQuantity(productId, 0);
}

function clearCart() {
    try {
        localStorage.removeItem(CART_KEY);
    } catch (_) {
        // nada que limpiar
    }
}

function cartCount() {
    return readCart().reduce((total, item) => total + item.cantidad, 0);
}

// Total ESTIMADO solo para mostrar. catalog = { id: producto } con los datos que entrega el backend.
function estimatedTotal(items, catalog) {
    return items.reduce((total, item) => {
        const product = catalog[item.productId];
        return product && product.disponible ? total + product.precio * item.cantidad : total;
    }, 0);
}

// Cambia "el producto 4" por el nombre, para que el mensaje del servidor se entienda
function friendlyError(message, catalog) {
    return String(message).replace(/producto (\d+)/g, (text, id) =>
        catalog[id] ? 'el producto "' + catalog[id].nombre + '"' : text
    );
}
