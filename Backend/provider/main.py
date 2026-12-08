import hashlib
import hmac
import json
import os
import re
import secrets
from typing import Literal, Optional

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from db import get_conn, init_db
from page import MESSAGES, render
from secrets_provider import get_secret

# Proveedor de pagos DE PRUEBA. Hace lo que haría uno real:
#  - recibe de la tienda (servidor a servidor, con una llave) qué pago se va a cobrar y cuánto;
#  - muestra una página de pago al cliente;
#  - avisa el resultado a la tienda con un mensaje FIRMADO. El secreto de firma solo lo tiene este
#    servicio y payments: el navegador nunca lo ve.
app = FastAPI(title="provider")
init_db()

API_KEY = get_secret("PROVIDER_API_KEY")  # la usa payments para registrar pagos aquí
WEBHOOK_SECRET = get_secret("PAYMENTS_WEBHOOK_SECRET")  # firma de los avisos
WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "http://127.0.0.1:8000/api/v1/payments/webhook")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "http://127.0.0.1:8007")
SHOP_URL = os.environ.get("SHOP_URL", "http://127.0.0.1:5500/pedidos.html")
REFERENCE_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"detail": "Datos inválidos"})


class RegisterIn(BaseModel):
    reference: str = Field(pattern=REFERENCE_PATTERN)
    orderId: int = Field(ge=1)
    amount: int = Field(ge=0)


class PayIn(BaseModel):
    result: Literal["PAID", "FAILED"]


def send_webhook(raw: bytes, signature: str):
    """Aviso a la tienda (se separa para poder probar sin red)."""
    return httpx.post(
        WEBHOOK_URL,
        content=raw,
        headers={"Content-Type": "application/json", "X-Signature": signature},
        timeout=5.0,
    )


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------- Servidor a servidor: la tienda registra el pago ----------
@app.post("/payments", status_code=201)
def register(body: RegisterIn, x_api_key: Optional[str] = Header(None)):
    if not x_api_key or not secrets.compare_digest(x_api_key.encode(), API_KEY.encode()):
        raise HTTPException(401, "No autorizado")
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM pagos WHERE referencia = ?", (body.reference,)).fetchone()
        if row and (row["pedido_id"] != body.orderId or row["monto"] != body.amount):
            raise HTTPException(409, "La referencia ya existe con otros datos")
        if not row:
            conn.execute(
                "INSERT INTO pagos (referencia, pedido_id, monto, estado) VALUES (?, ?, ?, 'CREADO')",
                (body.reference, body.orderId, body.amount),
            )
    return {"checkoutUrl": f"{PUBLIC_URL}/checkout/{body.reference}"}


def find(reference: str):
    if not re.match(REFERENCE_PATTERN, reference):
        raise HTTPException(404, "Pago no encontrado")
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM pagos WHERE referencia = ?", (reference,)).fetchone()
    if not row:
        raise HTTPException(404, "Pago no encontrado")
    return row


# ---------- Navegador: página de pago ----------
@app.get("/checkout/{reference}", response_class=HTMLResponse)
def checkout(reference: str):
    row = find(reference)
    return render(row["referencia"], row["pedido_id"], row["monto"], row["estado"], SHOP_URL)


@app.post("/checkout/{reference}/pay")
def pay(reference: str, body: PayIn):
    row = find(reference)
    if row["estado"] != "CREADO":
        return {"status": row["estado"], "message": "Este pago ya fue resuelto. " + MESSAGES[row["estado"]]}

    # El identificador del evento es fijo para (pago, resultado): un reintento no se procesa dos veces
    event = {
        "eventId": f"evt_{reference}_{body.result}",
        "orderId": row["pedido_id"],
        "status": body.result,
        "amount": row["monto"],
    }
    raw = json.dumps(event, separators=(",", ":")).encode()
    signature = hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()

    try:
        response = send_webhook(raw, signature)
    except httpx.HTTPError:
        raise HTTPException(503, "No se pudo avisar a la tienda. Intenta de nuevo.")
    if response.status_code != 200:
        raise HTTPException(502, f"La tienda no aceptó el aviso (código {response.status_code}). Intenta de nuevo.")

    new_state = "PAGADO" if body.result == "PAID" else "RECHAZADO"
    with get_conn() as conn:
        conn.execute("UPDATE pagos SET estado = ? WHERE referencia = ?", (new_state, reference))
    return {"status": new_state, "message": MESSAGES[new_state]}
