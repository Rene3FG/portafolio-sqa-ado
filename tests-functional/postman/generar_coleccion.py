#!/usr/bin/env python3
"""Genera SCA.postman_collection.json y local.postman_environment.json (Postman v2.1).

Cada request lleva aserciones de: código de estado, tiempo de respuesta (< MAX_MS) y esquema JSON.
Las variables se encadenan: token (login) → serie (POST /corridas) → mov_id (POST /movimientos)
→ camion_id (GET /camiones) → avance por la ruta.

Uso: python3 generar_coleccion.py   (escribe los dos JSON junto a este script)
"""
import json
import uuid
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MAX_MS = 1000


def js(*lineas):
    return [l for l in lineas]


def comunes(status, schema=None, extra=()):
    lineas = [
        f"pm.test('Estado HTTP {status}', () => pm.response.to.have.status({status}));",
        f"pm.test('Tiempo de respuesta < {MAX_MS} ms', () => pm.expect(pm.response.responseTime).to.be.below({MAX_MS}));",
    ]
    if schema is not None:
        lineas.append(f"const esquema = {json.dumps(schema, ensure_ascii=False)};")
        lineas.append("pm.test('Cuerpo cumple el esquema JSON', () => pm.response.to.have.jsonSchema(esquema));")
    lineas.extend(extra)
    return lineas


def req(nombre, metodo, ruta, tests, body=None, auth="{{token}}", pre=None, descripcion=""):
    headers = [{"key": "Content-Type", "value": "application/json"}]
    if auth:
        headers.append({"key": "Authorization", "value": f"Bearer {auth}"})
    item = {
        "name": nombre,
        "request": {
            "method": metodo,
            "header": headers,
            "url": {"raw": "{{baseUrl}}" + ruta, "host": ["{{baseUrl}}"],
                    "path": [p for p in ruta.split("?")[0].strip("/").split("/") if p]},
            "description": descripcion,
        },
        "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": tests}}],
    }
    if body is not None:
        item["request"]["body"] = {"mode": "raw", "raw": json.dumps(body, ensure_ascii=False, indent=2),
                                   "options": {"raw": {"language": "json"}}}
    if pre:
        item["event"].insert(0, {"listen": "prerequest", "script": {"type": "text/javascript", "exec": pre}})
    return item


ERROR = {"type": "object", "required": ["detail"], "properties": {"detail": {}}}
LOGIN_OK = {"type": "object", "required": ["id", "username", "rol", "token"],
            "properties": {"id": {"type": "integer"}, "username": {"type": "string"},
                           "rol": {"type": "string"}, "token": {"type": "string", "pattern": r"^[\w-]+\.[\w-]+\.[\w-]+$"}}}
ME = {"type": "object", "required": ["sub", "username", "rol", "exp"],
      "properties": {"sub": {"type": "string"}, "username": {"type": "string"},
                     "rol": {"type": "string"}, "exp": {"type": "integer"}}}
CORRIDA = {"type": "object",
           "required": ["id", "fecha", "serie", "tipo_nombre", "need_diesel", "need_adblue", "conductor"],
           "properties": {"id": {"type": "integer"}, "serie": {"type": "integer"},
                          "tipo_nombre": {"type": "string"}, "fecha": {"type": "string", "format": "date"}}}
CAMION = {"type": "object", "required": ["id", "codigo", "tipo", "area", "ruta"],
          "properties": {"id": {"type": "string"}, "codigo": {"type": "string"}, "tipo": {"type": "string"},
                         "area": {"type": "string"}, "ruta": {"type": "array", "items": {"type": "string"}}}}
CAMIONES = {"type": "array", "items": CAMION}
AVANCE = {"type": "object", "required": ["ok", "serie", "area_anterior", "area_nueva"],
          "properties": {"ok": {"const": True}, "serie": {"type": "integer"},
                         "area_nueva": {"type": "string"}}}
MOV = {"type": "object", "required": ["ok", "id", "serie", "area"],
       "properties": {"ok": {"const": True}, "id": {"type": "integer"}, "serie": {"type": "integer"}}}
