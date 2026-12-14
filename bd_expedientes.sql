\encoding UTF8
SET search_path = public;
\i schema.sql

-- 4. SCHEMAS
CREATE SCHEMA catalogo;
CREATE SCHEMA gestion;
CREATE SCHEMA auditoria AUTHORIZATION a_rojas;

ALTER TABLE tipo_caso      SET SCHEMA catalogo;
ALTER TABLE estado         SET SCHEMA catalogo;
ALTER TABLE rol_persona    SET SCHEMA catalogo;
ALTER TABLE tipo_documento SET SCHEMA catalogo;
ALTER TABLE expediente         SET SCHEMA gestion;
ALTER TABLE persona            SET SCHEMA gestion;
ALTER TABLE funcionario        SET SCHEMA gestion;
ALTER TABLE expediente_persona SET SCHEMA gestion;
ALTER TABLE asignacion         SET SCHEMA gestion;
ALTER TABLE documento          SET SCHEMA gestion;
ALTER TABLE actuacion          SET SCHEMA gestion;
ALTER TABLE historial_estado   SET SCHEMA gestion;
ALTER FUNCTION validar_funcionario_asignacion() SET SCHEMA gestion;
ALTER FUNCTION actualizar_estado_expediente()   SET SCHEMA gestion;
SET search_path = gestion, catalogo, public;

-- TRIGGERS NUEVOS
CREATE TABLE auditoria.bitacora (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    usuario TEXT NOT NULL, operacion TEXT NOT NULL,
    id_expediente INTEGER NOT NULL, fecha TIMESTAMP NOT NULL DEFAULT now()
);
ALTER TABLE auditoria.bitacora OWNER TO a_rojas;

CREATE FUNCTION auditoria.registrar() RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = auditoria, pg_temp AS $$
BEGIN
    INSERT INTO bitacora (usuario, operacion, id_expediente)
    VALUES (session_user, TG_OP,
            CASE WHEN TG_OP = 'DELETE' THEN OLD.id_expediente ELSE NEW.id_expediente END);
    RETURN NULL;
END $$;
ALTER FUNCTION auditoria.registrar() OWNER TO a_rojas;
CREATE TRIGGER trg_auditar_expediente AFTER INSERT OR UPDATE OR DELETE
ON expediente FOR EACH ROW EXECUTE FUNCTION auditoria.registrar();

CREATE FUNCTION gestion.fijar_fecha_cierre() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT es_final FROM catalogo.estado WHERE id_estado = NEW.id_estado) THEN
        NEW.fecha_cierre := COALESCE(NEW.fecha_cierre, GREATEST(CURRENT_DATE, NEW.fecha_apertura));
    ELSE
        NEW.fecha_cierre := NULL;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_fecha_cierre BEFORE UPDATE OF id_estado
ON expediente FOR EACH ROW EXECUTE FUNCTION gestion.fijar_fecha_cierre();

-- PROCEDIMIENTOS ALMACENADOS
CREATE PROCEDURE gestion.sp_registrar_expediente(p_codigo VARCHAR, p_titulo VARCHAR, p_tipo INTEGER)
LANGUAGE plpgsql AS $$
DECLARE v_id INTEGER; v_estado INTEGER;
BEGIN
    SELECT id_estado INTO STRICT v_estado FROM catalogo.estado WHERE nombre = 'Abierto';
    INSERT INTO gestion.expediente (codigo, titulo, id_tipo_caso, id_estado)
    VALUES (p_codigo, p_titulo, p_tipo, v_estado) RETURNING id_expediente INTO v_id;
    INSERT INTO gestion.historial_estado (id_expediente, id_estado, observacion)
    VALUES (v_id, v_estado, 'Registro inicial');
END $$;

-- PROCEDIMIENTO CON CURSOR: observa los expedientes abiertos antiguos
CREATE PROCEDURE gestion.sp_observar_antiguos(p_dias INTEGER)
LANGUAGE plpgsql AS $$
DECLARE
    cur CURSOR FOR
        SELECT e.id_expediente, e.codigo
        FROM gestion.expediente e JOIN catalogo.estado s USING (id_estado)
        WHERE NOT s.es_final AND s.nombre <> 'Observado'
          AND e.fecha_apertura <= CURRENT_DATE - p_dias;
    r RECORD; v_estado INTEGER;
BEGIN
    SELECT id_estado INTO STRICT v_estado FROM catalogo.estado WHERE nombre = 'Observado';
    OPEN cur;
    LOOP
        FETCH cur INTO r;
        EXIT WHEN NOT FOUND;
        INSERT INTO gestion.historial_estado (id_expediente, id_estado, observacion)
        VALUES (r.id_expediente, v_estado, 'Observado por antiguedad');
        RAISE NOTICE 'Expediente % observado', r.codigo;
    END LOOP;
    CLOSE cur;
END $$;

-- 5. USUARIOS ASOCIADOS A LOS OBJETOS
GRANT USAGE ON SCHEMA gestion, catalogo TO c_mamani, l_quispe;
GRANT USAGE ON SCHEMA auditoria TO l_quispe;
GRANT SELECT ON ALL TABLES IN SCHEMA catalogo TO c_mamani, l_quispe;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA gestion TO c_mamani;
GRANT SELECT ON ALL TABLES IN SCHEMA gestion, auditoria TO l_quispe;
REVOKE EXECUTE ON ALL PROCEDURES IN SCHEMA gestion FROM PUBLIC;
GRANT EXECUTE ON ALL PROCEDURES IN SCHEMA gestion TO c_mamani;

\i funciones_expedientes.sql
