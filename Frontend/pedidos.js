document.addEventListener('DOMContentLoaded', async () => {
    const status = document.querySelector('#ordersStatus');
    const list = document.querySelector('#ordersList');
    const moreBtn = document.querySelector('#moreBtn');

    const PAGE_SIZE = 10;

    // No se pide direccionEntrega: en GraphQL solo la obtiene el administrador (el cliente ya la ve en el detalle)
    const SUMMARY_QUERY = `query ($id: Int!) {
        resumenPedido(id: $id) {
            estado
            total
            items { productId nombre cantidad precioUnitario producto { descripcion precio disponible } }
        }
    }`;
    let page = 1;

    function setStatus(text) {
        status.textContent = text;
        status.hidden = !text;
    }

    function el(tag, className, text) {
        const element = document.createElement(tag);
        if (className) element.className = className;
        if (text !== undefined) element.textContent = text;
        return element;
    }

    function showLoginPrompt() {
        const link = el('a', '', 'Ingresar o crear cuenta');
        link.href = 'cuenta.html?volver=pedidos';
        status.replaceChildren(document.createTextNode('Inicia sesión para ver tus pedidos. '), link);
        status.hidden = false;
    }

    function line(label, value) {
        const p = el('p');
        p.append(el('strong', '', label + ' '), document.createTextNode(value));
        return p;
    }

    // Tarjeta de un pedido: resumen siempre visible y detalle que se pide al abrirlo
    function orderCard(summary) {
        const box = el('article', 'order-card');

        const head = el('div', 'order-head');
        const state = el('span', 'order-state', stateLabel(summary.estado));
        head.append(el('h3', '', 'Pedido #' + summary.id), state);

        const meta = el('p', 'order-meta', formatDate(summary.creadoEn) + ' · ' + formatPrice(summary.total));

        const detail = el('div', 'order-detail');
        detail.hidden = true;
        const message = el('p', 'form-msg');
        message.setAttribute('role', 'alert');

        const toggle = el('button', 'link-button', 'Ver detalle');
        toggle.type = 'button';
        let loaded = false;

        function fillDetail(order) {
            detail.replaceChildren();
            for (const item of order.items) {
                detail.append(line(item.nombre + ':', item.cantidad + ' × ' + formatPrice(item.precioUnitario)));
            }
            detail.append(line('Total:', formatPrice(order.total)));
            detail.append(line('Entrega en:', order.direccionEntrega));

            const actions = el('div', 'order-actions');
            if (order.estado === 'PENDIENTE_PAGO') actions.append(payControl(order), cancelControl(order));
            detail.append(actions, summaryControl(order), message);
        }

        // Resumen con datos actuales: UNA consulta GraphQL que combina el pedido (orders) con el catálogo de hoy (inventory)
        function summaryControl(order) {
            const holder = el('div', 'order-summary');
            const button = el('button', 'link-button', 'Ver resumen con datos actuales');
            button.type = 'button';
            const output = el('div');

            function summaryLines(summary) {
                const lines = [];
                for (const item of summary.items) {
                    lines.push(line(item.nombre + ':', item.cantidad + ' × ' + formatPrice(item.precioUnitario)));
                    if (item.producto) lines.push(el('p', 'order-note', item.producto.descripcion));
                    const note = availabilityNote(item);
                    if (note) lines.push(el('p', 'order-note', note));
                }
                return lines;
            }

            // Vuelve a poner en el carrito lo que sigue disponible hoy
            function reorderButton(summary) {
                const reorder = el('button', '', 'Comprar de nuevo');
                reorder.type = 'button';
                reorder.onclick = () => {
                    const available = summary.items.filter(item => item.producto && item.producto.disponible);
                    if (available.length === 0) {
                        message.textContent = 'Ninguno de los productos de este pedido está disponible hoy.';
                        return;
                    }
                    for (const item of available) addToCart(item.productId, item.cantidad);
                    location.href = 'carrito.html';
                };
                const row = el('div', 'order-actions');
                row.append(reorder);
                return row;
            }

            button.onclick = async () => {
                button.disabled = true;
                output.replaceChildren(el('p', '', 'Consultando...'));
                try {
                    const result = await graphql(SUMMARY_QUERY, { id: order.id });
                    const summary = result.data && result.data.resumenPedido;
                    if (!summary) throw new Error((result.errors && result.errors[0].message) || 'No se pudo obtener el resumen.');

                    const parts = summaryLines(summary);
                    if (result.errors) parts.push(el('p', 'form-msg', 'Algunos datos del catálogo no están disponibles ahora.'));
                    parts.push(reorderButton(summary));
                    output.replaceChildren(...parts);
                } catch (error) {
                    output.replaceChildren(el('p', 'form-msg', error.message));
                    if (!isLoggedIn()) showLoginPrompt();
                } finally {
                    button.disabled = false;
                }
            };

            holder.append(button, output);
            return holder;
        }

        // Pagar: el backend registra el pago y entrega la dirección de la página de pago del proveedor.
        // El monto lo decide el servidor; el navegador no envía ninguno.
        function payControl(order) {
            const pay = el('button', '', 'Pagar');
            pay.type = 'button';

            pay.onclick = async () => {
                pay.disabled = true;
                message.textContent = '';
                try {
                    const payment = await api('/orders/' + order.id + '/payments', { method: 'POST', auth: true });
                    const target = new URL(payment.urlPago);
                    if (target.protocol !== 'http:' && target.protocol !== 'https:') {
                        throw new Error('La dirección de pago no es válida.');
                    }
                    location.href = target.href;
                } catch (error) {
                    message.textContent = error instanceof TypeError ? 'No se pudo abrir la página de pago.' : error.message;
                    pay.disabled = false;
                    if (!isLoggedIn()) showLoginPrompt();
                }
            };
            return pay;
        }

        // Anular pide una confirmación dentro de la página (no usa ventanas emergentes)
        function cancelControl(order) {
            const holder = el('div', 'order-actions');
            const cancel = el('button', 'danger', 'Anular pedido');
            cancel.type = 'button';

            cancel.onclick = () => {
                const sure = el('button', 'danger', 'Sí, anular');
                sure.type = 'button';
                const back = el('button', '', 'No, volver');
                back.type = 'button';

                back.onclick = () => holder.replaceChildren(cancel);
                sure.onclick = async () => {
                    sure.disabled = back.disabled = true;
                    message.textContent = '';
                    try {
                        const updated = await api('/orders/' + order.id, { method: 'DELETE', auth: true });
                        state.textContent = stateLabel(updated.estado);
                        fillDetail(updated);
                        message.textContent = 'Pedido anulado. Se devolvió el stock.';
                    } catch (error) {
                        message.textContent = error.message;
                        sure.disabled = back.disabled = false;
                        if (!isLoggedIn()) showLoginPrompt();
                    }
                };

                holder.replaceChildren(el('span', '', '¿Seguro? '), sure, back);
            };

            holder.append(cancel);
            return holder;
        }

        toggle.onclick = async () => {
            if (!detail.hidden) {
                detail.hidden = true;
                toggle.textContent = 'Ver detalle';
                return;
            }
            detail.hidden = false;
            toggle.textContent = 'Ocultar detalle';
            if (loaded) return;

            detail.replaceChildren(el('p', '', 'Cargando...'));
            try {
                const order = await api('/orders/' + summary.id, { auth: true });
                loaded = true;
                state.textContent = stateLabel(order.estado);
                fillDetail(order);
            } catch (error) {
                detail.replaceChildren(el('p', 'form-msg', error.message));
                if (!isLoggedIn()) showLoginPrompt();
            }
        };

        box.append(head, meta, toggle, detail);
        return box;
    }

    async function loadPage() {
        moreBtn.disabled = true;
        try {
            const orders = await api('/orders?page=' + page + '&size=' + PAGE_SIZE, { auth: true });

            if (page === 1 && orders.length === 0) {
                setStatus('Todavía no tienes pedidos. Cuando hagas uno, aparecerá aquí.');
                moreBtn.hidden = true;
                return;
            }
            setStatus('');
            list.append(...orders.map(orderCard));
            moreBtn.hidden = orders.length < PAGE_SIZE; // si vino una página incompleta, no hay más
        } catch (error) {
            setStatus(error.message);
            moreBtn.hidden = true;
            if (!isLoggedIn()) showLoginPrompt();
        } finally {
            moreBtn.disabled = false;
        }
    }

    moreBtn.onclick = () => {
        page += 1;
        loadPage();
    };

    if (!isLoggedIn()) {
        showLoginPrompt();
        return;
    }
    if (currentRole() === 'admin') {
        setStatus('Las cuentas de administración no tienen pedidos propios.');
        return;
    }

    loadPage();
});
