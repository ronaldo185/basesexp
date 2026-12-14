-- psql -U postgres -f pruebas.sql
\c bd_expedientes j_perez
CALL sp_registrar_expediente('EXP-001', 'Caso de prueba', 1);
CALL sp_observar_antiguos(0);
SELECT codigo, id_estado, fecha_cierre FROM expediente;
SELECT * FROM auditoria.bitacora;
\c bd_planillas m_olguin
CALL sp_generar_planilla('2026-12');
SELECT * FROM planilla;
\c postgres postgres
SELECT rolname, rolsuper FROM pg_roles WHERE rolname IN ('j_perez','a_rojas','m_olguin','c_mamani','l_quispe');
SELECT datname, pg_get_userbyid(datdba) dueno, t.spcname FROM pg_database d JOIN pg_tablespace t ON t.oid=d.dattablespace WHERE datname LIKE 'bd\_%';
