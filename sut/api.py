import os
import json
import bcrypt
import secrets
import threading
import schedule
import time
from datetime import datetime, date, timedelta
from typing import Optional
from contextlib import contextmanager, asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
import jwt

from config import DATABASE_URL
from db_client import AREA_NOMBRE_DB
from tiempo import ahora, hoy
import analiticas
from routing import calcular_ruta, siguiente_area
import checkin

JWT_SECRET = os.environ.get("JWT_SECRET", secrets.token_hex(32))
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = 12

ROLE_MAP = {
    "Administrator": "Administrador",
    "Supervisor":    "Supervisor",
    "Operator":      "Operador",
}

_bearer = HTTPBearer(auto_error=False)

def _make_token(payload: dict) -> str:
    data = {**payload, "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRE_HOURS)}
    return jwt.encode(data, JWT_SECRET, algorithm=JWT_ALGORITHM)

def get_current_user(creds: HTTPAuthorizationCredentials = Depends(_bearer)):
    if not creds:
        raise HTTPException(401, "Se requiere autenticación")
    try:
        return jwt.decode(creds.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Token expirado")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token inválido")

def require_role(*roles):
    def dep(user: dict = Depends(get_current_user)):
        if user.get("rol") not in roles:
            raise HTTPException(403, f"Se requiere rol: {', '.join(roles)}")
        return user
    return dep

def get_operador_area(user: dict = Depends(get_current_user)) -> Optional[str]:
    """None para Admin/Supervisor (sin restricción). Para Operador, el nombre
    display de su área asignada — resuelto fresco de la DB en cada request
    (no se embebe en el JWT) para que una reasignación aplique de inmediato,
    sin esperar a que expire la sesión de 12h."""
    if user.get("rol") != "Operador":
        return None
    with db() as conn:
        row = conn.execute(text(
            "SELECT a.name FROM users u JOIN area a ON a.id = u.assigned_area_id"
            " WHERE u.id = :id"
        ), {"id": int(user["sub"])}).fetchone()
    if not row:
        raise HTTPException(403, "Operador sin área asignada. Contacta al administrador.")
    return AREA_DB_TO_DISPLAY.get(row.name, row.name)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

@contextmanager
def db():
    with engine.connect() as conn:
        with conn.begin():
            yield conn

def row_to_dict(row):
    return dict(row._mapping)

def rows_to_list(rows):
    return [row_to_dict(r) for r in rows]


# ── Modelos Pydantic ──────────────────────────────────────────────

class CorrridaUpdate(BaseModel):
    hora_corrida:         Optional[str]  = None
    hora_salida:          Optional[str]  = None
    tipo_nombre:          Optional[str]  = None
    need_recepcion:       Optional[int]  = None
    need_desfogue:        Optional[int]  = None
    need_diesel:          Optional[int]  = None
    need_adblue:          Optional[int]  = None
    need_lav_ext:         Optional[int]  = None
    need_lav_int:         Optional[int]  = None
    need_taller:          Optional[int]  = None
    conductor:            Optional[str]  = None
    terminal_origen:      Optional[str]  = None
    terminal_destino:     Optional[str]  = None
    observaciones:        Optional[str]  = None

class CorridaCreate(BaseModel):
    serie:                int
    tipo_nombre:          str
    hora_corrida:         Optional[str] = None
    hora_salida:          Optional[str] = None
    need_recepcion:       Optional[int] = 0
    need_desfogue:        Optional[int] = 0
    need_diesel:          Optional[int] = 0
    need_adblue:          Optional[int] = 0
    need_lav_ext:         Optional[int] = 0
    need_lav_int:         Optional[int] = 0
    need_taller:          Optional[int] = 0
    conductor:            Optional[str] = None
    terminal_origen:      Optional[str] = None
    terminal_destino:     Optional[str] = None
    observaciones:        Optional[str] = None

class RegistroUpdate(BaseModel):
    ubicacion_texto: Optional[str]   = None
    tiempo_restante: Optional[float] = None
    avance:          Optional[float] = None

class MovimientoCreate(BaseModel):
    serie:        int
    area_nombre:  str
    hora_entrada: Optional[str] = None

class MovimientoUpdate(BaseModel):
    hora_salida:   Optional[str]   = None
    completado:    Optional[bool]  = None
    duracion_dias: Optional[float] = None

class ArchivarTurnoRequest(BaseModel):
    turno:      int
    usuario_id: int

class LoginRequest(BaseModel):
    username: str
    password: str

class UsuarioCreate(BaseModel):
    username:         str
    password:         str
    first_name:       str
    last_name:        str
    rol:              str
    shift_start_time: Optional[str] = None
    shift_end_time:   Optional[str] = None

class UsuarioUpdate(BaseModel):
    first_name:       Optional[str] = None
    last_name:        Optional[str] = None
    rol:              Optional[str] = None
    password:         Optional[str] = None
    assigned_area_id: Optional[int] = None

class AreaCreate(BaseModel):
    nombre: str
    capacidad: Optional[int] = 4

class AreaUpdate(BaseModel):
    capacidad: int

class TiemposUpdate(BaseModel):
    hora_entrada:     Optional[str]   = None  # "HH:MM:SS"
    hora_entrada_num: Optional[float] = None  # serial Excel
    hora_salida_num:  Optional[float] = None  # serial Excel
    completado:       Optional[bool]  = None

class CamionUpdate(BaseModel):
    area:       Optional[str]  = None  # nombre display: "Diesel", "Taller", "Fuera"…
    finalizado: Optional[bool] = None

class HistorialCreate(BaseModel):
    tipo:    Optional[str] = None
    unidad:  Optional[str] = None
    fecha:   Optional[str] = None
    hora:    Optional[str] = None
    mensaje: Optional[str] = None


# ── Mapeo de nombres área: DB ↔ frontend testing/full-integration ─
# DB name (ej. "WORKSHOP")  →  display frontend (ej. "Taller")
AREA_DB_TO_DISPLAY = {
    'DIESEL':         'Diesel',
    'ADDBLUE':        'Ad-Blue',
    'WORKSHOP':       'Taller',
    'DRAINAGE':       'Desfogue',
    'EXTERIOR WASH':  'Lavado Exterior',
    'INTERIOR WASH':  'Lavado Interior',
    'RECEPTION':      'Descanso',
}
# Display frontend  →  DB name
AREA_DISPLAY_TO_DB = {v: k for k, v in AREA_DB_TO_DISPLAY.items()}


# ── Sync engine en hilo de fondo ─────────────────────────────────

def _run_sync_loop():
    try:
        from sync_engine import run_sync_cycle
        from config import SYNC_INTERVAL_SECONDS
        run_sync_cycle()
        schedule.every(SYNC_INTERVAL_SECONDS).seconds.do(run_sync_cycle)
        while True:
            schedule.run_pending()
            time.sleep(5)
    except Exception as e:
        print(f"[SYNC] Error en hilo de sync: {e}")

@asynccontextmanager
async def lifespan(app):
    if os.environ.get("DISABLE_SYNC") == "1":
        # demo local: no tocar el Google Sheet real con datos de prueba
        print("[SYNC] Desactivado por DISABLE_SYNC=1")
    elif (os.path.exists("/etc/secrets/service_account.json") or
            os.path.exists("credentials/service_account.json") or
            os.environ.get("GOOGLE_CREDS_FILE")):
        t = threading.Thread(target=_run_sync_loop, daemon=True)
        t.start()
        print("[SYNC] Hilo de sincronización iniciado")
    else:
        print("[SYNC] Sin credenciales Google — sync desactivado")
    yield

# ── App FastAPI + CORS ────────────────────────────────────────────

app = FastAPI(
    title="SCA API",
    version="1.0.0",
    description="API REST para el Sistema de Control de Autobuses — ADO Oaxaca",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health", summary="Estado de la API y de la conexión a la base de datos")
def health():
    """200 {"status":"ok","db":"ok"} si `SELECT 1` responde; 503 si la BD no está disponible.
    Sin autenticación: lo usan el smoke test, Docker (healthcheck) y el balanceador."""
    try:
        with db() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "error", "db": "error"})
    return {"status": "ok", "db": "ok"}

