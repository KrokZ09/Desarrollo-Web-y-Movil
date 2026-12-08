document.addEventListener('DOMContentLoaded', async () => {
    const status = document.querySelector('#adminStatus');
    const panel = document.querySelector('#adminPanel');
    const list = document.querySelector('#orderList');
    const filter = document.querySelector('#stateFilter');
    const moreBtn = document.querySelector('#moreBtn');

    const PAGE_SIZE = 10;
    let page = 1;

    // Qué cambios de estado ofrece la pantalla. Es solo una ayuda: el backend es quien valida cada transición.
    const ACTIONS = {
        PENDIENTE_PAGO: [{ to: 'ANULADO', label: 'Anular pedido', danger: true }],
        PAGADO: [
            { to: 'EN_PREPARACION', label: 'Pasar a preparación' },
            { to: 'ANULADO', label: 'Anular pedido', danger: true },
        ],
        EN_PREPARACION: [{ to: 'DESPACHADO', label: 'Marcar como despachado' }],
        DESPACHADO: [{ to: 'ENTREGADO', label: 'Marcar como entregado' }],
    };

    function el(tag, className, text) {
        const element = document.createElement(tag);
        if (className) element.className = className;
        if (text !== undefined) element.textContent = text;
        return element;
    }

    function setStatus(text) {
        status.textContent = text;
        status.hidden = !text;
    }

    function showLoginPrompt() {
        const link = el('a', '', 'Ingresar');
        link.href = 'cuenta.html?volver=admin-pedidos';
        status.replaceChildren(document.createTextNode('Inicia sesión como administrador. '), link);
        status.hidden = false;
        panel.hidden = true;
    }

    function line(label, value) {
        const p = el('p');
        p.append(el('strong', '', label + ' '), document.createTextNode(value));
        return p;
    }

    function orderCard(summary) {
        const box = el('article', 'order-card');

        const head = el('div', 'order-head');
        const state = el('span', 'order-state', stateLabel(summary.estado));
        head.append(el('h3', '', 'Pedido #' + summary.id), state);

        const meta = el('p', 'order-meta', 'Cliente #' + summary.clienteId + ' · ' + formatDate(summary.creadoEn) + ' · ' + formatPrice(summary.total));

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
            for (const action of ACTIONS[order.estado] || []) {
                actions.append(actionControl(order, action));
            }
            detail.append(actions, message);
        }

        // Cada cambio de estado se hace con PUT /orders/{id}/status. Anular pide confirmación dentro de la página.
        function actionControl(order, action) {
            const holder = el('div', 'order-actions');
            const button = el('button', action.danger ? 'danger' : '', action.label);
            button.type = 'button';

            async function apply(buttons) {
                buttons.forEach(b => (b.disabled = true));
                message.textContent = '';
                message.classList.remove('ok');
                try {
                    const updated = await api('/orders/' + order.id + '/status', { method: 'PUT', auth: true, body: { estado: action.to } });
                    state.textContent = stateLabel(updated.estado);
                    fillDetail(updated);
                    message.textContent = 'Estado actualizado: ' + stateLabel(updated.estado) + '.';
                    message.classList.add('ok');
                } catch (error) {
                    message.textContent = error.message;
                    buttons.forEach(b => (b.disabled = false));
                    if (!isLoggedIn()) showLoginPrompt();
                }
            }

            if (!action.danger) {
                button.onclick = () => apply([button]);
            } else {
                button.onclick = () => {
                    const sure = el('button', 'danger', 'Sí, anular');
                    sure.type = 'button';
                    const back = el('button', '', 'No, volver');
                    back.type = 'button';
                    back.onclick = () => holder.replaceChildren(button);
                    sure.onclick = () => apply([sure, back]);

                    const warning = order.estado === 'PAGADO'
                        ? 'El pedido ya está pagado: este sistema no gestiona la devolución del dinero. ¿Anular igual? '
                        : '¿Seguro? ';
                    holder.replaceChildren(el('span', '', warning), sure, back);
                };
            }
            holder.append(button);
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
        const query = '?page=' + page + '&size=' + PAGE_SIZE + (filter.value ? '&estado=' + encodeURIComponent(filter.value) : '');
        try {
            const orders = await api('/admin/orders' + query, { auth: true });
            if (page === 1 && orders.length === 0) {
                setStatus('No hay pedidos con ese filtro.');
            } else {
                setStatus('');
            }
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

    function reload() {
        page = 1;
        list.replaceChildren();
        moreBtn.hidden = true;
        return loadPage();
    }

    for (const code of Object.keys(ORDER_STATES)) {
        const option = el('option', '', stateLabel(code));
        option.value = code;
        filter.append(option);
    }
    filter.onchange = reload;
    moreBtn.onclick = () => {
        page += 1;
        loadPage();
    };

    if (!isLoggedIn()) {
        showLoginPrompt();
        return;
    }
    if (currentRole() !== 'admin') {
        setStatus('Esta página es solo para la administración de la tienda.');
        return;
    }

    panel.hidden = false;
    await reload();
});
