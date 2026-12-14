-- Funciones con valor de retorno para bd_expedientes (ejecutar como j_perez)
-- psql -U j_perez -d gestion_expedientes -f funciones_expedientes.sql
\encoding UTF8

-- Dias que lleva (o llevo) abierto un expediente
CREATE OR REPLACE FUNCTION gestion.fn_dias_abierto(p_id INTEGER) RETURNS INTEGER
LANGUAGE sql STABLE AS $$
    SELECT (COALESCE(fecha_cierre, CURRENT_DATE) - fecha_apertura)::INTEGER
    FROM gestion.expediente WHERE id_expediente = p_id
$$;

-- Cantidad de expedientes activos asignados a un funcionario
CREATE OR REPLACE FUNCTION gestion.fn_carga_funcionario(p_id INTEGER) RETURNS INTEGER
LANGUAGE sql STABLE AS $$
    SELECT count(*)::INTEGER
    FROM gestion.asignacion a
    JOIN gestion.expediente e USING (id_expediente)
    JOIN catalogo.estado s USING (id_estado)
    WHERE a.id_funcionario = p_id AND a.fecha_fin IS NULL AND NOT s.es_final
$$;
