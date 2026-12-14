-- Ejecutar con psql como postgres, desde la carpeta del proyecto:
--   psql -U postgres -f admin.sql
-- Antes: crear las dos carpetas (vacias) de los tablespaces.
\set ON_ERROR_STOP on
\encoding UTF8
\if :{?dir_exp}
\else
  \set dir_exp 'C:/pg_ts/expedientes'
  \set dir_pla 'C:/pg_ts/planillas'
\endif

-- 1. CINCO USUARIOS (claves de ejemplo: cambiarlas)
CREATE ROLE j_perez  LOGIN SUPERUSER   PASSWORD 'Cambiar123';
CREATE ROLE a_rojas  LOGIN SUPERUSER   PASSWORD 'Cambiar123';
CREATE ROLE m_olguin LOGIN NOSUPERUSER PASSWORD 'Cambiar123';
CREATE ROLE c_mamani LOGIN NOSUPERUSER PASSWORD 'Cambiar123';
CREATE ROLE l_quispe LOGIN NOSUPERUSER PASSWORD 'Cambiar123';

-- 3. TABLESPACES
CREATE TABLESPACE ts_expedientes OWNER j_perez  LOCATION :'dir_exp';
CREATE TABLESPACE ts_planillas   OWNER m_olguin LOCATION :'dir_pla';

-- 2. DOS BASES DE DATOS
CREATE DATABASE bd_expedientes OWNER j_perez  TABLESPACE ts_expedientes ENCODING 'UTF8' TEMPLATE template0;
CREATE DATABASE bd_planillas   OWNER m_olguin TABLESPACE ts_planillas   ENCODING 'UTF8' TEMPLATE template0;
REVOKE CONNECT ON DATABASE bd_expedientes, bd_planillas FROM PUBLIC;
GRANT CONNECT ON DATABASE bd_expedientes TO c_mamani, l_quispe;
GRANT CONNECT ON DATABASE bd_planillas   TO l_quispe;
ALTER DATABASE bd_expedientes SET search_path = gestion, catalogo, public;
ALTER DATABASE bd_planillas   SET search_path = pagos, rrhh, public;

\c bd_expedientes j_perez
\i bd_expedientes.sql
\c bd_planillas m_olguin
\i bd_planillas.sql
