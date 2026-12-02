-- Consulta de api.get_camiones tal como está en la rama Excel (subconsulta correlacionada).
SELECT (now() AT TIME ZONE 'America/Mexico_City')::date AS hoy \gset
EXPLAIN (ANALYZE, BUFFERS, TIMING)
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
WHERE r.date = :'hoy' AND r.is_active = true
ORDER BY r.serial_number;

-- Consulta de api.get_movimientos (GET /movimientos, filtro por día): justifica idx_movements_date.
EXPLAIN (ANALYZE, BUFFERS, TIMING)
SELECT m.id, m.record_id, m.serial_number, m.entry_time, a.name AS area_nombre
FROM movements m JOIN area a ON m.area_id = a.id
WHERE m.date = :'hoy'
ORDER BY m.entry_time;