HEALTH = {"type": "object", "required": ["status", "db"],
          "properties": {"status": {"const": "ok"}, "db": {"const": "ok"}}}

carpetas = [
    {"name": "0. Disponibilidad", "item": [
        req("GET /health", "GET", "/health", comunes(200, HEALTH), auth=None),
    ]},
    {"name": "1. Autenticación", "item": [
        req("Login inválido → 401", "POST", "/login",
            comunes(401, ERROR, ["pm.test('No entrega token', () => pm.expect(pm.response.json()).to.not.have.property('token'));"]),
            body={"username": "{{username}}", "password": "contraseña-incorrecta"}, auth=None),
        req("Login válido → 200 (guarda token)", "POST", "/login",
            comunes(200, LOGIN_OK, ["const j = pm.response.json();",
                                    "pm.collectionVariables.set('token', j.token);",
                                    "pm.test('Rol Administrador', () => pm.expect(j.rol).to.eql('Administrador'));"]),
            body={"username": "{{username}}", "password": "{{password}}"}, auth=None),
        req("Ruta protegida sin token → 401", "GET", "/camiones", comunes(401, ERROR), auth=None),
        req("Ruta protegida con token inválido → 401", "GET", "/camiones",
            comunes(401, ERROR, ["pm.test('Mensaje Token inválido', () => pm.expect(pm.response.json().detail).to.eql('Token inválido'));"]),
            auth="eyJhbGciOiJIUzI1NiJ9.e30.firma-falsa"),
        req("Ruta protegida con token válido → 200", "GET", "/camiones", comunes(200, CAMIONES)),
        req("GET /me", "GET", "/me",
            comunes(200, ME, ["pm.test('Es el usuario del login', () => pm.expect(pm.response.json().username).to.eql(pm.environment.get('username') || pm.collectionVariables.get('username')));"])),
        req("Seguridad: GET /usuarios sin token debería ser 401", "GET", "/usuarios", comunes(401, ERROR), auth=None,
            descripcion="Requisito de seguridad. Falla en el SUT actual (devuelve 200 con la lista de usuarios): "
                        "ver metrics-static/deuda_tecnica.md §3.3."),
    ]},
    {"name": "2. Corridas", "item": [
        req("POST /corridas válido → 201 (guarda serie)", "POST", "/corridas",
            comunes(201, CORRIDA, ["const j = pm.response.json();",
                                   "pm.test('Serie y necesidades guardadas', () => { pm.expect(j.serie).to.eql(Number(pm.collectionVariables.get('serie'))); pm.expect(j.need_diesel).to.eql(1); pm.expect(j.need_adblue).to.eql(1); });"]),
            body={"serie": "{{serie_num}}", "tipo_nombre": "ADO", "need_diesel": 1, "need_adblue": 1,
                  "conductor": "Conductor Postman", "terminal_origen": "Oaxaca", "terminal_destino": "CDMX"},
            pre=["const s = 91000 + Math.floor(Math.random() * 999);",
                 "pm.collectionVariables.set('serie', String(s));",
                 "pm.collectionVariables.set('serie_num', String(s));"]),
        req("POST /corridas inválido (serie no numérica) → 422", "POST", "/corridas",
            comunes(422, ERROR), body={"serie": "abc", "tipo_nombre": "ADO"}),
        req("POST /corridas inválido (tipo inexistente) → 400", "POST", "/corridas",
            comunes(400, ERROR), body={"serie": 90999, "tipo_nombre": "NO-EXISTE"}),
        req("POST /corridas duplicado → 409", "POST", "/corridas",
            comunes(409, ERROR, ["pm.test('Mensaje de duplicado', () => pm.expect(pm.response.json().detail).to.include('Ya existe'));"]),
            body={"serie": "{{serie_num}}", "tipo_nombre": "ADO"},
            descripcion="Comportamiento observado: el SUT rechaza la segunda corrida de la misma serie el mismo día con 409 Conflict."),
        req("GET /corridas/{serie}", "GET", "/corridas/{{serie}}",
            comunes(200, CORRIDA, ["pm.test('Es la corrida creada', () => pm.expect(pm.response.json().conductor).to.eql('Conductor Postman'));"])),
    ]},
    {"name": "3. Flujo del patio", "item": [
        req("POST /movimientos (entrada a Diesel, guarda mov_id)", "POST", "/movimientos",
            comunes(201, MOV, ["pm.collectionVariables.set('mov_id', pm.response.json().id);"]),
            body={"serie": "{{serie_num}}", "area_nombre": "DIESEL"}),
        req("GET /camiones (camión en Diesel, guarda camion_id)", "GET", "/camiones",
            comunes(200, CAMIONES, [
                "const c = pm.response.json().find(x => x.codigo === pm.collectionVariables.get('serie'));",
                "pm.test('El camión aparece en Diesel con su ruta', () => { pm.expect(c).to.be.an('object'); pm.expect(c.area).to.eql('Diesel'); pm.expect(c.ruta).to.eql(['Diesel','Ad-Blue','Salida']); });",
                "if (c) pm.collectionVariables.set('camion_id', c.id);"])),
        req("POST /camiones/{serie}/avanzar → Ad-Blue", "POST", "/camiones/{{serie}}/avanzar",
            comunes(200, AVANCE, ["pm.test('Diesel → Ad-Blue', () => { const j = pm.response.json(); pm.expect(j.area_anterior).to.eql('Diesel'); pm.expect(j.area_nueva).to.eql('Ad-Blue'); });"])),
        req("POST /camiones/{serie}/avanzar → Salida", "POST", "/camiones/{{serie}}/avanzar",
            comunes(200, AVANCE, ["pm.test('Ad-Blue → Salida', () => pm.expect(pm.response.json().area_nueva).to.eql('Salida'));"])),
        req("GET /camiones (el camión ya salió del patio)", "GET", "/camiones",
            comunes(200, CAMIONES, ["pm.test('Ya no está en el patio', () => pm.expect(pm.response.json().map(x => x.codigo)).to.not.include(pm.collectionVariables.get('serie')));"])),
    ]},
]

