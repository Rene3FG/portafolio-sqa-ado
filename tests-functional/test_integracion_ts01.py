"""TS-01 — Escenario de integración: ciclo de vida de una unidad en el patio.

  TC-01  Login de administrador → JWT con rol Administrador.
  TC-02  Registrar una corrida ad-hoc (POST /corridas) y rechazar el duplicado (409).
  TC-03  Registrar la entrada del camión a Diesel (POST /movimientos) → crea registro y movimiento.
  TC-04  GET /camiones refleja el área actual y la ruta calculada de la corrida.
  TC-05  Avanzar por la ruta (POST /camiones/{serie}/avanzar) hasta Salida; la unidad deja el patio.

Mismos casos que la colección Postman (caja negra), aquí con TestClient y verificación en BD.
"""
import pytest
from sqlalchemy import text

from conftest import auth
from tiempo import hoy

pytestmark = pytest.mark.requiere_bd
SERIE = 90100


@pytest.fixture(scope="module")
def ts01(client, api_mod):
    from conftest import _limpiar
    with api_mod.db() as c:
        _limpiar(c)
    estado = {}
    yield estado
    with api_mod.db() as c:
        _limpiar(c)


def test_TC_01_login_admin(client, ts01):
    r = client.post("/login", json={"username": "admin", "password": "demo2026"})
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["rol"] == "Administrador" and cuerpo["token"].count(".") == 2
    ts01["token"] = cuerpo["token"]
    assert client.get("/me", headers=auth(ts01["token"])).json()["username"] == "admin"


def test_TC_02_registrar_corrida(client, ts01):
    cuerpo = {"serie": SERIE, "tipo_nombre": "ADO", "need_diesel": 1, "need_adblue": 1,
              "conductor": "Conductor TS01", "terminal_origen": "Oaxaca", "terminal_destino": "CDMX"}
    r = client.post("/corridas", json=cuerpo)
    assert r.status_code == 201, r.text
    assert r.json()["serie"] == SERIE and r.json()["tipo_nombre"] == "ADO"
    assert client.post("/corridas", json=cuerpo).status_code == 409
    assert client.post("/corridas", json={"serie": "abc", "tipo_nombre": "ADO"}).status_code == 422
    assert client.post("/corridas", json={"serie": SERIE + 1, "tipo_nombre": "NO-EXISTE"}).status_code == 400


def test_TC_03_entrada_a_diesel(client, api_mod, ts01):
    r = client.post("/movimientos", headers=auth(ts01["token"]), json={"serie": SERIE, "area_nombre": "DIESEL"})
    assert r.status_code == 201, r.text
    with api_mod.db() as c:
        n = c.execute(text("SELECT count(*) FROM movements WHERE serial_number=:s"), {"s": SERIE}).scalar()
        activo = c.execute(text("SELECT is_active FROM records WHERE serial_number=:s AND date=:f"),
                           {"s": SERIE, "f": hoy()}).scalar()
    assert n == 1 and activo is True


def test_TC_04_camiones_refleja_area_y_ruta(client, ts01):
    [c] = [c for c in client.get("/camiones", headers=auth(ts01["token"])).json() if c["codigo"] == str(SERIE)]
    assert c["area"] == "Diesel" and c["ruta"] == ["Diesel", "Ad-Blue", "Salida"]
    assert c["conductor"] == "Conductor TS01"


def test_TC_05_avanzar_hasta_salida(client, ts01):
    h = auth(ts01["token"])
    r1 = client.post(f"/camiones/{SERIE}/avanzar", headers=h).json()
    assert (r1["area_anterior"], r1["area_nueva"]) == ("Diesel", "Ad-Blue")
    r2 = client.post(f"/camiones/{SERIE}/avanzar", headers=h).json()
    assert (r2["area_anterior"], r2["area_nueva"]) == ("Ad-Blue", "Salida")
    assert all(c["codigo"] != str(SERIE) for c in client.get("/camiones", headers=h).json())
    assert client.post(f"/camiones/{SERIE}/avanzar", headers=h).status_code == 404