import chat
app.include_router(chat.crear_router(get_current_user, get_operador_area, db,
                                     AREA_DISPLAY_TO_DB, AREA_DB_TO_DISPLAY))


# ── Corridas (`/corridas`) ────────────────────────────────────────

CORRIDA_COLUMNS = (
    "c.id, c.date AS fecha, c.serial_number AS serie, c.type_id AS tipo_id,"
    " c.scheduled_time AS hora_corrida, c.departure_time AS hora_salida,"
    " c.needs_reception AS need_recepcion, c.needs_drainage AS need_desfogue,"
    " c.needs_diesel AS need_diesel, c.needs_adblue AS need_adblue,"
    " c.needs_ext_wash AS need_lav_ext, c.needs_int_wash AS need_lav_int,"
    " c.needs_workshop AS need_taller, c.sheets_row, c.is_dirty,"
    " c.last_modified_by, c.last_modified_at, c.sheets_synced_at,"
    " c.driver_name AS conductor, c.origin_terminal AS terminal_origen,"
    " c.destination_terminal AS terminal_destino, c.notes AS observaciones"
)

# Pydantic (español) -> columna real en "trips"
CORRIDA_FIELD_DB = {
    "hora_corrida":     "scheduled_time",
    "hora_salida":      "departure_time",
    "need_recepcion":   "needs_reception",
    "need_desfogue":    "needs_drainage",
    "need_diesel":      "needs_diesel",
    "need_adblue":      "needs_adblue",
    "need_lav_ext":     "needs_ext_wash",
    "need_lav_int":     "needs_int_wash",
    "need_taller":      "needs_workshop",
    "conductor":        "driver_name",
    "terminal_origen":  "origin_terminal",
    "terminal_destino": "destination_terminal",
    "observaciones":    "notes",
}

@app.get("/corridas", summary="Lista corridas del día")
def get_corridas(fecha: Optional[str] = Query(default=None, description="YYYY-MM-DD, default = hoy")):
    target = fecha or str(hoy())
    with db() as conn:
        rows = conn.execute(text(
            f"SELECT {CORRIDA_COLUMNS}, tc.name AS tipo_nombre"
            " FROM trips c JOIN bus_types tc ON c.type_id = tc.id"
            " WHERE c.date = :f ORDER BY c.serial_number"
        ), {"f": target}).fetchall()
    return rows_to_list(rows)

@app.get("/corridas/{serie}", summary="Detalle de una corrida")
def get_corrida(serie: int, fecha: Optional[str] = Query(default=None)):
    target = fecha or str(hoy())
    with db() as conn:
        row = conn.execute(text(
            f"SELECT {CORRIDA_COLUMNS}, tc.name AS tipo_nombre"
            " FROM trips c JOIN bus_types tc ON c.type_id = tc.id"
            " WHERE c.date = :f AND c.serial_number = :s"
        ), {"f": target, "s": serie}).fetchone()
    if not row:
        raise HTTPException(404, f"Corrida serie={serie} no encontrada para fecha={target}")
    return row_to_dict(row)

@app.put("/corridas/{serie}", summary="Actualiza corrida desde la UI")
def update_corrida(serie: int, body: CorrridaUpdate):
    target = str(hoy())
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "No hay campos para actualizar")

    with db() as conn:
        existing = conn.execute(text(
            "SELECT id, type_id FROM trips WHERE date=:f AND serial_number=:s"
        ), {"f": target, "s": serie}).fetchone()
        if not existing:
            raise HTTPException(404, f"Corrida serie={serie} no encontrada")

        tipo_id = existing.type_id
        if "tipo_nombre" in updates:
            tipo_row = conn.execute(text(
                "SELECT id FROM bus_types WHERE name=:n"
            ), {"n": updates.pop("tipo_nombre")}).fetchone()
            if not tipo_row:
                raise HTTPException(400, "tipo_nombre no válido")
            tipo_id = tipo_row[0]

        set_clauses = ", ".join(f"{CORRIDA_FIELD_DB[k]}=:{k}" for k in updates)
        params = {**updates, "tipo_id": tipo_id, "f": target, "s": serie, "ts": ahora()}

        conn.execute(text(
            f"UPDATE trips SET {set_clauses}, type_id=:tipo_id,"
            " is_dirty=true, last_modified_by='app', last_modified_at=:ts"
            " WHERE date=:f AND serial_number=:s"
        ), params)

    return {"ok": True, "serie": serie, "fecha": target}

