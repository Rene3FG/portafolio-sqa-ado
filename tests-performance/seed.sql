-- Datos de carga para las pruebas de rendimiento (idempotente: borra y regenera).
-- Uso: psql -U postgres -d sca -v ON_ERROR_STOP=1 -f seed.sql
--
-- Volúmenes (ver analisis_rendimiento.md §1):
--   * 500 unidades de historial (series 1001–1500) durante 60 días: ~70 % presentes cada día
--     → ~21,000 registros, ~21,000 corridas y 3 movimientos por registro (~63,000 movimientos).
--   * HOY: 400 unidades activas de solo lectura (1001–1400) con corrida y 1–4 movimientos cada una,
--     + 100 unidades "de ciclo" (5001–5100, CHECKIN_UNIDADES) que la prueba avanza con
--     POST /camiones/{serie}/avanzar; al pasar por Salida reingresan (checkin.entrada_demo),
--     así el patio mantiene ~500 unidades activas durante toda la corrida.
--   * Usuarios admin y op_* con contraseña demo2026 (hash bcrypt), catálogos de la demo.
-- "Hoy" con el mismo reloj que la API (tiempo.hoy(): America/Mexico_City), no (:'hoy'::date) (UTC en Docker).
SELECT (now() AT TIME ZONE 'America/Mexico_City')::date AS hoy \gset
SELECT setseed(0.2026);

TRUNCATE movements, workshop_details, area_checklists, records, trips, times, nfc_tags,
         shift_closures, kpis__snapshot RESTART IDENTITY CASCADE;

INSERT INTO area (id, name, capacity) VALUES
  (1,'DIESEL',3),(2,'ADDBLUE',2),(3,'WORKSHOP',2),(4,'DRAINAGE',4),(5,'EXTERIOR WASH',4),(6,'INTERIOR WASH',3)
ON CONFLICT (id) DO NOTHING;
INSERT INTO bus_types (id, name) VALUES (1,'AU'),(2,'SUR'),(3,'TXO'),(5,'ADO'),(7,'OCC'),(8,'LUJO')
ON CONFLICT (id) DO NOTHING;
INSERT INTO roles (id, name) VALUES (1,'Administrator'),(2,'Supervisor'),(3,'Operator')
ON CONFLICT (id) DO NOTHING;
SELECT setval(pg_get_serial_sequence('area','id'), (SELECT MAX(id) FROM area));
SELECT setval(pg_get_serial_sequence('bus_types','id'), (SELECT MAX(id) FROM bus_types));
SELECT setval(pg_get_serial_sequence('roles','id'), (SELECT MAX(id) FROM roles));

INSERT INTO users (username, role_id, password_hash, first_name, last_name, assigned_area_id) VALUES
  ('admin', 1, '$2b$12$6J3k6T.KGMCzR0HIb4rl6uHDMaRKCtrh.KIXHN.PlHj9zHpKnpksC', 'Admin', 'Carga', NULL),
  ('op_desfogue', 3, '$2b$12$6J3k6T.KGMCzR0HIb4rl6uHDMaRKCtrh.KIXHN.PlHj9zHpKnpksC', 'Operador', 'Desfogue', 4),
  ('op_diesel', 3, '$2b$12$6J3k6T.KGMCzR0HIb4rl6uHDMaRKCtrh.KIXHN.PlHj9zHpKnpksC', 'Operador', 'Diesel', 1)
ON CONFLICT (username) DO UPDATE SET password_hash = EXCLUDED.password_hash, is_active = true;

-- ── Historial: 60 días hacia atrás ─────────────────────────────────────────
CREATE TEMP TABLE hist AS
SELECT ((:'hoy'::date) - d) AS fecha, s AS serie
FROM generate_series(1, 60) d, generate_series(1001, 1500) s
WHERE random() < 0.70;

INSERT INTO trips (date, serial_number, type_id, scheduled_time, departure_time,
                   needs_drainage, needs_diesel, needs_adblue, needs_workshop, needs_int_wash, needs_ext_wash,
                   driver_name, origin_terminal, destination_terminal, last_modified_by)
SELECT fecha, serie, (ARRAY[1,2,3,5,7,8])[1 + (serie % 6)], '06:00', '08:00',
       1, (random() < .8)::int, (random() < .6)::int, (random() < .2)::int, (random() < .5)::int, (random() < .5)::int,
       'Conductor ' || serie, 'Oaxaca', 'CDMX', 'sheets'
