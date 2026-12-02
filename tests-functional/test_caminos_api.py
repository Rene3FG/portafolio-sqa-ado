"""Pruebas de caminos independientes y valores frontera (caja blanca) de
api.update_tiempos y api.get_camiones, derivadas de metrics-static/mccabe.md §6.

Se ejecutan con TestClient contra la API real y el Postgres local.
"""
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from conftest import auth
from tiempo import hoy

pytestmark = pytest.mark.requiere_bd


def times_row(bd, serie):
    with bd() as c:
        return c.execute(text("SELECT * FROM times WHERE serial_number=:s"), {"s": serie}).fetchone()


def insertar_times(bd, serie, entrada=None, salida=None):
    with bd() as c:
        c.execute(text("INSERT INTO times (serial_number, entry_time_num, exit_time_num, last_modified_by)"
                       " VALUES (:s, :e, :x, 'sheets')"), {"s": serie, "e": entrada, "x": salida})


# ── update_tiempos ─────────────────────────────────────────────────────────

def test_UT_01_cuerpo_vacio_400(client, bd):
    r = client.put("/tiempos/90001", json={})
    assert r.status_code == 400
    assert times_row(bd, 90001) is None


def test_UT_02_serie_nueva_solo_hora_entrada_inserta_sin_duracion(client, bd):
    r = client.put("/tiempos/90002", json={"hora_entrada": "08:15:00"})
    assert r.status_code == 200, r.text
    fila = times_row(bd, 90002)
    assert fila is not None and str(fila.entry_time) == "08:15:00"
    assert fila.duration_days is None
    assert fila.is_dirty is True and fila.last_modified_by == "app"


def test_UT_03_serie_nueva_con_entrada_y_salida_calcula_duracion(client, bd):
    r = client.put("/tiempos/90003", json={"hora_entrada_num": 0.5, "hora_salida_num": 0.75})
    assert r.status_code == 200, r.text
    assert times_row(bd, 90003).duration_days == Decimal("0.2500")


def test_UT_04_serie_existente_sin_numericos_actualiza(client, bd):
    insertar_times(bd, 90004)
    r = client.put("/tiempos/90004", json={"completado": True})
    assert r.status_code == 200, r.text
    fila = times_row(bd, 90004)
    assert fila.is_completed is True and fila.duration_days is None


def test_UT_05_existente_con_ambos_numericos_recalcula_con_datos_de_bd(client, bd):
    insertar_times(bd, 90005, entrada=0.5, salida=0.75)
    r = client.put("/tiempos/90005", json={"completado": True})
    assert r.status_code == 200, r.text
    assert times_row(bd, 90005).duration_days == Decimal("0.2500")


def test_UT_06_existente_con_entrada_y_salida_nueva_del_cuerpo(client, bd):
    """Caso de uso normal: la entrada se registró antes (BD, numeric → Decimal) y ahora llega la
    salida desde la UI (JSON → float). Esperado: 200 y duración = salida − entrada."""
    insertar_times(bd, 90006, entrada=0.5)
    r = client.put("/tiempos/90006", json={"hora_salida_num": 0.75})
    assert r.status_code == 200, f"HTTP {r.status_code}: {r.text}"
    assert times_row(bd, 90006).duration_days == Decimal("0.2500")


def test_UT_07_frontera_entrada_a_medianoche(client, bd):
    """Valor frontera: 0.0 = 00:00 es una hora válida (fracción de día de Excel).
    Esperado: duración 0.25 (de 00:00 a 06:00)."""
    r = client.put("/tiempos/90007", json={"hora_entrada_num": 0.0, "hora_salida_num": 0.25})
    assert r.status_code == 200, r.text
    assert times_row(bd, 90007).duration_days == Decimal("0.2500")


def test_UT_08_frontera_salida_antes_de_entrada_caracterizacion(client, bd):
    """Prueba de caracterización: documenta el comportamiento actual (no hay validación y se guarda
    una duración negativa). Ver deuda B3 en metrics-static/deuda_tecnica.md."""
    r = client.put("/tiempos/90008", json={"hora_entrada_num": 0.75, "hora_salida_num": 0.5})
    assert r.status_code == 200
    assert times_row(bd, 90008).duration_days == Decimal("-0.2500")


# ── get_camiones ───────────────────────────────────────────────────────────