@app.post("/corridas", status_code=201, summary="Registra una corrida nueva (ad-hoc, fuera de PLANEACION)")
def create_corrida(body: CorridaCreate):
    target = str(hoy())
    with db() as conn:
        existing = conn.execute(text(
            "SELECT id FROM trips WHERE date=:f AND serial_number=:s"
        ), {"f": target, "s": body.serie}).fetchone()
        if existing:
            raise HTTPException(409, f"Ya existe una corrida serie={body.serie} para {target}")

        tipo_row = conn.execute(text(
            "SELECT id FROM bus_types WHERE name=:n"
        ), {"n": body.tipo_nombre}).fetchone()
        if not tipo_row:
            raise HTTPException(400, "tipo_nombre no válido")

        conn.execute(text(
            "INSERT INTO trips"
            " (date, serial_number, type_id, scheduled_time, departure_time,"
            "  needs_reception, needs_drainage, needs_diesel, needs_adblue,"
            "  needs_ext_wash, needs_int_wash, needs_workshop,"
            "  driver_name, origin_terminal, destination_terminal, notes,"
            "  is_dirty, last_modified_by, last_modified_at)"
            " VALUES (:f, :s, :tipo_id, :hora_corrida, :hora_salida,"
            "  :need_recepcion, :need_desfogue, :need_diesel, :need_adblue,"
            "  :need_lav_ext, :need_lav_int, :need_taller,"
            "  :conductor, :terminal_origen, :terminal_destino, :observaciones,"
            "  true, 'app', :ts)"
        ), {
            "f": target, "s": body.serie, "tipo_id": tipo_row[0],
            "hora_corrida": body.hora_corrida, "hora_salida": body.hora_salida,
            "need_recepcion": body.need_recepcion, "need_desfogue": body.need_desfogue,
            "need_diesel": body.need_diesel, "need_adblue": body.need_adblue,
            "need_lav_ext": body.need_lav_ext, "need_lav_int": body.need_lav_int,
            "need_taller": body.need_taller,
            "conductor": body.conductor, "terminal_origen": body.terminal_origen,
            "terminal_destino": body.terminal_destino, "observaciones": body.observaciones,
            "ts": ahora(),
        })

    return get_corrida(body.serie, target)


# ── Registros (`/registros`) ──────────────────────────────────────

REGISTRO_COLUMNS = (
    "id, date AS fecha, serial_number AS serie, type_id AS tipo_id, shift AS turno,"
    " is_active AS activo, registration_time AS hora_registro, location_text AS ubicacion_texto,"
    " time_remaining AS tiempo_restante, progress AS avance, sheets_row, is_dirty,"
    " last_modified_by, last_modified_at, sheets_synced_at"
)

# Pydantic (español) -> columna real en "records"
REGISTRO_FIELD_DB = {
    "ubicacion_texto": "location_text",
    "tiempo_restante":  "time_remaining",
    "avance":           "progress",
}

@app.get("/registros", summary="Vista CENTRAL — todos los camiones activos hoy")
def get_registros(fecha: Optional[str] = Query(default=None)):
    target = fecha or str(hoy())
    with db() as conn:
        rows = conn.execute(text(
            f"SELECT {REGISTRO_COLUMNS} FROM records WHERE date = :f AND is_active = true ORDER BY serial_number"
        ), {"f": target}).fetchall()
    return rows_to_list(rows)

@app.get("/registros/{serie}", summary="Registro + checklist de un camión")
def get_registro(serie: int, fecha: Optional[str] = Query(default=None)):
    target = fecha or str(hoy())
    with db() as conn:
        row = conn.execute(text(
            f"SELECT {REGISTRO_COLUMNS} FROM records WHERE date = :f AND serial_number = :s AND is_active = true"
        ), {"f": target, "s": serie}).fetchone()
        if not row:
            raise HTTPException(404, f"Registro serie={serie} no encontrado para {target}")

        checklist = conn.execute(text(
            "SELECT ca.id, ca.record_id AS registro_id, ca.area_id,"
            " ca.is_checked AS completada, ca.quantity AS espacios, a.name AS area_nombre"
            " FROM area_checklists ca JOIN area a ON ca.area_id = a.id"
            " WHERE ca.record_id = :rid ORDER BY a.name"
        ), {"rid": row.id}).fetchall()

    result = row_to_dict(row)
    result["checklist"] = rows_to_list(checklist)
    return result

def _area_actual_camion(conn, serie: int) -> Optional[str]:
    """Nombre display del área donde está el camión ahora mismo (último
    movimiento, sin importar si ya se completó), o None si nunca tuvo uno."""
    row = conn.execute(text(
        "SELECT a.name FROM movements m JOIN area a ON a.id = m.area_id"
        " WHERE m.serial_number=:s ORDER BY m.id DESC LIMIT 1"
    ), {"s": serie}).fetchone()
    return AREA_DB_TO_DISPLAY.get(row.name, row.name) if row else None

@app.put("/registros/{serie}", summary="Actualiza ubicación/avance desde la UI")
def update_registro(serie: int, body: RegistroUpdate, area_operador: Optional[str] = Depends(get_operador_area)):
    target = str(hoy())
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "No hay campos para actualizar")

    with db() as conn:
        existing = conn.execute(text(
            "SELECT id FROM records WHERE date=:f AND serial_number=:s AND is_active=true"
        ), {"f": target, "s": serie}).fetchone()
        if not existing:
            raise HTTPException(404, f"Registro serie={serie} no encontrado")

        if area_operador and _area_actual_camion(conn, serie) != area_operador:
            raise HTTPException(403, f"Este camión no está en tu área ({area_operador}).")

        set_clauses = ", ".join(f"{REGISTRO_FIELD_DB[k]}=:{k}" for k in updates)
        params = {**updates, "f": target, "s": serie, "ts": ahora()}

        conn.execute(text(
            f"UPDATE records SET {set_clauses},"
            " is_dirty=true, last_modified_by='app', last_modified_at=:ts"
            " WHERE date=:f AND serial_number=:s"
        ), params)

    return {"ok": True, "serie": serie, "fecha": target}


# ── Movimientos (`/movimientos`) ──────────────────────────────────

# Pydantic (español) -> columna real en "movements"
MOVIMIENTO_FIELD_DB = {
    "hora_salida":   "exit_time",
    "completado":    "is_completed",
    "duracion_dias": "duration_days",
}

