\encoding UTF8
CREATE SCHEMA rrhh;
CREATE SCHEMA pagos;

CREATE TABLE rrhh.empleado (
    id_empleado INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    salario NUMERIC(10,2) NOT NULL CHECK (salario > 0),
    activo BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE TABLE pagos.planilla (
    periodo CHAR(7) NOT NULL,
    id_empleado INTEGER NOT NULL REFERENCES rrhh.empleado,
    bruto NUMERIC(10,2) NOT NULL,
    descuento NUMERIC(10,2) NOT NULL,
    liquido NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (periodo, id_empleado)
);

-- TRIGGER: calcula descuento (12.71% de ejemplo) y liquido
CREATE FUNCTION pagos.calcular_liquido() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.descuento := round(NEW.bruto * 0.1271, 2);
    NEW.liquido := NEW.bruto - NEW.descuento;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_calcular_liquido BEFORE INSERT OR UPDATE
ON pagos.planilla FOR EACH ROW EXECUTE FUNCTION pagos.calcular_liquido();

-- PROCEDIMIENTO CON CURSOR
CREATE PROCEDURE pagos.sp_generar_planilla(p_periodo CHAR(7))
LANGUAGE plpgsql AS $$
DECLARE
    cur CURSOR FOR SELECT id_empleado, salario FROM rrhh.empleado WHERE activo;
BEGIN
    FOR r IN cur LOOP
        INSERT INTO pagos.planilla (periodo, id_empleado, bruto, descuento, liquido)
        VALUES (p_periodo, r.id_empleado, r.salario, 0, 0)
        ON CONFLICT DO NOTHING;
    END LOOP;
END $$;

INSERT INTO rrhh.empleado (nombre, salario) VALUES
('Ana Flores', 5000), ('Luis Condori', 4200), ('Maria Vargas', 6100);

GRANT USAGE ON SCHEMA rrhh, pagos TO l_quispe;
GRANT SELECT ON ALL TABLES IN SCHEMA rrhh, pagos TO l_quispe;
REVOKE EXECUTE ON PROCEDURE pagos.sp_generar_planilla(CHAR) FROM PUBLIC;

\i funciones_planillas.sql