def alta(bd, serie, fecha=None, area=None, con_trip=True, activo=True, needs=("needs_diesel",)):
    """Crea trip (opcional) + record (+ movimiento en `area`, nombre de BD) para una serie de prueba."""
    f = fecha or hoy()
    with bd() as c:
        if con_trip:
            cols = {n: int(n in needs) for n in ("needs_drainage", "needs_diesel", "needs_adblue",
                                                 "needs_workshop", "needs_int_wash", "needs_ext_wash")}
            c.execute(text(
                "INSERT INTO trips (date, serial_number, type_id, driver_name, origin_terminal,"
                " destination_terminal, notes, " + ", ".join(cols) + ")"
                " VALUES (:f, :s, (SELECT id FROM bus_types WHERE name='ADO'), 'Juan Pérez', 'Oaxaca',"
                " 'Puebla', 'prueba', " + ", ".join(f":{k}" for k in cols) + ")"),
                {"f": f, "s": serie, **cols})
        rid = c.execute(text("INSERT INTO records (date, serial_number, is_active) VALUES (:f, :s, :a)"
                             " RETURNING id"), {"f": f, "s": serie, "a": activo}).scalar()
        if area:
            c.execute(text("INSERT INTO movements (record_id, area_id, serial_number, date, entry_time)"
                           " VALUES (:r, (SELECT id FROM area WHERE name=:a), :s, :f, '08:00')"),
                      {"r": rid, "a": area, "s": serie, "f": f})
    return rid


def por_codigo(r, serie):
    return [c for c in r.json() if c["codigo"] == str(serie)]


def test_GC_01_sin_token_401(client):
    assert client.get("/camiones").status_code == 401


def test_GC_02_fecha_sin_registros_lista_vacia(client, token_admin):
    r = client.get("/camiones", params={"fecha": "2001-01-01"}, headers=auth(token_admin))
    assert r.status_code == 200 and r.json() == []


def test_GC_03_camion_completo(client, bd, token_admin):
    alta(bd, 90020, area="DIESEL", needs=("needs_diesel", "needs_adblue"))
    [c] = por_codigo(client.get("/camiones", headers=auth(token_admin)), 90020)
    assert c["tipo"] == "ADO" and c["area"] == "Diesel"
    assert (c["conductor"], c["origen"], c["destino"], c["observaciones"]) == ("Juan Pérez", "Oaxaca", "Puebla", "prueba")
    assert c["ruta"] == ["Diesel", "Ad-Blue", "Salida"]


def test_GC_04_registro_sin_corrida_ni_movimientos_usa_defaults(client, bd, token_admin):
    alta(bd, 90021, con_trip=False)
    [c] = por_codigo(client.get("/camiones", headers=auth(token_admin)), 90021)
    assert c["tipo"] == "Desconocido" and c["area"] == "Desfogue"
    assert c["conductor"] == c["origen"] == c["destino"] == c["observaciones"] == ""
    assert c["ruta"] == ["Salida"]


def test_GC_05_operador_solo_ve_su_area(client, bd, token_diesel):
    alta(bd, 90022, area="DIESEL")
    alta(bd, 90023, area="DRAINAGE")
    r = client.get("/camiones", headers=auth(token_diesel))
    assert r.status_code == 200
    codigos = {c["codigo"] for c in r.json()}
    assert "90022" in codigos and "90023" not in codigos
    assert all(c["area"] == "Diesel" for c in r.json())


def test_GC_06_operador_con_area_vacia(client, bd):
    alta(bd, 90024, area="DIESEL")
    tok = client.post("/login", json={"username": "op_taller", "password": "demo2026"}).json()["token"]
    r = client.get("/camiones", headers=auth(tok))
    assert r.status_code == 200 and r.json() == []


def test_GC_07_frontera_area_sin_traduccion(client, bd, token_admin):
    with bd() as c:
        c.execute(text("INSERT INTO area (name, capacity) VALUES ('PATIO PRUEBA X', 1)"))
    alta(bd, 90025, area="PATIO PRUEBA X")
    [c] = por_codigo(client.get("/camiones", headers=auth(token_admin)), 90025)
    assert c["area"] == "PATIO PRUEBA X"


def test_GC_08_fecha_por_defecto_y_explicita(client, bd, token_admin):
    ayer = hoy() - timedelta(days=1)
    alta(bd, 90026, area="DIESEL")
    alta(bd, 90027, fecha=ayer, area="DIESEL")
    hoy_ = {c["codigo"] for c in client.get("/camiones", headers=auth(token_admin)).json()}
    ayer_ = {c["codigo"] for c in client.get("/camiones", params={"fecha": str(ayer)},
                                              headers=auth(token_admin)).json()}
    assert "90026" in hoy_ and "90027" not in hoy_
    assert "90027" in ayer_ and "90026" not in ayer_


def test_GC_09_registro_inactivo_no_aparece(client, bd, token_admin):
    alta(bd, 90028, area="DIESEL", activo=False)
    assert por_codigo(client.get("/camiones", headers=auth(token_admin)), 90028) == []
