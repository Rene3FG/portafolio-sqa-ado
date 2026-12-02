"""Pruebas de seguridad (control de acceso) del SUT.

SEC-01..05 afirman el requisito de seguridad esperado: un endpoint que modifica o expone datos
sensibles debe responder 401 sin token. Si FALLAN es porque la vulnerabilidad existe (ver
metrics-static/deuda_tecnica.md §3.3). SEC-06..08 verifican los controles que sí están implementados.
Todo corre contra la BD local; los datos alterados se restauran al terminar.
"""
import pytest
from sqlalchemy import text

from conftest import auth
from tiempo import hoy

pytestmark = pytest.mark.requiere_bd


@pytest.fixture
def restaurar_usuarios(bd):
    yield
    from scripts import reset_demo
    with bd() as c:
        c.execute(text("DELETE FROM users WHERE username LIKE 'sqa_tmp%'"))
        c.execute(text("DELETE FROM shift_closures WHERE shift = 9"))
    reset_demo.main()   # vuelve a fijar contraseñas, roles y is_active de los usuarios de la demo


def id_usuario(bd, username):
    with bd() as c:
        return c.execute(text("SELECT id FROM users WHERE username=:u"), {"u": username}).scalar()


def test_SEC_01_cambiar_password_ajena_sin_token(client, bd, restaurar_usuarios):
    uid = id_usuario(bd, "op_lav_ext")
    r = client.put(f"/usuarios/{uid}", json={"password": "tomada-por-atacante"})
    toma = client.post("/login", json={"username": "op_lav_ext", "password": "tomada-por-atacante"})
    assert r.status_code == 401, (
        f"PUT /usuarios/{uid} sin token respondió {r.status_code}; login con la contraseña nueva: "
        f"{toma.status_code} → toma de cuenta posible")


def test_SEC_02_desactivar_usuario_sin_token(client, bd, token_admin, restaurar_usuarios):
    r = client.post("/usuarios", headers=auth(token_admin), json={
        "username": "sqa_tmp_1", "password": "x12345678", "first_name": "Tmp", "last_name": "SQA",
        "rol": "Operator"})
    assert r.status_code == 201, r.text
    r = client.delete(f"/usuarios/{r.json()['id']}")
    assert r.status_code == 401, f"DELETE /usuarios sin token respondió {r.status_code}"


def test_SEC_03_listar_usuarios_sin_token(client):
    r = client.get("/usuarios")
    assert r.status_code == 401, f"GET /usuarios sin token respondió {r.status_code} con {len(r.json())} usuarios"


def test_SEC_04_archivar_turno_sin_token(client, restaurar_usuarios):
    r = client.post("/turno/archivar", json={"turno": 9, "usuario_id": 1})
    assert r.status_code == 401, f"POST /turno/archivar sin token respondió {r.status_code}"


def test_SEC_05_mover_camion_sin_token(client, bd):
    with bd() as c:
        rid = c.execute(text("INSERT INTO records (date, serial_number, is_active) VALUES (:f, 90050, true)"
                             " RETURNING id"), {"f": hoy()}).scalar()
    r = client.put(f"/camiones/{rid}", json={"area": "Diesel"})
    assert r.status_code == 401, f"PUT /camiones/{rid} sin token respondió {r.status_code}"


def test_SEC_06_token_invalido_401(client):
    r = client.get("/camiones", headers={"Authorization": "Bearer no.es.un.jwt"})
    assert r.status_code == 401 and r.json()["detail"] == "Token inválido"


def test_SEC_07_operador_no_avanza_camion_de_otra_area(client, bd, token_diesel):
    with bd() as c:
        rid = c.execute(text("INSERT INTO records (date, serial_number, is_active) VALUES (:f, 90051, true)"
                             " RETURNING id"), {"f": hoy()}).scalar()
        c.execute(text("INSERT INTO movements (record_id, area_id, serial_number, date, entry_time)"
                       " VALUES (:r, (SELECT id FROM area WHERE name='DRAINAGE'), 90051, :f, '08:00')"),
                  {"r": rid, "f": hoy()})
    r = client.post("/camiones/90051/avanzar", headers=auth(token_diesel))
    assert r.status_code == 403


def test_SEC_08_operador_no_crea_areas(client, token_diesel):
    r = client.post("/areas", headers=auth(token_diesel), json={"nombre": "PATIO PRUEBA SEC", "capacidad": 1})
    assert r.status_code == 403
