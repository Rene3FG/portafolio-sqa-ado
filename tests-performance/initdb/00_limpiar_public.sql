-- schema_local.sql (pg_dump) incluye "CREATE SCHEMA public"; en una base nueva ese esquema ya existe
-- y el initdb de Docker aborta al primer error. Se elimina antes de cargar el dump.
DROP SCHEMA public CASCADE;