@app.get("/movimientos", summary="Lista movimientos con filtros opcionales")
def get_movimientos(
    area:  Optional[str] = Query(default=None, description="Nombre del área ej: DIESEL"),
    serie: Optional[int] = Query(default=None, description="Número de serie del camión"),
    fecha: Optional[str] = Query(default=None, description="YYYY-MM-DD, default = hoy"),
    area_operador: Optional[str] = Depends(get_operador_area),
):
    target = fecha or str(hoy())
    q = (
        "SELECT m.id, m.record_id AS registro_id, m.area_id, m.serial_number AS serie,"
        " m.date AS fecha, m.entry_time AS hora_entrada, m.exit_time AS hora_salida,"
        " m.is_completed AS completado, m.duration_days AS duracion_dias,"
        " m.sheets_row, m.is_dirty, m.last_modified_by, m.last_modified_at, m.sheets_synced_at,"
        " a.name AS area_nombre"
        " FROM movements m JOIN area a ON m.area_id = a.id"
        " WHERE m.date = :f"
    )
    params = {"f": target}
    if area_operador:
        # el operador solo puede consultar su propia área — AREA_DISPLAY_TO_DB
        # es la traducción real display↔DB que usa el resto de este archivo
        # (AREA_NOMBRE_DB, usado abajo para el filtro `area`, es otro mapeo
        # con claves estilo-Sheet en mayúsculas, no compatible con area_operador).
        q += " AND a.name = :area"
        params["area"] = AREA_DISPLAY_TO_DB.get(area_operador, area_operador)
    elif area:
        q += " AND a.name = :area"
        params["area"] = AREA_NOMBRE_DB.get(area, area)
    if serie:
        q += " AND m.serial_number = :serie"
        params["serie"] = serie
    q += " ORDER BY m.entry_time"

    with db() as conn:
        rows = conn.execute(text(q), params).fetchall()

    # a.name es el nombre real en Postgres (ej. "WORKSHOP"); GET /areas ya
    # traduce esto al nombre estilo-Sheet (ej. "TALLER") que el resto de la
    # API y el frontend esperan — aquí se aplica la misma traducción para
    # que ambos endpoints describan las áreas de forma consistente.
    reverse_area = {v: k for k, v in AREA_NOMBRE_DB.items()}
    result = rows_to_list(rows)
    for r in result:
        r["area_nombre"] = reverse_area.get(r["area_nombre"], r["area_nombre"])
    return result

@app.post("/movimientos", status_code=201, summary="Registra entrada de camión a un área")
def create_movimiento(body: MovimientoCreate, area_operador: Optional[str] = Depends(get_operador_area)):
    with db() as conn:
        db_name = AREA_NOMBRE_DB.get(body.area_nombre, body.area_nombre)
        if area_operador and db_name != AREA_DISPLAY_TO_DB.get(area_operador, area_operador):
            raise HTTPException(403, f"Solo puedes registrar entradas a tu área ({area_operador}).")

        area_row = conn.execute(text(
            "SELECT id FROM area WHERE name = :n"
        ), {"n": db_name}).fetchone()
        if not area_row:
            raise HTTPException(400, f"Área '{body.area_nombre}' no existe. "
                                     f"Consulta GET /areas para ver las disponibles.")
        area_id = area_row[0]

        registro = conn.execute(text(
            "SELECT id FROM records WHERE date=:f AND serial_number=:s AND is_active=true"
        ), {"f": hoy(), "s": body.serie}).fetchone()

        if not registro:
            r = conn.execute(text(
                "INSERT INTO records (date, serial_number, is_active, is_dirty, last_modified_by, last_modified_at)"
                " VALUES (:f, :s, true, true, 'app', NOW()) RETURNING id"
            ), {"f": hoy(), "s": body.serie}).fetchone()
            registro_id = r[0] if r else conn.execute(text(
                "SELECT id FROM records WHERE date=:f AND serial_number=:s"
            ), {"f": hoy(), "s": body.serie}).fetchone()[0]
        else:
            registro_id = registro[0]

        now = ahora()
        hora_entrada = body.hora_entrada or now.strftime("%H:%M:%S")

        result = conn.execute(text(
            "INSERT INTO movements"
            " (record_id, area_id, serial_number, date, entry_time, is_dirty, last_modified_by, last_modified_at)"
            " VALUES (:rid, :aid, :serie, CAST(:ts AS date), :hora_entrada, true, 'app', :ts)"
            " RETURNING id"
        ), {
            "rid": registro_id, "aid": area_id,
            "serie": body.serie, "hora_entrada": hora_entrada, "ts": now,
        }).fetchone()

    return {"ok": True, "id": result[0], "serie": body.serie, "area": body.area_nombre}

def _area_movimiento(conn, mov_id: int) -> Optional[str]:
    row = conn.execute(text(
        "SELECT a.name FROM movements m JOIN area a ON a.id = m.area_id WHERE m.id=:id"
    ), {"id": mov_id}).fetchone()
    return row.name if row else None

@app.put("/movimientos/{mov_id}", summary="Actualiza datos de un movimiento")
def update_movimiento(mov_id: int, body: MovimientoUpdate, area_operador: Optional[str] = Depends(get_operador_area)):
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "No hay campos para actualizar")

    with db() as conn:
        area_db = _area_movimiento(conn, mov_id)
        if area_db is None:
            raise HTTPException(404, f"Movimiento id={mov_id} no encontrado")
        if area_operador and area_db != AREA_DISPLAY_TO_DB.get(area_operador, area_operador):
            raise HTTPException(403, f"Este movimiento no está en tu área ({area_operador}).")

        set_clauses = ", ".join(f"{MOVIMIENTO_FIELD_DB[k]}=:{k}" for k in updates)
        conn.execute(text(
            f"UPDATE movements SET {set_clauses},"
            " is_dirty=true, last_modified_by='app', last_modified_at=:ts"
            " WHERE id=:id"
        ), {**updates, "id": mov_id, "ts": ahora()})

    return {"ok": True, "id": mov_id}

@app.put("/movimientos/{mov_id}/completar", summary="Marca un movimiento como completado")
def completar_movimiento(mov_id: int, area_operador: Optional[str] = Depends(get_operador_area)):
    with db() as conn:
        area_db = _area_movimiento(conn, mov_id)
        if area_db is None:
            raise HTTPException(404, f"Movimiento id={mov_id} no encontrado")
        if area_operador and area_db != AREA_DISPLAY_TO_DB.get(area_operador, area_operador):
            raise HTTPException(403, f"Este movimiento no está en tu área ({area_operador}).")

        now = ahora()
        conn.execute(text(
            "UPDATE movements SET is_completed=true, exit_time=:ts,"
            " is_dirty=true, last_modified_by='app', last_modified_at=:ts"
            " WHERE id=:id"
        ), {"id": mov_id, "ts": now})

    return {"ok": True, "id": mov_id, "completado": True}


# ── Lookups, Tiempos y KPIs ────────────────────────────────────────

@app.get("/areas", summary="Lista de áreas de servicio")
def get_areas():
    reverse_area = {v: k for k, v in AREA_NOMBRE_DB.items()}
    with db() as conn:
        rows = conn.execute(text("SELECT id, name, capacity FROM area ORDER BY name")).fetchall()
    return [
        {"id": r.id, "nombre": reverse_area.get(r.name, r.name), "capacidad": r.capacity}
        for r in rows
    ]

