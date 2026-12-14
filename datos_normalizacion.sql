-- Agrega un segundo participante a los 3 primeros expedientes de prueba,
-- para que el ejemplo de normalizacion muestre un grupo repetido real.
-- psql -U j_perez -d gestion_expedientes -f datos_normalizacion.sql
\encoding UTF8
INSERT INTO gestion.expediente_persona (id_expediente, id_persona, id_rol, fecha_vinculacion, observacion)
SELECT e.id_expediente, p.id_persona,
       (SELECT id_rol FROM catalogo.rol_persona WHERE nombre = 'Testigo'),
       e.fecha_apertura, 'Segundo participante'
FROM generate_series(1, 3) AS i
JOIN gestion.expediente e ON e.codigo = 'EXP-2026-' || lpad(i::text, 3, '0')
JOIN gestion.persona p ON p.numero_documento = (4000000 + (i + 10) * 12347)::text
ON CONFLICT DO NOTHING;