FROM hist;

INSERT INTO records (date, serial_number, type_id, shift, is_active, registration_time, progress, last_modified_by)
SELECT fecha, serie, 5, 1 + (serie % 3), false, fecha + time '05:30', 100, 'sheets' FROM hist;

-- 3 movimientos por registro histórico, insertados día por día (ids crecientes en el tiempo, como en producción)
INSERT INTO movements (record_id, area_id, serial_number, date, entry_time, exit_time, is_completed, duration_days,
                       last_modified_by)
SELECT r.id, a.area_id, r.serial_number, r.date, time '06:00' + a.k * interval '40 min',
       r.date + time '06:30' + a.k * interval '40 min', true, 0.0208, 'sheets'
FROM records r
CROSS JOIN LATERAL (VALUES (0, 4), (1, 1), (2, 1 + (r.serial_number % 6))) AS a(k, area_id)
ORDER BY r.date, r.serial_number, a.k;

-- ── HOY: 400 unidades activas de lectura ───────────────────────────────────
INSERT INTO trips (date, serial_number, type_id, scheduled_time, departure_time,
                   needs_drainage, needs_diesel, needs_adblue, needs_workshop, needs_int_wash, needs_ext_wash,
                   driver_name, origin_terminal, destination_terminal, notes, last_modified_by)
SELECT (:'hoy'::date), s, (ARRAY[1,2,3,5,7,8])[1 + (s % 6)], '06:00', '08:00',
       1, 1, (s % 2), (s % 5 = 0)::int, (s % 3 = 0)::int, 1,
       'Conductor ' || s, 'Oaxaca', (ARRAY['CDMX','Puebla','Veracruz','Tuxtepec'])[1 + (s % 4)], 'carga', 'sheets'
FROM generate_series(1001, 1400) s;

INSERT INTO records (date, serial_number, type_id, shift, is_active, registration_time, progress, last_modified_by)
SELECT (:'hoy'::date), s, 5, 1 + (s % 3), true, (:'hoy'::date) + time '05:30', 0, 'sheets'
FROM generate_series(1001, 1400) s;

INSERT INTO movements (record_id, area_id, serial_number, date, entry_time, is_completed, last_modified_by)
SELECT r.id, (ARRAY[4,1,2,3,6,5])[k], r.serial_number, (:'hoy'::date), time '06:00' + k * interval '30 min',
       k < 1 + (r.serial_number % 4), 'sheets'
FROM records r CROSS JOIN LATERAL generate_series(1, 1 + (r.serial_number % 4)) k
WHERE r.date = (:'hoy'::date)
ORDER BY k, r.serial_number;

-- ── HOY: 100 unidades de ciclo (avanzar) con la ruta corta de la demo ──────
INSERT INTO trips (date, serial_number, type_id, scheduled_time, departure_time,
                   needs_drainage, needs_diesel, needs_adblue, needs_workshop, needs_int_wash, needs_ext_wash,
                   driver_name, origin_terminal, destination_terminal, notes, last_modified_by)
SELECT (:'hoy'::date), s, 5, '08:00', '09:00', 1, 1, 1, 0, 0, 0, 'Conductor ' || s, 'Oaxaca', 'CDMX', 'DEMO NFC', 'app'
FROM generate_series(5001, 5100) s;
INSERT INTO records (date, serial_number, type_id, is_active, registration_time, last_modified_by)
SELECT (:'hoy'::date), s, 5, true, now(), 'app' FROM generate_series(5001, 5100) s;
INSERT INTO movements (record_id, area_id, serial_number, date, entry_time, last_modified_by)
SELECT r.id, 4, r.serial_number, (:'hoy'::date), time '08:00', 'app'
FROM records r WHERE r.date = (:'hoy'::date) AND r.serial_number BETWEEN 5001 AND 5100;

ANALYZE;

SELECT 'records' AS tabla, count(*) AS filas FROM records
UNION ALL SELECT 'records activos hoy', count(*) FROM records WHERE date = (:'hoy'::date) AND is_active
UNION ALL SELECT 'trips', count(*) FROM trips
UNION ALL SELECT 'movements', count(*) FROM movements;