@app.post("/areas", status_code=201, summary="Crea una nueva área de servicio (admin)")
def create_area(body: AreaCreate, _user: dict = Depends(require_role("Administrador"))):
    try:
        with db() as conn:
            row = conn.execute(text(
                "INSERT INTO area (name, capacity) VALUES (:n, :c) RETURNING id"
            ), {"n": body.nombre, "c": body.capacidad}).fetchone()
        return {"id": row[0], "nombre": body.nombre, "capacidad": body.capacidad}
    except IntegrityError:
        raise HTTPException(409, f"El área '{body.nombre}' ya existe")

@app.put("/areas/{area_id}", summary="Actualiza capacidad de un área (admin)")
def update_area(area_id: int, body: AreaUpdate, _user: dict = Depends(require_role("Administrador"))):
    with db() as conn:
        row = conn.execute(text(
            "UPDATE area SET capacity=:c WHERE id=:id RETURNING id, name, capacity"
        ), {"c": body.capacidad, "id": area_id}).fetchone()
        if not row:
            raise HTTPException(404, f"Área id={area_id} no encontrada")
    return {"id": row.id, "nombre": row.name, "capacidad": row.capacity}

@app.delete("/areas/{area_id}", summary="Elimina un área de servicio (admin)")
def delete_area(area_id: int, _user: dict = Depends(require_role("Administrador"))):
    with db() as conn:
        if not conn.execute(text(
            "SELECT id FROM area WHERE id = :id"
        ), {"id": area_id}).fetchone():
            raise HTTPException(404, f"Área id={area_id} no encontrada")

        en_uso = conn.execute(text(
            "SELECT 1 FROM movements WHERE area_id = :id"
            " UNION ALL SELECT 1 FROM area_checklists WHERE area_id = :id LIMIT 1"
        ), {"id": area_id}).fetchone()
        if en_uso:
            raise HTTPException(409, "El área tiene movimientos o checklists asociados, no se puede eliminar")

        conn.execute(text("DELETE FROM area WHERE id = :id"), {"id": area_id})

    return {"ok": True, "id": area_id}


# ── Camiones (`/camiones`) — vista unificada para testing/full-integration ──

@app.get("/camiones", summary="Lista camiones activos hoy con área actual")
def get_camiones(
    fecha: Optional[str] = Query(default=None),
    area_operador: Optional[str] = Depends(get_operador_area),
):
    target = fecha or str(hoy())
    with db() as conn:
        rows = conn.execute(text("""
            SELECT r.id, r.serial_number, bt.name AS tipo_nombre,
                   (SELECT a.name FROM movements m
                    JOIN area a ON a.id = m.area_id
                    WHERE m.serial_number = r.serial_number
                    ORDER BY m.id DESC LIMIT 1) AS area_db,
                   t.driver_name AS conductor,
                   t.origin_terminal AS origen,
                   t.destination_terminal AS destino,
                   t.notes AS observaciones,
                   t.needs_drainage, t.needs_diesel, t.needs_adblue,
                   t.needs_workshop, t.needs_int_wash, t.needs_ext_wash
            FROM records r
            LEFT JOIN trips t ON t.serial_number = r.serial_number AND t.date = r.date
            LEFT JOIN bus_types bt ON bt.id = t.type_id
            WHERE r.date = :f AND r.is_active = true
            ORDER BY r.serial_number
        """), {"f": target}).fetchall()

    resultado = [
        {
            "id": str(r.id),
            "codigo": str(r.serial_number),
            "tipo": r.tipo_nombre or "Desconocido",
            "area": AREA_DB_TO_DISPLAY.get(r.area_db or "", r.area_db or "Desfogue"),
            "conductor": r.conductor or "",
            "origen": r.origen or "",
            "destino": r.destino or "",
            "observaciones": r.observaciones or "",
            "ruta": calcular_ruta(r),
        }
        for r in rows
    ]
    if area_operador:
        resultado = [c for c in resultado if c["area"] == area_operador]
    return resultado

@app.put("/camiones/{camion_id}", summary="Mueve camión a otra área o lo saca del patio")
def update_camion(camion_id: int, body: CamionUpdate):
    target = str(hoy())
    with db() as conn:
        record = conn.execute(text(
            "SELECT id, serial_number FROM records WHERE id=:id AND date=:f AND is_active=true"
        ), {"id": camion_id, "f": target}).fetchone()
        if not record:
            raise HTTPException(404, f"Camión id={camion_id} no encontrado para hoy")

        if body.area == "Fuera" or body.finalizado:
            conn.execute(text(
                "UPDATE records SET is_active=false, is_dirty=true,"
                " last_modified_by='app', last_modified_at=:ts WHERE id=:id"
            ), {"id": camion_id, "ts": ahora()})

        elif body.area:
            if body.area == "Descanso":
                # área virtual de espera — sin movimiento en DB
                return {"ok": True, "id": camion_id}
            db_name = AREA_DISPLAY_TO_DB.get(body.area)
            if not db_name:
                raise HTTPException(400, f"Área desconocida: '{body.area}'")
            area_row = conn.execute(text(
                "SELECT id FROM area WHERE name=:n"
            ), {"n": db_name}).fetchone()
            if not area_row:
                raise HTTPException(404, f"Área '{body.area}' no encontrada en la DB")

            now = ahora()
            conn.execute(text(
                "INSERT INTO movements"
                " (record_id, area_id, serial_number, date, entry_time, is_dirty, last_modified_by, last_modified_at)"
                " VALUES (:rid, :aid, :s, :d, :t, true, 'app', :ts)"
            ), {"rid": record.id, "aid": area_row.id, "s": record.serial_number,
                "d": now.date(), "t": now.time(), "ts": now})

            conn.execute(text(
                "UPDATE records SET is_dirty=true, last_modified_by='app',"
                " last_modified_at=:ts WHERE id=:id"
            ), {"id": camion_id, "ts": ahora()})

    return {"ok": True, "id": camion_id}

@app.put("/camiones/{camion_id}/reubicacion", summary="Reubicación forzada (admin)")
def reubicar_camion(camion_id: int, body: CamionUpdate):
    return update_camion(camion_id, body)

@app.delete("/camiones/{camion_id}", summary="Elimina camión del patio activo")
def delete_camion(camion_id: int):
    target = str(hoy())
    with db() as conn:
        record = conn.execute(text(
            "SELECT id FROM records WHERE id=:id AND date=:f AND is_active=true"
        ), {"id": camion_id, "f": target}).fetchone()
        if not record:
            raise HTTPException(404, f"Camión id={camion_id} no encontrado")

        conn.execute(text(
            "UPDATE records SET is_active=false, is_dirty=true,"
            " last_modified_by='app', last_modified_at=:ts WHERE id=:id"
        ), {"id": camion_id, "ts": ahora()})

    return {"ok": True, "id": camion_id}


