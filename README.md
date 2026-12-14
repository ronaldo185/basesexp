# Versión Flask
Windows (PowerShell):
  python -m venv venv ; .\venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  python app.py     -> http://localhost:3000
Render: Blueprint con render.yaml; define ADMIN_PASS.


## Base de datos (PostgreSQL local, antes de iniciar la app)
1. mkdir C:\pg_ts\expedientes, C:\pg_ts\planillas
2. Dar control total sobre C:\pg_ts a la cuenta del servicio: icacls C:\pg_ts /grant "*S-1-5-20:(OI)(CI)F"
3. psql -U postgres -f admin.sql
4. psql -U postgres -f pruebas.sql

Segunda conexion: http://localhost:3000/api/planillas

## Inicio de sesion
Al abrir la pagina el navegador pide usuario y clave de PostgreSQL (por ejemplo j_perez / Cambiar123).
La app usa ese usuario para conectarse a las dos bases; lo que puede ver y hacer lo decide PostgreSQL.
El boton "Salir" (arriba a la derecha) cierra la sesion. m_olguin solo entra a bd_planillas.

## Datos para la pestana de Normalizacion
psql -U j_perez -d gestion_expedientes -f datos_normalizacion.sql
(agrega un segundo participante a 3 expedientes para mostrar un grupo repetido real)
