-- Datos de prueba: 10 funcionarios y 20 registros en las demas tablas principales.
-- Ejecutar con: psql -U j_perez -d gestion_expedientes -f datos_prueba.sql
\set ON_ERROR_STOP on
\encoding UTF8
SET search_path = gestion, catalogo, public;

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM expediente WHERE codigo = 'EXP-2026-001') THEN
    RAISE EXCEPTION 'Los datos de prueba ya fueron cargados';
  END IF;
END $$;

BEGIN;

INSERT INTO funcionario (nombres, apellidos, cargo, telefono, correo, activo)
SELECT n, a, c, '7' || (1000000 + i * 37211)::text, lower(n) || '.' || lower(a) || '@institucion.bo', TRUE
FROM unnest(
  ARRAY['Carlos','Maria','Jorge','Lucia','Pedro','Ana','Luis','Rosa','Marco','Elena'],
  ARRAY['Mamani','Quispe','Flores','Vargas','Rojas','Condori','Choque','Gutierrez','Torrez','Mendoza'],
  ARRAY['Jefe de unidad','Abogado','Abogado','Analista','Analista','Secretaria','Tecnico','Abogada','Analista','Supervisora'])
  WITH ORDINALITY AS t(n, a, c, i);

INSERT INTO persona (nombres, apellidos, tipo_documento, numero_documento, telefono, correo, direccion)
SELECT n, a, 'CI', (4000000 + i * 12347)::text, '6' || (2000000 + i * 51233)::text,
       lower(n) || i || '@correo.com', 'Zona ' || z || ', La Paz'
FROM unnest(
  ARRAY['Juan','Sofia','Diego','Valeria','Andres','Camila','Fernando','Daniela','Ricardo','Paola',
        'Gabriel','Natalia','Sergio','Monica','Hugo','Patricia','Oscar','Silvia','Raul','Teresa'],
  ARRAY['Apaza','Lima','Cruz','Salinas','Ticona','Aliaga','Paredes','Zeballos','Nina','Cabrera',
        'Poma','Villca','Arce','Montes','Limachi','Salazar','Huanca','Soria','Callisaya','Bustillos'],
  ARRAY['Sopocachi','Miraflores','Obrajes','San Pedro','Calacoto','Villa Fatima','Achumani','Cota Cota','Munaypata','Alto Lima',
        'Sopocachi','Miraflores','Obrajes','San Pedro','Calacoto','Villa Fatima','Achumani','Cota Cota','Munaypata','Alto Lima'])
  WITH ORDINALITY AS t(n, a, z, i);

INSERT INTO expediente (codigo, titulo, descripcion, fecha_apertura, id_tipo_caso, id_estado)
SELECT 'EXP-2026-' || lpad(i::text, 3, '0'),
       (ARRAY['Solicitud de certificacion','Falta de puntualidad reiterada','Reclamo por demora en tramite','Investigacion de extravio de documentos','Incidencia en oficina central'])[(i - 1) % 5 + 1] || ' #' || i,
       'Caso de prueba numero ' || i || ' para demostracion del sistema.',
       CURRENT_DATE - (i * 6),
       (i - 1) % 5 + 1,
       (SELECT id_estado FROM estado WHERE nombre = 'Abierto')
FROM generate_series(1, 20) AS i;

INSERT INTO historial_estado (id_expediente, id_estado, id_funcionario, fecha_cambio, observacion)
SELECT e.id_expediente, e.id_estado, 1, e.fecha_apertura::timestamp + interval '9 hours', 'Registro inicial'
FROM expediente e WHERE e.codigo LIKE 'EXP-2026-%';

-- cambios de estado (el trigger actualiza el expediente y fija la fecha de cierre)
INSERT INTO historial_estado (id_expediente, id_estado, id_funcionario, fecha_cambio, observacion)
SELECT e.id_expediente, s.id_estado, (m.i - 1) % 10 + 1, now() - ((20 - m.i) * interval '1 day'), 'Cambio a ' || m.estado
FROM (VALUES (2,'En revision'),(3,'En proceso'),(4,'Cerrado'),(5,'Observado'),(6,'En proceso'),(8,'En revision'),
             (9,'En proceso'),(10,'Cerrado'),(11,'Observado'),(12,'En proceso'),(14,'En revision'),(15,'Archivado'),
             (16,'Cerrado'),(18,'En proceso')) AS m(i, estado)
JOIN expediente e ON e.codigo = 'EXP-2026-' || lpad(m.i::text, 3, '0')
JOIN estado s ON s.nombre = m.estado;

INSERT INTO expediente_persona (id_expediente, id_persona, id_rol, fecha_vinculacion, observacion)
SELECT e.id_expediente, p.id_persona, (i - 1) % 6 + 1, e.fecha_apertura, 'Participante registrado'
FROM generate_series(1, 20) AS i
JOIN expediente e ON e.codigo = 'EXP-2026-' || lpad(i::text, 3, '0')
JOIN persona p ON p.numero_documento = (4000000 + i * 12347)::text;

INSERT INTO asignacion (id_expediente, id_funcionario, fecha_inicio, es_responsable)
SELECT e.id_expediente, (i - 1) % 10 + 1, e.fecha_apertura, i <> 7
FROM generate_series(1, 20) AS i
JOIN expediente e ON e.codigo = 'EXP-2026-' || lpad(i::text, 3, '0');

INSERT INTO actuacion (id_expediente, id_funcionario, titulo, descripcion, fecha_actuacion)
SELECT e.id_expediente, (i - 1) % 10 + 1,
       (ARRAY['Revision inicial','Notificacion a las partes','Solicitud de informe','Audiencia','Inspeccion'])[(i - 1) % 5 + 1],
       'Actuacion de prueba del expediente ' || e.codigo,
       e.fecha_apertura::timestamp + interval '2 days 10 hours'
FROM generate_series(1, 20) AS i
JOIN expediente e ON e.codigo = 'EXP-2026-' || lpad(i::text, 3, '0');

INSERT INTO documento (id_expediente, id_tipo_documento, nombre, descripcion, ubicacion_archivo, fecha_documento)
SELECT e.id_expediente, (i - 1) % 6 + 1, 'Documento ' || e.codigo,
       'Documento de respaldo del expediente ' || e.codigo,
       '/archivo/2026/' || e.codigo || '.pdf', e.fecha_apertura
FROM generate_series(1, 20) AS i
JOIN expediente e ON e.codigo = 'EXP-2026-' || lpad(i::text, 3, '0');

COMMIT;
SELECT 'funcionario' t, count(*) FROM funcionario UNION ALL SELECT 'persona', count(*) FROM persona
UNION ALL SELECT 'expediente', count(*) FROM expediente UNION ALL SELECT 'expediente_persona', count(*) FROM expediente_persona
UNION ALL SELECT 'asignacion', count(*) FROM asignacion UNION ALL SELECT 'actuacion', count(*) FROM actuacion
UNION ALL SELECT 'documento', count(*) FROM documento UNION ALL SELECT 'historial_estado', count(*) FROM historial_estado;
