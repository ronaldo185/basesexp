import time, functools
from flask import g, has_request_context
import psycopg2.sql as S
from urllib.parse import urlparse
import os, re, json
import psycopg2, psycopg2.extras, psycopg2.extensions as ext
from flask import Flask, request, jsonify, send_from_directory, Response
from werkzeug.exceptions import HTTPException

# fechas como texto (evita problemas de zona horaria al serializar)
ext.register_type(ext.new_type(ext.DATE.values, 'DATE_STR', lambda v, c: v))
ext.register_type(ext.new_type(ext.PYDATETIME.values, 'TS_STR', lambda v, c: v))

BASE = os.path.dirname(os.path.abspath(__file__))
URL = os.environ.get('DATABASE_URL', 'postgresql://j_perez:Cambiar123@localhost:5432/bd_expedientes')
URL_PLANILLAS = os.environ.get('PLANILLAS_URL', 'postgresql://m_olguin:Cambiar123@localhost:5432/bd_planillas')
app = Flask(__name__, static_folder=None)
META = {}

def _ssl(url): return 'disable' if re.search(r'localhost|127\.0\.0\.1', url) else 'require'
def _cred(url):
    c = g.get('cred') if has_request_context() else None
    return dict(user=c[0], password=c[1]) if c else {}
NOMBRES = [urlparse(URL).path[1:], urlparse(URL_PLANILLAS).path[1:]]

def run(sql, params=None, url=URL):
    c = psycopg2.connect(url, sslmode=_ssl(url), **_cred(url))
    c.autocommit = True
    try:
        with c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            return (cur.fetchall(), [d.name for d in cur.description]) if cur.description else ([], [])
    finally:
        c.close()
R = lambda sql, p=None: run(sql, p)[0]

def load_meta():
    cols = R("""select table_name t, column_name n, data_type ty, character_maximum_length len, is_nullable='YES' as nullable,
        column_default as def, is_identity='YES' as identity from information_schema.columns
        where table_schema in ('gestion','catalogo') order by table_name, ordinal_position""")
    keys = R("""select tc.table_name t, kcu.column_name n, tc.constraint_type ct, ccu.table_name rt, ccu.column_name rc
        from information_schema.table_constraints tc
        join information_schema.key_column_usage kcu on kcu.constraint_name=tc.constraint_name and kcu.table_schema=tc.table_schema
        left join information_schema.constraint_column_usage ccu on ccu.constraint_name=tc.constraint_name and tc.constraint_type='FOREIGN KEY'
        where tc.table_schema in ('gestion','catalogo') and tc.constraint_type in ('PRIMARY KEY','FOREIGN KEY','UNIQUE')""")
    META.clear()
    for r in cols:
        ty = f"varchar({r['len']})" if r['ty'] == 'character varying' else r['ty'].replace('timestamp without time zone', 'timestamp')
        META.setdefault(r['t'], []).append(dict(name=r['n'], type=ty, nullable=r['nullable'], **{'def': r['def']}, identity=r['identity'], pk=False, unique=False, fk=None))
    for k in keys:
        col = next((x for x in META.get(k['t'], []) if x['name'] == k['n']), None)
        if not col: continue
        if k['ct'] == 'PRIMARY KEY': col['pk'] = True
        elif k['ct'] == 'UNIQUE': col['unique'] = True
        else: col['fk'] = {'table': k['rt'], 'col': k['rc']}

FR = {'23503': 'No se puede completar: hay registros relacionados (o la referencia no existe).',
      '23505': 'Ya existe un registro con ese valor único.', '23502': 'Falta un campo obligatorio.',
      '23514': 'Los datos no cumplen una regla de validación (revisa las fechas).',
      '42501': 'Su usuario no tiene permiso para esta operación.', '22P02': 'Formato de dato no válido.', '22007': 'Fecha no válida.'}

@app.errorhandler(Exception)
def on_error(e):
    if isinstance(e, HTTPException): return e
    return jsonify(error=FR.get(getattr(e, 'pgcode', None)) or str(e).strip()), 400

