"""Pruebas unitarias de caja blanca de routing.py (32 casos).

Nomenclatura (la del Documento de Pruebas del equipo; ese PDF no estaba disponible al armar
este portafolio, así que los casos se rediseñaron conservando los prefijos y las cantidades):

  ED-01..04  Estructuras de datos: invariantes de WORKFLOW_ORDER y NEED_FIELD_TO_AREA
  CR-01..13  calcular_ruta(trip_row): partición de equivalencia y valores frontera de needs_*
  SA-01..12  siguiente_area(area_actual, ruta): cada rama + fronteras (inicio, fin, ruta vacía)
  EN-01..03  Encadenamiento calcular_ruta → siguiente_area (recorrido completo de la ruta)

Cobertura objetivo: 100 % de sentencias y ramas de routing.py.
"""
from types import SimpleNamespace

import pytest

from routing import NEED_FIELD_TO_AREA, WORKFLOW_ORDER, calcular_ruta, siguiente_area

CAMPOS = list(NEED_FIELD_TO_AREA)          # needs_drainage, needs_diesel, ...


def trip(**needs):
    """Fila de corrida con todos los needs_* en 0 salvo los indicados (como una Row de SQLAlchemy)."""
    base = {c: 0 for c in CAMPOS}
    base.update(needs)
    return SimpleNamespace(**base)


# ── ED: estructuras de datos ────────────────────────────────────────────────

def test_ED_01_orden_canonico_del_patio():
    assert WORKFLOW_ORDER == ["Desfogue", "Diesel", "Ad-Blue", "Taller", "Lavado Interior", "Lavado Exterior"]


def test_ED_02_seis_banderas_mapeadas_a_areas_distintas():
    assert len(NEED_FIELD_TO_AREA) == 6
    assert len(set(NEED_FIELD_TO_AREA.values())) == 6


def test_ED_03_toda_area_mapeada_esta_en_el_flujo():
    assert set(NEED_FIELD_TO_AREA.values()) == set(WORKFLOW_ORDER)


def test_ED_04_recepcion_y_salida_fuera_del_flujo_secuencial():
    assert "Recepción" not in WORKFLOW_ORDER and "Salida" not in WORKFLOW_ORDER
    assert "needs_reception" not in NEED_FIELD_TO_AREA


# ── CR: calcular_ruta ──────────────────────────────────────────────────────

@pytest.mark.parametrize("cid, campo, area", [
    ("CR-02", "needs_drainage", "Desfogue"),
    ("CR-03", "needs_diesel", "Diesel"),
    ("CR-04", "needs_adblue", "Ad-Blue"),
    ("CR-05", "needs_workshop", "Taller"),
    ("CR-06", "needs_int_wash", "Lavado Interior"),
    ("CR-07", "needs_ext_wash", "Lavado Exterior"),
])
def test_CR_02_a_07_una_sola_area(cid, campo, area):
    assert calcular_ruta(trip(**{campo: 1})) == [area, "Salida"]


def test_CR_01_sin_necesidades_solo_salida():
    assert calcular_ruta(trip()) == ["Salida"]


def test_CR_08_todas_las_areas_en_orden_canonico():
    assert calcular_ruta(trip(**{c: 1 for c in CAMPOS})) == WORKFLOW_ORDER + ["Salida"]


def test_CR_09_orden_del_patio_no_el_de_captura():
    # se piden Lavado Exterior y Desfogue: la ruta respeta WORKFLOW_ORDER
    assert calcular_ruta(trip(needs_ext_wash=1, needs_drainage=1)) == ["Desfogue", "Lavado Exterior", "Salida"]


@pytest.mark.parametrize("cid, valor", [("CR-10a", 2), ("CR-10b", True), ("CR-10c", "1")])
def test_CR_10_valores_verdaderos_no_binarios(cid, valor):
    # frontera de dominio: el Sheet a veces trae 2, True o "1"; todos cuentan como requerido
    assert calcular_ruta(trip(needs_diesel=valor)) == ["Diesel", "Salida"]


