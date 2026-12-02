"""Health-check agregado al SUT (commit "SUT: GET /health ...")."""
import pytest
from sqlalchemy import create_engine


@pytest.mark.requiere_bd
def test_HC_01_bd_disponible_200(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok"}


def test_HC_02_bd_caida_503(client, api_mod, monkeypatch):
    # puerto 1: conexión rechazada al instante, simula la BD caída
    monkeypatch.setattr(api_mod, "engine", create_engine("postgresql://x:y@127.0.0.1:1/z"))
    r = client.get("/health")
    assert r.status_code == 503
    assert r.json() == {"status": "error", "db": "error"}


def test_HC_03_no_requiere_token(client):
    assert client.get("/health").status_code != 401