OK = {}
@app.before_request
def auth():
    if os.environ.get('SIN_LOGIN'): return
    a = request.authorization
    if a and a.username and a.password:
        k = (a.username, a.password)
        if OK.get(k, 0) > time.time(): g.cred = k; return
        for u in (URL, URL_PLANILLAS):
            try:
                psycopg2.connect(u, sslmode=_ssl(u), user=a.username, password=a.password, connect_timeout=5).close()
                OK[k] = time.time() + 300; g.cred = k; return
            except Exception: pass
    return Response('Usuario o clave de PostgreSQL incorrectos', 401, {'WWW-Authenticate': 'Basic realm="Gestion de expedientes - usuario de PostgreSQL"'})

@app.get('/logout')
def logout(): return Response('Sesion cerrada. Recarga la pagina para entrar con otro usuario.', 401, {'WWW-Authenticate': 'Basic realm="Gestion de expedientes - usuario de PostgreSQL"'})

def _q(sql):
    try: return run(sql)[0]
    except psycopg2.OperationalError: return run(sql, url=URL_PLANILLAS)[0]
def es_super(): return _q("select rolsuper from pg_roles where rolname=current_user")[0]['rolsuper']
def super_req(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not es_super(): return jsonify(error='Solo un superusuario puede usar esta función.'), 403
        return f(*a, **k)
    return w
NOM = re.compile(r'^[a-z][a-z0-9_]{2,30}$')
def _nom(v):
    if not NOM.match(v or ''): raise ValueError('Nombre no válido: minúsculas, números y _ (3 a 31, empieza con letra)')
    return v


def tbl(t):
    if t not in META: raise ValueError('Tabla no válida')
    return META[t]
pks = lambda m: [c['name'] for c in m if c['pk']]

@app.get('/')
def index(): return send_from_directory(os.path.join(BASE, 'public'), 'index.html')

@app.get('/api/meta')
def meta(): return jsonify(META)

@app.get('/api/lookup/<t>')
def lookup(t):
    m = tbl(t); names = {c['name'] for c in m}
    lbl = "nombres||' '||apellidos" if 'nombres' in names else "codigo||' - '||titulo" if 'codigo' in names else 'nombre' if 'nombre' in names else 'titulo'
    return jsonify(R(f'select {pks(m)[0]} id, {lbl} label from "{t}" order by 2'))

@app.get('/api/t/<t>')
def listar(t):
    tbl(t); term = request.args.get('q', '').strip()
    if term: return jsonify(R(f'select * from "{t}" where "{t}"::text ilike %s order by 1 desc limit 500', (f'%{term}%',)))
    return jsonify(R(f'select * from "{t}" order by 1 desc limit 500'))

@app.post('/api/t/<t>')
def crear(t):
    m = tbl(t); b = request.get_json()
    cols = [c['name'] for c in m if not c['identity'] and c['name'] in b]
    if cols:
        sql = f'insert into "{t}" ({",".join(chr(34)+c+chr(34) for c in cols)}) values ({",".join(["%s"]*len(cols))}) returning *'
    else:
        sql = f'insert into "{t}" default values returning *'
    return jsonify(R(sql, [b[c] for c in cols])[0])

@app.put('/api/t/<t>')
def editar(t):
    m = tbl(t); b = request.get_json(); pk, data = b['pk'], b['data']; ks = pks(m)
    cols = [c['name'] for c in m if not c['pk'] and not c['identity'] and c['name'] in data]
    if not cols: return jsonify(ok=True)
    sql = f'update "{t}" set {",".join(f"{chr(34)}{c}{chr(34)}=%s" for c in cols)} where {" and ".join(f"{chr(34)}{k}{chr(34)}=%s" for k in ks)} returning *'
    return jsonify(R(sql, [data[c] for c in cols] + [pk[k] for k in ks])[0])

@app.delete('/api/t/<t>')
def eliminar(t):
    m = tbl(t); pk = json.loads(request.args['pk']); ks = pks(m)
    run(f'delete from "{t}" where {" and ".join(f"{chr(34)}{k}{chr(34)}=%s" for k in ks)}', [pk[k] for k in ks])
    return jsonify(ok=True)

@app.get('/api/stats')
def stats():
    k = R("""select (select count(*) from expediente)::int expedientes,
      (select count(*) from expediente e join estado s using(id_estado) where not s.es_final)::int abiertos,
      (select count(*) from funcionario where activo)::int funcionarios, (select count(*) from persona)::int personas,
      (select count(*) from documento)::int documentos, (select count(*) from actuacion)::int actuaciones,
      (select count(*) from expediente e join estado s using(id_estado) where not s.es_final and not exists(select 1 from asignacion a where a.id_expediente=e.id_expediente and a.es_responsable and a.fecha_fin is null))::int sin_responsable,
      (select count(*) from expediente e join estado s using(id_estado) where not s.es_final and e.fecha_apertura < current_date-30)::int antiguos,
      (select round(avg(fecha_cierre-fecha_apertura),1)::float from expediente where fecha_cierre is not null) prom_cierre""")[0]
    estado = R("select s.nombre label, count(e.id_expediente)::int n from estado s left join expediente e using(id_estado) group by s.id_estado, s.nombre order by s.id_estado")
    tipo = R("select t.nombre label, count(e.id_expediente)::int n from tipo_caso t left join expediente e using(id_tipo_caso) group by t.id_tipo_caso, t.nombre order by 2 desc")
    mes = R("select to_char(date_trunc('month',fecha_apertura),'YYYY-MM') label, count(*)::int n from expediente group by 1 order by 1 desc limit 12")[::-1]
    act = R("""select e.codigo, a.titulo, to_char(a.fecha_actuacion,'YYYY-MM-DD HH24:MI') fecha, f.nombres||' '||f.apellidos funcionario
       from actuacion a join expediente e using(id_expediente) join funcionario f using(id_funcionario) order by a.fecha_actuacion desc limit 6""")
    carga = R("select f.nombres||' '||f.apellidos label, count(a.id_asignacion)::int n from funcionario f left join asignacion a on a.id_funcionario=f.id_funcionario and a.fecha_fin is null where f.activo group by f.id_funcionario order by 2 desc limit 5")
    alertas = R("select e.codigo, e.titulo, s.nombre estado, (current_date-e.fecha_apertura)::int dias, not exists(select 1 from asignacion a where a.id_expediente=e.id_expediente and a.es_responsable and a.fecha_fin is null) sin_responsable from expediente e join estado s using(id_estado) where not s.es_final and (not exists(select 1 from asignacion a where a.id_expediente=e.id_expediente and a.es_responsable and a.fecha_fin is null) or e.fecha_apertura < current_date-30) order by dias desc limit 8")
    return jsonify(k=k, estado=estado, tipo=tipo, mes=mes, act=act, carga=carga, alertas=alertas)

RESP = "(select f.nombres||' '||f.apellidos from asignacion a join funcionario f using(id_funcionario) where a.id_expediente=e.id_expediente and a.es_responsable and a.fecha_fin is null)"
DATES = "(%(d)s::date is null or e.fecha_apertura>=%(d)s::date) and (%(h)s::date is null or e.fecha_apertura<=%(h)s::date)"
REPORTS = {
 'expedientes': ('Expedientes (detalle)', True, f"select e.codigo, e.titulo, tc.nombre tipo, s.nombre estado, e.fecha_apertura, e.fecha_cierre, {RESP} responsable from expediente e join tipo_caso tc using(id_tipo_caso) join estado s using(id_estado) where {DATES} order by e.fecha_apertura desc"),
 'por_estado': ('Expedientes por estado', True, f"select s.nombre estado, count(e.id_expediente)::int total from estado s left join expediente e on e.id_estado=s.id_estado and {DATES} group by s.id_estado, s.nombre order by s.id_estado"),
 'por_tipo': ('Expedientes por tipo de caso', True, f"select t.nombre tipo, count(e.id_expediente)::int total from tipo_caso t left join expediente e on e.id_tipo_caso=t.id_tipo_caso and {DATES} group by t.nombre order by 2 desc"),
 'carga': ('Carga de trabajo por funcionario', False, "select f.nombres||' '||f.apellidos funcionario, f.cargo, count(a.id_asignacion)::int asignaciones_activas from funcionario f left join asignacion a on a.id_funcionario=f.id_funcionario and a.fecha_fin is null where f.activo group by f.id_funcionario order by 3 desc"),
 'sin_responsable': ('Expedientes abiertos sin responsable', False, f"select e.codigo, e.titulo, s.nombre estado, e.fecha_apertura from expediente e join estado s using(id_estado) where not s.es_final and {RESP} is null order by e.fecha_apertura"),
 'actuaciones': ('Últimas 100 actuaciones', False, "select e.codigo, a.titulo, a.fecha_actuacion, f.nombres||' '||f.apellidos funcionario from actuacion a join expediente e using(id_expediente) join funcionario f using(id_funcionario) order by a.fecha_actuacion desc limit 100"),
 'documentos': ('Documentos por expediente', False, "select e.codigo, td.nombre tipo, d.nombre documento, d.fecha_documento, d.ubicacion_archivo from documento d join expediente e using(id_expediente) join tipo_documento td using(id_tipo_documento) order by e.codigo, d.fecha_documento"),
}

@app.get('/api/reports')
def reports(): return jsonify([dict(key=k, t=v[0], f=v[1]) for k, v in REPORTS.items()])

@app.get('/api/report/<key>')
def report(key):
    if key not in REPORTS: raise ValueError('Reporte no válido')
    _, f, sql = REPORTS[key]
    rows, cols = run(sql, {'d': request.args.get('desde') or None, 'h': request.args.get('hasta') or None} if f else None)
    return jsonify(cols=cols, rows=rows)

@app.get('/api/planillas')
def planillas():
    return jsonify(run('select p.periodo, e.nombre, p.bruto::float, p.descuento::float, p.liquido::float from pagos.planilla p join rrhh.empleado e using(id_empleado) order by 1 desc, 2', url=URL_PLANILLAS)[0])

def call(sql, params=None, url=URL):
    c = psycopg2.connect(url, sslmode=_ssl(url), **_cred(url))
    c.autocommit = True
    try:
        with c.cursor() as cur:
            cur.execute(sql, params)
        return [n.replace('NOTICE:', '').strip() for n in c.notices]
    finally:
        c.close()

def ambas(sql):
    out = []
    for u in (URL, URL_PLANILLAS):
        try:
            d = run('select current_database() as d', url=u)[0][0]['d']
            out += [dict(r, base=d, principal=(u == URL)) for r in run(sql, url=u)[0]]
        except Exception: pass
    return out

@app.get('/api/admin/info')
def admin_info():
    return jsonify(
        roles=R("select r.rolname, r.rolsuper, r.rolcanlogin, has_database_privilege(r.oid, current_database(), 'CONNECT') as conecta, has_table_privilege(r.oid, 'gestion.expediente', 'SELECT') as lee, has_table_privilege(r.oid, 'gestion.expediente', 'INSERT') as escribe from pg_roles r where r.rolname !~ '^pg_' order by r.rolsuper desc, r.rolname"),
        dbs=R("select datname, pg_get_userbyid(datdba) as dueno, t.spcname, pg_size_pretty(pg_database_size(datname)) as tam from pg_database d join pg_tablespace t on t.oid=d.dattablespace where datname = any(%s) order by 1", (NOMBRES,)),
        schemas=ambas("select n.nspname as schema, pg_get_userbyid(n.nspowner) as dueno, (select count(*) from pg_class c where c.relnamespace=n.oid and c.relkind='r') as tablas from pg_namespace n where n.nspname in ('catalogo','gestion','auditoria','rrhh','pagos') order by 1"),
        triggers=ambas("select c.relnamespace::regnamespace::text || '.' || c.relname as tabla, t.tgname as trigger, p.proname as funcion, (t.tgenabled <> 'D') as activo, t.tgenabled <> 'D' as activo from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_proc p on p.oid=t.tgfoid where not t.tgisinternal order by 1,2"),
        rutinas=ambas("select p.pronamespace::regnamespace::text || '.' || p.proname as nombre, case p.prokind when 'p' then 'Procedimiento' else 'Función' end as tipo, pg_get_function_arguments(p.oid) as argumentos, case p.prokind when 'p' then '-' else pg_get_function_result(p.oid) end as retorna from pg_proc p where p.pronamespace::regnamespace::text in ('gestion','pagos','auditoria') and p.prorettype <> 'trigger'::regtype order by 2 desc, 1"),
        grants=ambas("select grantee as usuario, table_schema || '.' || table_name as objeto, string_agg(privilege_type, ', ' order by privilege_type) as permisos from information_schema.role_table_grants where grantee in ('c_mamani','l_quispe') group by 1,2 order by 1,2"))

@app.get('/api/admin/bitacora')
def admin_bitacora():
    return jsonify(R("select id, usuario, operacion, id_expediente, to_char(fecha,'YYYY-MM-DD HH24:MI:SS') as fecha from auditoria.bitacora order by id desc limit 15"))

@app.post('/api/admin/observar')
def admin_observar():
    dias = int((request.get_json(silent=True) or {}).get('dias', 30))
    return jsonify(avisos=call('call gestion.sp_observar_antiguos(%s)', (dias,)))

@app.post('/api/admin/planilla')
def admin_planilla():
    periodo = str((request.get_json(silent=True) or {}).get('periodo', ''))
    if not re.fullmatch(r'\d{4}-\d{2}', periodo): raise ValueError('Periodo con formato AAAA-MM')
    call('call pagos.sp_generar_planilla(%s)', (periodo,), URL_PLANILLAS)
    return jsonify(ok=True)

@app.get('/api/modelo-fisico')
def modelo_fisico():
    out = {}
    for n in ('admin.sql', 'schema.sql', 'bd_expedientes.sql', 'bd_planillas.sql'):
        with open(os.path.join(BASE, n), encoding='utf-8-sig') as f: t = f.read()
        out[n] = re.sub(r"PASSWORD '[^']*'", "PASSWORD '********'", t)
    return jsonify(out)

@app.get('/api/yo')
def yo(): return jsonify(usuario=_q('select current_user as u')[0]['u'], super=es_super())

@app.post('/api/admin/usuario')
@super_req
def a_usuario():
    b = request.get_json(); n = _nom(b.get('nombre')); c = b.get('clave') or ''
    if len(c) < 6: raise ValueError('La clave debe tener al menos 6 caracteres')
    call(S.SQL('create role {} login {} password {}').format(S.Identifier(n), S.SQL('superuser' if b.get('super') else 'nosuperuser'), S.Literal(c)))
    call(S.SQL('grant connect on database {} to {}').format(S.Identifier(R('select current_database() as d')[0]['d']), S.Identifier(n)))
    return jsonify(msg='Usuario creado')

@app.post('/api/admin/clave')
@super_req
def a_clave():
    b = request.get_json(); n = _nom(b.get('nombre')); c = b.get('clave') or ''
    if len(c) < 6: raise ValueError('La clave debe tener al menos 6 caracteres')
    call(S.SQL('alter role {} password {}').format(S.Identifier(n), S.Literal(c)))
    return jsonify(msg='Clave cambiada')

@app.post('/api/admin/login')
@super_req
def a_login():
    b = request.get_json(); n = _nom(b.get('nombre'))
    if n == R('select current_user as u')[0]['u']: raise ValueError('No puede bloquear su propio usuario')
    call(S.SQL('alter role {} {}').format(S.Identifier(n), S.SQL('login' if b.get('activo') else 'nologin')))
    return jsonify(msg='Acceso habilitado' if b.get('activo') else 'Acceso bloqueado')

@app.post('/api/admin/permiso')
@super_req
def a_permiso():
    b = request.get_json(); u = _nom(b.get('usuario')); sc = b.get('schema'); pv = b.get('privilegio'); ac = b.get('accion')
    if sc not in ('gestion', 'catalogo', 'auditoria') or pv not in ('SELECT', 'INSERT', 'UPDATE', 'DELETE') or ac not in ('GRANT', 'REVOKE'): raise ValueError('Datos no válidos')
    if ac == 'GRANT':
        call(S.SQL('grant usage on schema {} to {}').format(S.Identifier(sc), S.Identifier(u)))
        call(S.SQL('grant {} on all tables in schema {} to {}').format(S.SQL(pv), S.Identifier(sc), S.Identifier(u)))
    else:
        call(S.SQL('revoke {} on all tables in schema {} from {}').format(S.SQL(pv), S.Identifier(sc), S.Identifier(u)))
    return jsonify(msg=f'{ac} {pv} en {sc} para {u}')

@app.post('/api/admin/schema')
@super_req
def a_schema():
    call(S.SQL('create schema {}').format(S.Identifier(_nom((request.get_json() or {}).get('nombre')))))
    return jsonify(msg='Schema creado')

@app.post('/api/admin/trigger')
@super_req
def a_trigger():
    b = request.get_json(); t, n = str(b.get('tabla')), str(b.get('trigger'))
    if not R("select 1 from pg_trigger t join pg_class c on c.oid=t.tgrelid where not t.tgisinternal and t.tgname=%s and c.relnamespace::regnamespace::text || '.' || c.relname=%s", (n, t)): raise ValueError('Trigger no encontrado')
    call(S.SQL('alter table {} {} trigger {}').format(S.Identifier(*t.split('.')), S.SQL('enable' if b.get('activo') else 'disable'), S.Identifier(n)))
    return jsonify(msg='Trigger activado' if b.get('activo') else 'Trigger desactivado')

@app.post('/api/admin/expediente')
def a_expediente():
    b = request.get_json()
    call('call gestion.sp_registrar_expediente(%s,%s,%s)', (b.get('codigo'), b.get('titulo'), int(b.get('tipo'))))
    return jsonify(msg='Expediente registrado con el procedimiento')

@app.post('/api/admin/dependencia')
def a_dependencia():
    b = request.get_json(); m = tbl(b.get('tabla')); nombres = {c['name'] for c in m}
    if b.get('det') not in nombres or b.get('dep') not in nombres: raise ValueError('Columna no válida')
    n = R(f'select count(*) as n from (select 1 from "{b["tabla"]}" group by "{b["det"]}" having count(distinct "{b["dep"]}") > 1) x')[0]['n']
    return jsonify(msg=f'Se cumple en los datos actuales: {b["det"]} → {b["dep"]}.' if n == 0 else f'NO se cumple: {n} valor(es) de {b["det"]} tienen más de un {b["dep"]}.')

@app.get('/api/admin/hoja')
def a_hoja():
    return jsonify(R("""select e.id_expediente, e.codigo, e.titulo, e.id_tipo_caso, t.nombre as tipo_caso, e.id_estado, s.nombre as estado, s.es_final,
        f.id_funcionario, f.nombres || ' ' || f.apellidos as funcionario, f.cargo,
        p.id_persona, p.numero_documento, p.nombres || ' ' || p.apellidos as persona, r.id_rol, r.nombre as rol
        from gestion.expediente e join catalogo.tipo_caso t using (id_tipo_caso) join catalogo.estado s using (id_estado)
        join gestion.expediente_persona ep on ep.id_expediente = e.id_expediente
        join gestion.persona p on p.id_persona = ep.id_persona join catalogo.rol_persona r on r.id_rol = ep.id_rol
        left join gestion.asignacion a on a.id_expediente = e.id_expediente and a.es_responsable and a.fecha_fin is null
        left join gestion.funcionario f on f.id_funcionario = a.id_funcionario
        where e.id_expediente in (select id_expediente from gestion.expediente_persona group by 1 order by count(*) desc, 1 limit 3)
        order by e.codigo, p.id_persona"""))

FUN = {'fn_dias_abierto': ('gestion', int, URL), 'fn_carga_funcionario': ('gestion', int, URL), 'fn_liquido': ('pagos', float, URL_PLANILLAS)}
@app.post('/api/admin/funcion')
def a_funcion():
    b = request.get_json() or {}
    if b.get('f') not in FUN: raise ValueError('Función no válida')
    sch, tipo, u = FUN[b['f']]
    r = run(f'select {sch}.{b["f"]}(%s) as r', (tipo(b.get('arg')),), url=u)[0][0]['r']
    return jsonify(resultado=float(r) if r is not None else None)

load_meta()
if __name__ == '__main__':
    app.run(port=int(os.environ.get('PORT', 3000)), debug=False)
