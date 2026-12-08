import hashlib
import hmac
import json
import os
import tempfile

import httpx

# Se configura el entorno ANTES de importar la app
os.environ["PROVIDER_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["PROVIDER_API_KEY"] = "tok-provider-api"
os.environ["PAYMENTS_WEBHOOK_SECRET"] = "secreto-de-prueba-del-proveedor"

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app)
KEY = {"X-Api-Key": "tok-provider-api"}
SECRET = os.environ["PAYMENTS_WEBHOOK_SECRET"]
SENT = []
STATE = {"gateway": 200}


class FakeResponse:
    def __init__(self, status):
        self.status_code = status


def fake_send(raw, signature):
    """Simula el gateway de la tienda: guarda lo que el proveedor envió."""
    if STATE["gateway"] == "down":
        raise httpx.ConnectError("sin conexión")
    SENT.append((raw, signature))
    return FakeResponse(STATE["gateway"])


main.send_webhook = fake_send


def setup_function():
    SENT.clear()
    STATE["gateway"] = 200


def registrar(reference="SIM-aaaa", order=15, amount=16300):
    return client.post("/payments", json={"reference": reference, "orderId": order, "amount": amount}, headers=KEY)


def pagar(reference, result):
    return client.post(f"/checkout/{reference}/pay", json={"result": result})


def test_registrar_sin_llave_o_con_llave_falsa_es_401():
    body = {"reference": "SIM-x1", "orderId": 1, "amount": 100}
    assert client.post("/payments", json=body).status_code == 401
    assert client.post("/payments", json=body, headers={"X-Api-Key": "falsa"}).status_code == 401


def test_registrar_entrega_la_pagina_de_pago():
    r = registrar("SIM-r1")
    assert r.status_code == 201
    assert r.json()["checkoutUrl"].endswith("/checkout/SIM-r1")


def test_registrar_dos_veces_es_igual_pero_con_otros_datos_es_409():
    registrar("SIM-r2")
    assert registrar("SIM-r2").status_code == 201
    assert registrar("SIM-r2", amount=1).status_code == 409


def test_referencia_con_caracteres_raros_es_400():
    body = {"reference": "<script>alert(1)</script>", "orderId": 1, "amount": 100}
    assert client.post("/payments", json=body, headers=KEY).status_code == 400


def test_la_pagina_muestra_monto_y_pedido_con_botones():
    registrar("SIM-p1", order=15, amount=16300)
    r = client.get("/checkout/SIM-p1")
    assert r.status_code == 200
    assert "$16.300" in r.text and "#15" in r.text
    assert "Pagar con tarjeta de prueba" in r.text


def test_pago_desconocido_es_404():
    assert client.get("/checkout/SIM-no-existe").status_code == 404
    assert client.get("/checkout/%3Cscript%3E").status_code == 404


def test_pagar_envia_un_aviso_firmado_con_el_monto():
    registrar("SIM-a1", order=15, amount=16300)
    r = pagar("SIM-a1", "PAID")
    assert r.status_code == 200 and r.json()["status"] == "PAGADO"
    raw, signature = SENT[0]
    assert signature == hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
    event = json.loads(raw)
    assert event == {"eventId": "evt_SIM-a1_PAID", "orderId": 15, "status": "PAID", "amount": 16300}


def test_rechazar_envia_un_aviso_de_fallo():
    registrar("SIM-a2")
    r = pagar("SIM-a2", "FAILED")
    assert r.status_code == 200 and r.json()["status"] == "RECHAZADO"
    assert json.loads(SENT[0][0])["status"] == "FAILED"


def test_si_la_tienda_no_responde_el_pago_sigue_pendiente_y_el_reintento_usa_el_mismo_evento():
    registrar("SIM-a3")
    STATE["gateway"] = "down"
    assert pagar("SIM-a3", "PAID").status_code == 503
    STATE["gateway"] = 200
    assert pagar("SIM-a3", "PAID").status_code == 200
    assert len(SENT) == 1
    assert json.loads(SENT[0][0])["eventId"] == "evt_SIM-a3_PAID"


def test_si_la_tienda_rechaza_el_aviso_el_pago_sigue_pendiente():
    registrar("SIM-a4")
    STATE["gateway"] = 401
    assert pagar("SIM-a4", "PAID").status_code == 502
    STATE["gateway"] = 200
    assert pagar("SIM-a4", "PAID").status_code == 200


def test_un_pago_resuelto_no_envia_otro_aviso_ni_ofrece_botones():
    registrar("SIM-a5")
    pagar("SIM-a5", "PAID")
    again = pagar("SIM-a5", "PAID")
    assert again.status_code == 200 and "ya fue resuelto" in again.json()["message"]
    assert len(SENT) == 1
    assert 'id="pay"' not in client.get("/checkout/SIM-a5").text


def test_un_pago_rechazado_no_se_puede_pagar_despues():
    registrar("SIM-a6")
    pagar("SIM-a6", "FAILED")
    pagar("SIM-a6", "PAID")
    assert len(SENT) == 1


def test_resultado_invalido_es_400():
    registrar("SIM-a7")
    assert pagar("SIM-a7", "QUIZAS").status_code == 400
    assert SENT == []


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