coleccion = {
    "info": {
        "_postman_id": str(uuid.uuid5(uuid.NAMESPACE_URL, "sca-portafolio-sqa")),
        "name": "SCA ADO Oaxaca — Portafolio SQA (caja negra)",
        "description": "Pruebas de caja negra de la API del Sistema de Control de Autobuses. "
                       "Requiere la API local (DISABLE_SYNC=1) y el environment local.",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "item": carpetas,
    "variable": [{"key": k, "value": ""} for k in ("token", "serie", "mov_id", "camion_id")],
    "event": [{"listen": "prerequest", "script": {"type": "text/javascript", "exec": [
        "// serie_num: la serie como número para los cuerpos JSON",
        "pm.collectionVariables.set('serie_num', pm.collectionVariables.get('serie') || '0');"]}}],
}
# los cuerpos usan "{{serie_num}}" entre comillas; se reemplaza por el número sin comillas
texto = json.dumps(coleccion, ensure_ascii=False, indent=2).replace('\\"{{serie_num}}\\"', "{{serie_num}}")
(AQUI / "SCA.postman_collection.json").write_text(texto + "\n", encoding="utf-8")

entorno = {
    "id": str(uuid.uuid5(uuid.NAMESPACE_URL, "sca-local-env")),
    "name": "SCA local (Docker)",
    "values": [
        {"key": "baseUrl", "value": "http://localhost:8000", "enabled": True},
        {"key": "username", "value": "admin", "enabled": True},
        {"key": "password", "value": "demo2026", "enabled": True, "type": "secret"},
    ],
    "_postman_variable_scope": "environment",
}
(AQUI / "local.postman_environment.json").write_text(json.dumps(entorno, ensure_ascii=False, indent=2) + "\n",
                                                     encoding="utf-8")
print("Colección y environment generados en", AQUI)