@pytest.mark.parametrize("cid, valor", [("CR-11a", 0), ("CR-11b", None), ("CR-11c", False), ("CR-11d", "")])
def test_CR_11_valores_falsos(cid, valor):
    assert calcular_ruta(trip(needs_diesel=valor)) == ["Salida"]


def test_CR_12_objeto_sin_atributos_no_falla():
    # getattr(..., None): una fila sin columnas needs_* (corrida no encontrada) da solo Salida
    assert calcular_ruta(SimpleNamespace()) == ["Salida"]
    assert calcular_ruta(None) == ["Salida"]


def test_CR_13_needs_reception_se_ignora():
    assert calcular_ruta(trip(needs_reception=1)) == ["Salida"]
    assert calcular_ruta(trip(needs_reception=1, needs_adblue=1)) == ["Ad-Blue", "Salida"]


# ── SA: siguiente_area ─────────────────────────────────────────────────────

RUTA = ["Desfogue", "Diesel", "Ad-Blue", "Salida"]


@pytest.mark.parametrize("cid, actual, esperado", [
    ("SA-04", "Desfogue", "Diesel"),          # primer paso → segundo
    ("SA-05", "Diesel", "Ad-Blue"),           # paso intermedio
    ("SA-06", "Ad-Blue", "Salida"),           # último paso real → Salida
    ("SA-07", "Salida", "Salida"),            # frontera: ya en Salida, i+1 == len(ruta)
])
def test_SA_04_a_07_avance_dentro_de_la_ruta(cid, actual, esperado):
    assert siguiente_area(actual, RUTA) == esperado


def test_SA_01_ruta_vacia_manda_a_salida():
    assert siguiente_area("Diesel", []) == "Salida"


def test_SA_02_area_fuera_de_ruta_va_al_primer_paso():
    assert siguiente_area("Taller", RUTA) == "Desfogue"


def test_SA_03_sin_area_actual_va_al_primer_paso():
    # camión recién registrado, sin movimientos (area_actual = None)
    assert siguiente_area(None, RUTA) == "Desfogue"


def test_SA_08_ruta_solo_salida():
    assert siguiente_area(None, ["Salida"]) == "Salida"
    assert siguiente_area("Diesel", ["Salida"]) == "Salida"


def test_SA_09_comparacion_sensible_a_mayusculas():
    # "diesel" (minúsculas) no es "Diesel": se trata como fuera de ruta
    assert siguiente_area("diesel", RUTA) == "Desfogue"


def test_SA_10_nombre_de_bd_no_es_nombre_display():
    # el router trabaja con nombres display; un nombre crudo de BD ("DIESEL") se trata como fuera de ruta
    assert siguiente_area("DIESEL", RUTA) == "Desfogue"


def test_SA_11_ruta_de_un_paso():
    assert siguiente_area("Taller", ["Taller", "Salida"]) == "Salida"


def test_SA_12_ruta_sin_salida_final():
    # frontera: ruta mal formada sin "Salida"; al terminar devuelve "Salida" igualmente
    assert siguiente_area("Diesel", ["Desfogue", "Diesel"]) == "Salida"


# ── EN: encadenamiento ─────────────────────────────────────────────────────

def recorrer(t):
    ruta = calcular_ruta(t)
    visitadas, actual = [], None
    for _ in range(len(ruta) + 1):
        actual = siguiente_area(actual, ruta)
        visitadas.append(actual)
        if actual == "Salida":
            break
    return visitadas


def test_EN_01_recorrido_completo_seis_areas():
    assert recorrer(trip(**{c: 1 for c in CAMPOS})) == WORKFLOW_ORDER + ["Salida"]


def test_EN_02_recorrido_ruta_corta_de_la_demo():
    assert recorrer(trip(needs_drainage=1, needs_diesel=1, needs_adblue=1)) == ["Desfogue", "Diesel", "Ad-Blue", "Salida"]


def test_EN_03_sin_necesidades_sale_en_un_paso():
    assert recorrer(trip()) == ["Salida"]
