-- Funcion con valor de retorno para bd_planillas (ejecutar como m_olguin)
-- psql -U m_olguin -d bd_planillas -f funciones_planillas.sql
\encoding UTF8

-- Sueldo liquido = bruto menos el descuento de ejemplo (12.71 %)
CREATE OR REPLACE FUNCTION pagos.fn_liquido(p_bruto NUMERIC) RETURNS NUMERIC
LANGUAGE sql IMMUTABLE AS $$
    SELECT p_bruto - round(p_bruto * 0.1271, 2)
$$;