@app.post("/camiones/{serie}/avanzar", summary="Avanza el camión al siguiente paso de su ruta (swipe/NFC)")
def avanzar_camion(serie: int, area_operador: Optional[str] = Depends(get_operador_area)):
    # Unidades de la maqueta (CHECKIN_UNIDADES) fuera del patio: la primera
    # estación de su ruta les da entrada (alta del día o nuevo ciclo).
    entrada = checkin.entrada_demo(db, serie, area_operador, AREA_DISPLAY_TO_DB)
    if entrada:
        return entrada
    target = str(hoy())
    with db() as conn:
        # FOR UPDATE serializa avances concurrentes del mismo camión (doble
        # tap, red lenta, o el propio lector NFC reportando el tag varias
        # veces): la segunda transacción espera a que la primera confirme y
        # relee el estado ya actualizado, en vez de duplicar el movimiento.
        record = conn.execute(text(
            "SELECT id FROM records WHERE serial_number=:s AND date=:f AND is_active=true FOR UPDATE"
        ), {"s": serie, "f": target}).fetchone()
        if not record:
            raise HTTPException(404, f"Camión serie={serie} no encontrado para hoy")

        trip = conn.execute(text(
            "SELECT needs_drainage, needs_diesel, needs_adblue,"
            " needs_workshop, needs_int_wash, needs_ext_wash"
            " FROM trips WHERE serial_number=:s AND date=:f"
        ), {"s": serie, "f": target}).fetchone()

        ultimo_mov = conn.execute(text(
            "SELECT m.id, a.name AS area_db FROM movements m"
            " JOIN area a ON a.id = m.area_id"
            " WHERE m.serial_number=:s ORDER BY m.id DESC LIMIT 1"
        ), {"s": serie}).fetchone()
        area_actual = AREA_DB_TO_DISPLAY.get(ultimo_mov.area_db, ultimo_mov.area_db) if ultimo_mov else None

        if area_operador and area_actual != area_operador:
            raise HTTPException(403, f"Este camión no está en tu área ({area_operador}).")

        ruta = calcular_ruta(trip)
        destino = siguiente_area(area_actual, ruta)

        now = ahora()
        if ultimo_mov:
            conn.execute(text(
                "UPDATE movements SET is_completed=true, exit_time=:ts,"
                " is_dirty=true, last_modified_by='app', last_modified_at=:ts"
                " WHERE id=:id"
            ), {"id": ultimo_mov.id, "ts": now})

        if destino == "Salida":
            conn.execute(text(
                "UPDATE records SET is_active=false, is_dirty=true,"
                " last_modified_by='app', last_modified_at=:ts WHERE id=:id"
            ), {"id": record.id, "ts": now})
        else:
            db_name = AREA_DISPLAY_TO_DB.get(destino)
            area_row = conn.execute(text(
                "SELECT id FROM area WHERE name=:n"
            ), {"n": db_name}).fetchone()
            if not area_row:
                raise HTTPException(404, f"Área '{destino}' no encontrada en la DB")
            conn.execute(text(
                "INSERT INTO movements (record_id, area_id, serial_number, date, entry_time)"
                " VALUES (:rid, :aid, :s, :d, :t)"
            ), {"rid": record.id, "aid": area_row.id, "s": serie, "d": now.date(), "t": now.time()})
            conn.execute(text(
                "UPDATE records SET is_dirty=true, last_modified_by='app',"
                " last_modified_at=:ts WHERE id=:id"
            ), {"id": record.id, "ts": now})

    return {"ok": True, "serie": serie, "area_anterior": area_actual, "area_nueva": destino}


# ── NFC (`/nfc`) ───────────────────────────────────────────────────

class NfcTagCreate(BaseModel):
    tag_uid: str
    serial_number: int

class NfcScan(BaseModel):
    tag_uid: str

@app.post("/nfc/tags", status_code=201, summary="Asocia un tag NFC a un camión")
def registrar_nfc_tag(body: NfcTagCreate, user: dict = Depends(require_role("Administrador", "Supervisor", "Operador"))):
    # El Operador también puede asociar: es quien recibe la unidad y escanea
    # el tag en el flujo de registro de llegada por NFC.
    with db() as conn:
        conn.execute(text("""
            INSERT INTO nfc_tags (tag_uid, serial_number, assigned_by)
            VALUES (:uid, :s, :by)
            ON CONFLICT (tag_uid) DO UPDATE SET
                serial_number=EXCLUDED.serial_number, assigned_at=now(), assigned_by=EXCLUDED.assigned_by
        """), {"uid": body.tag_uid, "s": body.serial_number, "by": user.get("username")})
    return {"ok": True, "tag_uid": body.tag_uid, "serial_number": body.serial_number}

@app.post("/nfc/scan", summary="Lectura de tag NFC — avanza el camión asociado")
def escanear_nfc_tag(body: NfcScan, area_operador: Optional[str] = Depends(get_operador_area)):
    with db() as conn:
        tag = conn.execute(text(
            "SELECT serial_number FROM nfc_tags WHERE tag_uid=:uid"
        ), {"uid": body.tag_uid}).fetchone()
    if not tag:
        raise HTTPException(404, f"Tag '{body.tag_uid}' no está registrado a ningún camión.")
    return avanzar_camion(tag.serial_number, area_operador)


# ── Check-in sin login por NFC/QR (`/checkin`) — ver checkin.py ──

def _area_sesion_opcional(creds: HTTPAuthorizationCredentials = Depends(_bearer)) -> Optional[str]:
    """Sin JWT → None (celular sin app). Con JWT válido → misma regla de área
    que el resto de la API. JWT inválido/vencido → 401."""
    if not creds:
        return None
    return get_operador_area(get_current_user(creds))

app.include_router(checkin.crear_router(db, avanzar_camion, _area_sesion_opcional))


# ── Historial (`/historial`) ──────────────────────────────────────

@app.get("/historial", summary="Historial de movimientos del día")
def get_historial(
    unidad:  Optional[str] = Query(default=None),
    fecha:   Optional[str] = Query(default=None),
):
    target = fecha or str(hoy())
    q = (
        "SELECT m.id, m.serial_number AS serie, a.name AS area_db, m.entry_time, m.date"
        " FROM movements m JOIN area a ON a.id = m.area_id"
        " WHERE m.date = :f"
    )
    params: dict = {"f": target}
    if unidad:
        q += " AND m.serial_number::text = :u"
        params["u"] = unidad
    q += " ORDER BY m.id DESC LIMIT 200"

    with db() as conn:
        rows = conn.execute(text(q), params).fetchall()

    result = []
    for r in rows:
        area_display = AREA_DB_TO_DISPLAY.get(r.area_db, r.area_db)
        t = r.entry_time  # puede ser TIME o TIMESTAMP
        d = r.date        # DATE
        result.append({
            "id": r.id,
            "tipo": "movimiento",
            "unidad": str(r.serie),
            "fecha": d.strftime("%d/%m/%Y") if d else "",
            "hora": t.strftime("%H:%M:%S") if t else "",
            "mensaje": f"La unidad {r.serie} entró a {area_display}",
        })
    return result

