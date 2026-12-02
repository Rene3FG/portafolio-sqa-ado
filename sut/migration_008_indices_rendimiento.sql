-- 008 · Índices de rendimiento para el tablero del patio (GET /camiones) y consultas por día.
--
-- Diagnóstico (EXPLAIN ANALYZE, 500 unidades activas, 64,286 movimientos; ver
-- tests-performance/explain_before.txt y explain_after.txt del portafolio SQA):
--
-- 1) GET /camiones (api.get_camiones), GET/PUT /registros (_area_actual_camion) y
--    POST /camiones/{serie}/avanzar buscan el ÚLTIMO movimiento de cada camión:
--        ... FROM movements m WHERE m.serial_number = :s ORDER BY m.id DESC LIMIT 1
--    Sin índice por serial_number, Postgres recorre movements_pkey hacia atrás y descarta
--    las filas de otros camiones (≈390 filas por camión, 500 veces por petición). Con un
--    índice compuesto (serial_number, id DESC) cada búsqueda es una sola lectura de índice.
CREATE INDEX IF NOT EXISTS idx_movements_serial_id_desc
    ON movements (serial_number, id DESC);

-- 2) GET /movimientos, GET /historial y POST /turno/archivar filtran movements por día
--    (WHERE m.date = :f) y hacían Seq Scan de toda la tabla.
CREATE INDEX IF NOT EXISTS idx_movements_date
    ON movements (date);

-- No se agregan records(date, is_active) ni trips(serial_number, date): las restricciones
-- UNIQUE (date, serial_number) de ambas tablas ya crean índices que el planificador usa
-- (records_date_serial_number_key, trips_date_serial_number_key).
--
-- En producción (Supabase) aplicar fuera de transacción con CREATE INDEX CONCURRENTLY
-- para no bloquear escrituras de la sincronización con Sheets.

ANALYZE movements;
