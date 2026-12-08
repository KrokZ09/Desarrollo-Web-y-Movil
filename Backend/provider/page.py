"""Página de pago del proveedor de prueba (solo texto HTML; sin dependencias)."""
import html
import json

TEMPLATE = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pago de prueba</title>
<style>
  body { font-family: Montserrat, Arial, sans-serif; background: #fffdf5; color: #17130f; margin: 0; padding: 24px; }
  main { max-width: 460px; margin: 40px auto; border: 2px solid #17130f; background: #f8f1df; padding: 28px; }
  h1 { font-size: 26px; margin: 12px 0 8px; }
  p { margin: 8px 0; }
  .badge { display: inline-block; border: 2px solid #17130f; padding: 2px 8px; font-size: 12px; font-weight: 700; background: #fffdf5; }
  button { display: block; width: 100%; margin-top: 12px; padding: 14px; border: 2px solid #17130f; font: inherit; font-weight: 700; cursor: pointer; }
  .pay { background: #8b4a3a; color: #fffdf5; }
  .no { background: #fffdf5; color: #17130f; }
  button:disabled { opacity: .5; cursor: not-allowed; }
  #msg { margin-top: 16px; font-weight: 600; }
</style>
</head>
<body>
<main>
  <span class="badge">PROVEEDOR DE PRUEBA</span>
  <h1>Pago del pedido #__ORDER__</h1>
  <p>Monto a pagar: <strong>__AMOUNT__</strong></p>
  <p>Es una pasarela de prueba: no se usa ninguna tarjeta real.</p>
__BUTTONS__
  <p id="msg" role="status">__MESSAGE__</p>
  <p><a href="__SHOP__">Volver a la tienda</a></p>
</main>
__SCRIPT__
</body>
</html>
"""

BUTTONS = """  <button class="pay" id="pay" type="button">Pagar con tarjeta de prueba</button>
  <button class="no" id="reject" type="button">Rechazar el pago</button>"""

SCRIPT = """<script>
const REFERENCE = __REFERENCE__;
const msg = document.getElementById('msg');
const buttons = document.querySelectorAll('button');

async function resolve(result) {
  buttons.forEach(b => b.disabled = true);
  msg.textContent = 'Procesando...';
  try {
    const response = await fetch('/checkout/' + REFERENCE + '/pay', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ result })
    });
    const data = await response.json();
    if (response.ok) {
      msg.textContent = data.message;
    } else {
      msg.textContent = data.detail || 'No se pudo completar el pago.';
      buttons.forEach(b => b.disabled = false);
    }
  } catch (error) {
    msg.textContent = 'No se pudo conectar. Intenta de nuevo.';
    buttons.forEach(b => b.disabled = false);
  }
}

document.getElementById('pay').onclick = () => resolve('PAID');
document.getElementById('reject').onclick = () => resolve('FAILED');
</script>"""

MESSAGES = {
    "CREADO": "",
    "PAGADO": "Pago aprobado. Ya puedes volver a la tienda.",
    "RECHAZADO": "Pago rechazado. Puedes volver a la tienda e intentarlo de nuevo.",
}


def money(amount: int) -> str:
    return "$" + f"{amount:,}".replace(",", ".")


def render(reference: str, order_id: int, amount: int, status: str, shop_url: str) -> str:
    pending = status == "CREADO"
    page = TEMPLATE
    page = page.replace("__ORDER__", html.escape(str(order_id)))
    page = page.replace("__AMOUNT__", html.escape(money(amount)))
    page = page.replace("__BUTTONS__", BUTTONS if pending else "")
    page = page.replace("__MESSAGE__", html.escape(MESSAGES[status]))
    page = page.replace("__SHOP__", html.escape(shop_url, quote=True))
    # json.dumps deja la referencia como texto JavaScript seguro; el "<" se escapa para no cerrar el script
    script = SCRIPT.replace("__REFERENCE__", json.dumps(reference).replace("<", "\\u003c")) if pending else ""
    return page.replace("__SCRIPT__", script)