@app.post("/historial", status_code=201, summary="Registra un evento en el historial")
def log_historial(body: HistorialCreate):
    # El frontend mantiene el estado local; este endpoint es el punto de entrada
    # para que eventos de alerta/salida queden registrados en el futuro.
    return {"ok": True, "id": int(ahora().timestamp() * 1000)}


@app.get("/tipos-camion", summary="Lista de tipos de camión")
def get_tipos():
    with db() as conn:
        rows = conn.execute(text("SELECT id, name AS nombre FROM bus_types ORDER BY name")).fetchall()
    return rows_to_list(rows)

@app.get("/tiempos", summary="Tiempos de servicio — Sheet TIEMPOS")
def get_tiempos():
    with db() as conn:
        rows = conn.execute(text(
            "SELECT id, serial_number AS serie, entry_time AS hora_entrada,"
            " is_completed AS completado, exit_time_num AS hora_salida_num,"
            " entry_time_num AS hora_entrada_num, duration_days AS duracion_dias"
            " FROM times ORDER BY entry_time"
        )).fetchall()
    return rows_to_list(rows)

TIEMPOS_FIELD_DB = {
    "hora_entrada":     "entry_time",
    "hora_entrada_num": "entry_time_num",
    "hora_salida_num":  "exit_time_num",
    "completado":       "is_completed",
}

@app.put("/tiempos/{serie}", summary="Actualiza tiempos de servicio de un camión")
def update_tiempos(serie: int, body: TiemposUpdate):
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "No hay campos para actualizar")

    with db() as conn:
        existing = conn.execute(text(
            "SELECT id, entry_time_num, exit_time_num FROM times WHERE serial_number = :s"
        ), {"s": serie}).fetchone()

        db_fields = {TIEMPOS_FIELD_DB[k]: v for k, v in updates.items()}

        en = updates.get("hora_entrada_num", existing.entry_time_num if existing else None)
        ex = updates.get("hora_salida_num",  existing.exit_time_num  if existing else None)
        if en and ex:
            db_fields["duration_days"] = ex - en

        if existing:
            set_clauses = ", ".join(f"{k}=:{k}" for k in db_fields)
            conn.execute(text(
                f"UPDATE times SET {set_clauses},"
                " is_dirty=true, last_modified_by='app', last_modified_at=:ts"
                " WHERE serial_number=:s"
            ), {**db_fields, "s": serie, "ts": ahora()})
        else:
            campos    = ", ".join(["serial_number"] + list(db_fields.keys()))
            vals_sql  = ", ".join([":serie"]         + [f":{k}" for k in db_fields.keys()])
            conn.execute(text(
                f"INSERT INTO times ({campos}, is_dirty, last_modified_by, last_modified_at)"
                f" VALUES ({vals_sql}, true, 'app', :ts)"
            ), {**db_fields, "serie": serie, "ts": ahora()})

    return {"ok": True, "serie": serie}


@app.get("/kpis", summary="Último snapshot de KPIs")
def get_kpis():
    with db() as conn:
        row = conn.execute(text(
            "SELECT id, captured_at,"
            " total_buses AS total_camiones, buses_needing_workshop AS camiones_necesitan_taller,"
            " released_buses AS camiones_liberados, serviced_buses AS camiones_atendidos,"
            " buses_in_bays AS camiones_en_andenes, foreign_buses AS camiones_foraneos,"
            " buses_needing_wash AS camiones_necesitan_lavado,"
            " priority_units_completed AS unidades_prioritarias_cumplidas,"
            " mechanics_count AS num_mecanicos, total_bay_capacity AS capacidad_total_andenes,"
            " pct_needing_workshop AS pct_necesitan_taller, pct_released AS pct_liberados,"
            " workload_per_mechanic AS carga_por_mecanico, bay_utilization AS utilizacion_andenes,"
            " foreign_bus_flow AS flujo_foraneos, pct_needing_wash AS pct_necesitan_lavado,"
            " priority_compliance AS cumplimiento_prioridad"
            " FROM kpis__snapshot ORDER BY id DESC LIMIT 1"
        )).fetchone()
    if not row:
        raise HTTPException(404, "No hay snapshots de KPIs todavía")
    return row_to_dict(row)


# ── Cierre de turno (`/turno/archivar`) ───────────────────────────
# Igual a archivar_turno() en db_client.py pero expuesto como REST.

@app.post("/turno/archivar", summary="Cierra y archiva un turno")
def archivar_turno(body: ArchivarTurnoRequest):
    with db() as conn:
        registros = conn.execute(text(
            "SELECT row_to_json(r) FROM records r WHERE date=:f AND shift=:t"
        ), {"f": hoy(), "t": body.turno}).fetchall()

        movimientos = conn.execute(text(
            "SELECT row_to_json(m) FROM movements m"
            " WHERE m.date=:f"
            " AND m.record_id IN (SELECT id FROM records WHERE date=:f AND shift=:t)"
        ), {"f": hoy(), "t": body.turno}).fetchall()

        conn.execute(text(
            "INSERT INTO shift_closures (date, shift, closed_by, records_snapshot, movements_snapshot)"
            " VALUES (:f, :t, :u, CAST(:sr AS jsonb), CAST(:sm AS jsonb))"
        ), {
            "f": hoy(),
            "t": body.turno,
            "u": body.usuario_id,
            "sr": json.dumps([r[0] for r in registros]),
            "sm": json.dumps([m[0] for m in movimientos]),
        })

        conn.execute(text(
            "UPDATE records SET is_active=false WHERE date=:f AND shift=:t"
        ), {"f": hoy(), "t": body.turno})

    return {
        "ok": True,
        "turno": body.turno,
        "registros_archivados": len(registros),
        "movimientos_archivados": len(movimientos),
    }


# ── Login y usuarios (`/login`, `/usuarios`, `/roles`) ─────────────
# users/roles son esquema del equipo Diseño/Formularios (ver "TABLAS DE
# OTRO DOMINIO" en schema.sql). Desde 2026-06-25 el alta de usuarios
# (POST /usuarios) también la maneja esta API — decisión explícita del
# equipo de Excel para no bloquear Configuración Avanzada, avisada a
# Diseño/Formularios para que no dupliquen el flujo.

@app.get("/roles", summary="Lista de roles de usuario")
def get_roles():
    with db() as conn:
        rows = conn.execute(text("SELECT id, name FROM roles ORDER BY id")).fetchall()
    return rows_to_list(rows)

