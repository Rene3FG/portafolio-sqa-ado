"""Configuración común del arnés de pruebas (PyTest).

Las pruebas corren SIEMPRE contra el Postgres local en Docker (nunca Supabase):
    DATABASE_URL=postgresql://postgres:sqa@127.0.0.1:5434/sca   (valor por defecto)
Antes de importar la API se fija DISABLE_SYNC=1 para no tocar Google Sheets.
"""
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest

ROOT = Path(__file__).resolve().parents[1]
SUT = ROOT / "sut"

os.environ.setdefault("DATABASE_URL", "postgresql://postgres:sqa@127.0.0.1:5434/sca")
os.environ["DISABLE_SYNC"] = "1"
os.environ.setdefault("JWT_SECRET", "sqa-portafolio-jwt-secret-local-0123456789abcdef")
os.environ.setdefault("CHECKIN_TOKEN", "token-de-prueba")

if urlparse(os.environ["DATABASE_URL"]).hostname not in ("localhost", "127.0.0.1", "postgres"):
    sys.exit("Abortado: las pruebas solo corren contra una base local (DATABASE_URL).")

if str(SUT) not in sys.path:
    sys.path.insert(0, str(SUT))

# Series reservadas para datos de prueba: nunca chocan con las unidades de la demo (101, 102).
SERIE_MIN, SERIE_MAX = 90000, 90999


def _bd_disponible() -> bool:
    from sqlalchemy import create_engine, text
    try:
        with create_engine(os.environ["DATABASE_URL"]).connect() as c:
            c.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def pytest_collection_modifyitems(config, items):
    if _bd_disponible():
        return
    salto = pytest.mark.skip(reason="BD local no disponible (levanta Postgres: tests-functional/run_tests.sh)")
    for item in items:
        if "requiere_bd" in item.keywords:
            item.add_marker(salto)


def pytest_configure(config):
    config.addinivalue_line("markers", "requiere_bd: la prueba necesita el Postgres local")


@pytest.fixture(scope="session")
def api_mod():
    import api
    return api


@pytest.fixture(scope="session")
def client(api_mod):
    from fastapi.testclient import TestClient
    # raise_server_exceptions=False: un error 500 se observa como respuesta HTTP (caja negra),
    # no como excepción de Python, igual que lo vería el frontend.
    return TestClient(api_mod.app, raise_server_exceptions=False)


@pytest.fixture(scope="session", autouse=True)
def demo_sembrada():
    """Catálogos y usuarios de prueba (admin, op_* / demo2026) vía el script del propio SUT."""
    if _bd_disponible():
        from scripts import reset_demo
        reset_demo.main()
    yield


def _limpiar(conn):
    from sqlalchemy import text
    p = {"a": SERIE_MIN, "b": SERIE_MAX}
    conn.execute(text("DELETE FROM movements WHERE serial_number BETWEEN :a AND :b"), p)
    conn.execute(text("DELETE FROM area_checklists WHERE record_id IN"
                      " (SELECT id FROM records WHERE serial_number BETWEEN :a AND :b)"), p)
    conn.execute(text("DELETE FROM records WHERE serial_number BETWEEN :a AND :b"), p)
    conn.execute(text("DELETE FROM trips WHERE serial_number BETWEEN :a AND :b"), p)
    conn.execute(text("DELETE FROM times WHERE serial_number BETWEEN :a AND :b"), p)
    conn.execute(text("DELETE FROM area WHERE name LIKE 'PATIO PRUEBA%'"))


@pytest.fixture
def bd(api_mod):
    """Conexión transaccional para preparar/verificar datos; limpia las series de prueba antes y después."""
    with api_mod.db() as c:
        _limpiar(c)
    yield api_mod.db
    with api_mod.db() as c:
        _limpiar(c)


def _login(client, usuario, password="demo2026"):
    r = client.post("/login", json={"username": usuario, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="session")
def token_admin(client, demo_sembrada):
    return _login(client, "admin")


@pytest.fixture(scope="session")
def token_diesel(client, demo_sembrada):
    return _login(client, "op_diesel")


def auth(token):
    return {"Authorization": f"Bearer {token}"}
