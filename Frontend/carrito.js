document.addEventListener('DOMContentLoaded', async () => {
    const status = document.querySelector('#cartStatus');
    const layout = document.querySelector('#cartLayout');
    const itemsBox = document.querySelector('#cartItems');
    const totalEl = document.querySelector('#cartTotal');
    const warning = document.querySelector('#cartWarn');
    const form = document.querySelector('#orderForm');
    const confirmBtn = document.querySelector('#confirmBtn');
    const msg = document.querySelector('#orderMsg');
    const confirmation = document.querySelector('#confirmation');
    const confirmBody = document.querySelector('#confirmBody');

    let catalog = {}; // id -> producto, tal como lo entrega el backend (solo para mostrar)

    function setStatus(text) {
        status.textContent = text;
        status.hidden = !text;
    }

    function smallButton(label, title, onClick) {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = label;
        button.title = title;
        button.onclick = onClick;
        return button;
    }

    function row(item) {
        const product = catalog[item.productId];

        const box = document.createElement('div');
        box.className = 'cart-row';

        const info = document.createElement('div');
        const name = document.createElement('h3');
        name.textContent = product ? product.nombre : 'Producto no disponible';
        const detail = document.createElement('p');
        if (!product) {
            detail.textContent = 'Ya no está en el catálogo. Quítalo para continuar.';
        } else if (!product.disponible) {
            detail.textContent = 'Sin disponibilidad por ahora. Quítalo para continuar.';
        } else {
            detail.textContent = formatPrice(product.precio) + ' c/u';
        }
        info.append(name, detail);

        const controls = document.createElement('div');
        controls.className = 'cart-qty';
        const minus = smallButton('−', 'Quitar una unidad', () => {
            setQuantity(item.productId, item.cantidad - 1);
            render();
        });
        const quantity = document.createElement('span');
        quantity.textContent = String(item.cantidad);
        const plus = smallButton('+', 'Agregar una unidad', () => {
            setQuantity(item.productId, item.cantidad + 1);
            render();
        });
        plus.disabled = item.cantidad >= MAX_PER_PRODUCT;
        const remove = smallButton('Quitar', 'Quitar del carrito', () => {
            removeFromCart(item.productId);
            render();
        });
        remove.className = 'cart-remove';
        controls.append(minus, quantity, plus, remove);

        box.append(info, controls);
        return box;
    }

    function render() {
        const items = readCart();

        if (items.length === 0) {
            layout.hidden = true;
            setStatus('Tu carrito está vacío. Elige algo rico en Productos.');
            return;
        }

        setStatus('');
        layout.hidden = false;
        itemsBox.replaceChildren(...items.map(row));
        totalEl.textContent = 'Total estimado: ' + formatPrice(estimatedTotal(items, catalog));

        const problem = items.some(item => !catalog[item.productId] || !catalog[item.productId].disponible);
        confirmBtn.disabled = problem;
        warning.textContent = problem ? 'Hay productos que no están disponibles. Quítalos para continuar.' : '';
    }

    function showLoginPrompt() {
        const link = document.createElement('a');
        link.href = 'cuenta.html?volver=carrito';
        link.textContent = 'Ingresar o crear cuenta';
        msg.replaceChildren(document.createTextNode('Inicia sesión para confirmar tu pedido. '), link);
    }

    function addLine(label, value) {
        const line = document.createElement('p');
        const strong = document.createElement('strong');
        strong.textContent = label + ' ';
        line.append(strong, document.createTextNode(value));
        confirmBody.append(line);
    }

    function showConfirmation(order) {
        layout.hidden = true;
        setStatus('');
        confirmation.hidden = false;
        confirmBody.replaceChildren();

        // Todo lo que se muestra aquí viene de la respuesta del servidor, incluido el total
        addLine('Pedido:', '#' + order.id);
        addLine('Estado:', order.estado);
        addLine('Total:', formatPrice(order.total));
        for (const item of order.items) {
            addLine(item.nombre + ':', item.cantidad + ' × ' + formatPrice(item.precioUnitario));
        }
        addLine('Entrega en:', order.direccionEntrega);
    }

    form.addEventListener('submit', async event => {
        event.preventDefault();
        msg.textContent = '';

        if (!isLoggedIn()) {
            showLoginPrompt();
            return;
        }
        if (currentRole() === 'admin') {
            msg.textContent = 'Las cuentas de administración no hacen pedidos.';
            return;
        }

        // Solo se envía qué productos y cuántas unidades: el precio y el total los calcula el servidor
        const items = readCart().map(item => ({ productId: item.productId, cantidad: item.cantidad }));
        const direccionEntrega = form.elements.direccion.value.trim();

        confirmBtn.disabled = true;
        try {
            const order = await api('/orders', { method: 'POST', auth: true, body: { items, direccionEntrega } });
            clearCart();
            showConfirmation(order);
        } catch (error) {
            msg.textContent = friendlyError(error.message, catalog);
            if (!isLoggedIn()) showLoginPrompt();
        } finally {
            confirmBtn.disabled = false;
        }
    });

    try {
        const products = await api('/products');
        catalog = Object.fromEntries(products.map(product => [product.id, product]));
    } catch (error) {
        setStatus('No pudimos cargar tu carrito. Intenta de nuevo más tarde.');
        return;
    }

    render();
});