@app.get("/usuarios", summary="Lista usuarios activos")
def get_usuarios():
    with db() as conn:
        rows = conn.execute(text(
            "SELECT u.id, u.username, u.first_name, u.last_name, u.role_id, r.name AS rol,"
            " u.assigned_area_id, aa.name AS area_asignada_db"
            " FROM users u JOIN roles r ON u.role_id = r.id"
            " LEFT JOIN area aa ON aa.id = u.assigned_area_id"
            " WHERE u.is_active = true ORDER BY u.id"
        )).fetchall()
    return [
        {
            "id": r.id,
            "id_empleado": r.username,
            "nombre": f"{r.first_name} {r.last_name}".strip(),
            "rol": r.rol,
            "role_id": r.role_id,
            "assigned_area_id": r.assigned_area_id,
            "areaAsignada": AREA_DB_TO_DISPLAY.get(r.area_asignada_db or "", r.area_asignada_db),
        }
        for r in rows
    ]

@app.put("/usuarios/{usuario_id}", summary="Actualiza nombre, rol o contraseña de un usuario")
def update_usuario(usuario_id: int, body: UsuarioUpdate):
    sets, params = [], {"id": usuario_id}
    with db() as conn:
        if not conn.execute(text(
            "SELECT 1 FROM users WHERE id = :id AND is_active = true"
        ), {"id": usuario_id}).fetchone():
            raise HTTPException(404, "Usuario no encontrado")

        if body.rol is not None:
            rol_row = conn.execute(text("SELECT id FROM roles WHERE name = :n"), {"n": body.rol}).fetchone()
            if not rol_row:
                raise HTTPException(400, f"Rol '{body.rol}' no válido")
            sets.append("role_id = :role_id"); params["role_id"] = rol_row[0]

        if body.first_name is not None:
            sets.append("first_name = :first_name"); params["first_name"] = body.first_name
        if body.last_name is not None:
            sets.append("last_name = :last_name"); params["last_name"] = body.last_name
        if body.password and body.password != "***":
            sets.append("password_hash = :ph")
            params["ph"] = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
        if body.assigned_area_id is not None:
            if not conn.execute(text("SELECT 1 FROM area WHERE id = :a"), {"a": body.assigned_area_id}).fetchone():
                raise HTTPException(400, f"Área id={body.assigned_area_id} no existe")
            sets.append("assigned_area_id = :area_id"); params["area_id"] = body.assigned_area_id

        if sets:
            conn.execute(text(f"UPDATE users SET {', '.join(sets)} WHERE id = :id"), params)
    return {"ok": True}

@app.delete("/usuarios/{usuario_id}", summary="Desactiva un usuario (soft delete)")
def delete_usuario(usuario_id: int):
    with db() as conn:
        result = conn.execute(text(
            "UPDATE users SET is_active = false WHERE id = :id AND is_active = true"
        ), {"id": usuario_id})
        if result.rowcount == 0:
            raise HTTPException(404, "Usuario no encontrado")
    return {"ok": True}

@app.post("/usuarios", status_code=201, summary="Crea un usuario (operador/supervisor/admin)")
def create_usuario(body: UsuarioCreate, _user: dict = Depends(require_role("Administrador"))):
    with db() as conn:
        existing = conn.execute(text(
            "SELECT id FROM users WHERE username = :u"
        ), {"u": body.username}).fetchone()
        if existing:
            raise HTTPException(409, f"El usuario '{body.username}' ya existe")

        rol_row = conn.execute(text(
            "SELECT id FROM roles WHERE name = :n"
        ), {"n": body.rol}).fetchone()
        if not rol_row:
            raise HTTPException(400, f"Rol '{body.rol}' no válido. Consulta GET /roles.")

        password_hash = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()

        row = conn.execute(text(
            "INSERT INTO users"
            " (role_id, username, password_hash, first_name, last_name, shift_start_time, shift_end_time)"
            " VALUES (:role_id, :username, :password_hash, :first_name, :last_name, :shift_start_time, :shift_end_time)"
            " RETURNING id"
        ), {
            "role_id": rol_row[0], "username": body.username, "password_hash": password_hash,
            "first_name": body.first_name, "last_name": body.last_name,
            "shift_start_time": body.shift_start_time, "shift_end_time": body.shift_end_time,
        }).fetchone()

    return {
        "id": row[0],
        "username": body.username,
        "nombre": f"{body.first_name} {body.last_name}".strip(),
        "rol": body.rol,
    }

@app.post("/login", summary="Verifica credenciales y devuelve JWT")
def login(body: LoginRequest):
    with db() as conn:
        row = conn.execute(text(
            "SELECT u.id, u.username, u.first_name, u.last_name,"
            " u.password_hash, u.is_active, r.name AS rol, aa.name AS area_asignada_db"
            " FROM users u JOIN roles r ON u.role_id = r.id"
            " LEFT JOIN area aa ON aa.id = u.assigned_area_id"
            " WHERE u.username = :username"
        ), {"username": body.username}).fetchone()

    credenciales_invalidas = HTTPException(401, "Usuario o contraseña incorrectos")
    if not row or not row.is_active or not row.password_hash:
        raise credenciales_invalidas
    if not bcrypt.checkpw(body.password.encode(), row.password_hash.encode()):
        raise credenciales_invalidas

    rol = ROLE_MAP.get(row.rol, row.rol)
    payload = {"sub": str(row.id), "username": row.username, "rol": rol}
    token = _make_token(payload)

    return {
        "id": row.id,
        "username": row.username,
        "nombre": f"{row.first_name} {row.last_name}".strip(),
        "areaAsignada": AREA_DB_TO_DISPLAY.get(row.area_asignada_db or "", row.area_asignada_db),
        "rol": rol,
        "token": token,
    }

@app.get("/me", summary="Devuelve el usuario autenticado")
def me(user: dict = Depends(get_current_user)):
    return user


# ── Analíticas ─────────────────────────────────────────────

@app.get("/analiticas")
def get_analiticas(
    desde: Optional[date] = Query(None), hasta: Optional[date] = Query(None),
    _user: dict = Depends(require_role("Administrador", "Supervisor")),
):
    """Mantenimiento, comparativa día/noche y retraso; por defecto, últimos 30 días."""
    hasta = hasta or hoy()
    desde = desde or hasta - timedelta(days=30)
    if desde > hasta:
        raise HTTPException(400, "'desde' no puede ser posterior a 'hasta'")
    with db() as conn:
        return analiticas.calcular(conn, desde, hasta, lambda n: AREA_DB_TO_DISPLAY.get(n, n))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
