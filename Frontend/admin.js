document.addEventListener('DOMContentLoaded', async () => {
    const status = document.querySelector('#adminStatus');
    const panel = document.querySelector('#adminPanel');
    const list = document.querySelector('#productList');
    const createForm = document.querySelector('#createForm');
    const createMsg = document.querySelector('#createMsg');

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

    function say(target, text, ok = false) {
        target.textContent = text;
        target.classList.toggle('ok', ok);
    }

    function showLoginPrompt() {
        const link = el('a', '', 'Ingresar');
        link.href = 'cuenta.html?volver=admin';
        status.replaceChildren(document.createTextNode('Inicia sesión como administrador. '), link);
        status.hidden = false;
        panel.hidden = true;
    }

    function textInput(name, value, maxLength) {
        const input = el('input');
        input.type = 'text';
        input.name = name;
        input.value = value;
        input.maxLength = maxLength;
        input.required = true;
        return input;
    }

    function numberInput(name, value, min) {
        const input = el('input');
        input.type = 'number';
        input.name = name;
        input.min = String(min);
        input.step = '1';
        input.value = String(value);
        input.required = true;
        return input;
    }

    function labeled(text, input) {
        const label = el('label', 'field');
        label.append(document.createTextNode(text), input);
        return label;
    }

    function describe(product) {
        return formatPrice(product.precio) + ' · Stock: ' + product.stock;
    }

    // Tarjeta de un producto: datos, ajuste de stock y formulario de edición
    function productCard(product) {
        const box = el('article', 'order-card');

        const head = el('div', 'order-head');
        const title = el('h3');
        const badge = el('span', 'order-state');
        head.append(title, badge);

        const meta = el('p', 'order-meta');
        const message = el('p', 'form-msg');
        message.setAttribute('role', 'alert');

        function refresh() {
            title.textContent = product.nombre;
            badge.textContent = product.disponible ? 'Disponible' : 'Retirado';
            meta.textContent = describe(product);
        }
        refresh();

        // ---- Stock ----
        const stockInput = numberInput('stock', product.stock, 0);
        stockInput.className = 'stock-input';
        stockInput.setAttribute('aria-label', 'Stock de ' + product.nombre);
        const stockBtn = el('button', '', 'Guardar stock');
        stockBtn.type = 'button';

        stockBtn.onclick = async () => {
            const value = Number(stockInput.value);
            if (stockInput.value === '' || !Number.isInteger(value) || value < 0) {
                say(message, 'El stock debe ser un número entero, 0 o más.');
                return;
            }
            stockBtn.disabled = true;
            say(message, '');
            try {
                const result = await api('/products/' + product.id + '/stock', { method: 'PUT', auth: true, body: { stock: value } });
                product.stock = result.stock;
                refresh();
                say(message, 'Stock guardado.', true);
            } catch (error) {
                say(message, error.message);
                if (!isLoggedIn()) showLoginPrompt();
            } finally {
                stockBtn.disabled = false;
            }
        };

        const stockRow = el('div', 'order-actions');
        stockRow.append(stockInput, stockBtn);

        // ---- Edición de datos (un producto no se borra: se retira con "Disponible" desmarcado) ----
        const editForm = el('form', 'inline-form');
        editForm.hidden = true;
        const nameInput = textInput('nombre', product.nombre, 100);
        const descInput = textInput('descripcion', product.descripcion, 300);
        const priceInput = numberInput('precio', product.precio, 0);
        const availInput = el('input');
        availInput.type = 'checkbox';
        availInput.checked = product.disponible;
        const availLabel = el('label', 'check-field');
        availLabel.append(availInput, document.createTextNode('Disponible para la venta'));
        const save = el('button', '', 'Guardar cambios');
        save.type = 'submit';
        editForm.append(labeled('Nombre', nameInput), labeled('Descripción', descInput), labeled('Precio (pesos)', priceInput), availLabel, save);

        editForm.onsubmit = async event => {
            event.preventDefault();
            save.disabled = true;
            say(message, '');
            try {
                const updated = await api('/products/' + product.id, {
                    method: 'PUT',
                    auth: true,
                    body: {
                        nombre: nameInput.value.trim(),
                        descripcion: descInput.value.trim(),
                        precio: Number(priceInput.value),
                        disponible: availInput.checked,
                    },
                });
                Object.assign(product, updated); // la respuesta pública no trae el stock: se conserva el que ya teníamos
                refresh();
                editForm.hidden = true;
                say(message, 'Cambios guardados.', true);
            } catch (error) {
                say(message, error.message);
                if (!isLoggedIn()) showLoginPrompt();
            } finally {
                save.disabled = false;
            }
        };

        const toggle = el('button', 'link-button', 'Editar datos');
        toggle.type = 'button';
        toggle.onclick = () => {
            editForm.hidden = !editForm.hidden;
            toggle.textContent = editForm.hidden ? 'Editar datos' : 'Cerrar edición';
        };

        const actions = el('div', 'order-actions');
        actions.append(toggle);
        box.append(head, meta, stockRow, actions, editForm, message);
        return box;
    }

    createForm.addEventListener('submit', async event => {
        event.preventDefault();
        const values = Object.fromEntries(new FormData(createForm));
        const body = {
            nombre: values.nombre.trim(),
            descripcion: values.descripcion.trim(),
            precio: Number(values.precio),
            stock: Number(values.stock),
        };

        const button = createForm.querySelector('button[type="submit"]');
        button.disabled = true;
        say(createMsg, '');
        try {
            const created = await api('/products', { method: 'POST', auth: true, body });
            list.prepend(productCard({ ...created, stock: body.stock })); // la respuesta no trae el stock
            createForm.reset();
            say(createMsg, 'Producto creado.', true);
        } catch (error) {
            say(createMsg, error.message);
            if (!isLoggedIn()) showLoginPrompt();
        } finally {
            button.disabled = false;
        }
    });

    if (!isLoggedIn()) {
        showLoginPrompt();
        return;
    }
    if (currentRole() !== 'admin') {
        setStatus('Esta página es solo para la administración de la tienda.');
        return;
    }

    setStatus('');
    panel.hidden = false;
    try {
        const products = await api('/admin/products', { auth: true });
        list.replaceChildren(...products.map(productCard));
    } catch (error) {
        setStatus(error.message);
        panel.hidden = true;
        if (!isLoggedIn()) showLoginPrompt();
    }
});
