"""Private shared archive and authenticated server-side synchronization."""
import os, sys, json, sqlite3, time, secrets, hashlib, hmac, base64, re, tempfile, threading, ipaddress
from datetime import date, datetime, timezone
from pathlib import Path
from zipfile import ZipFile
from contextlib import contextmanager
from http.cookies import SimpleCookie
from urllib.parse import urlsplit
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT=Path(__file__).resolve().parent/'site'
if not ROOT.is_dir():ROOT=Path(__file__).resolve().parents[1]/'site'
sys.path.insert(0,str(ROOT))
from indicadores import inspect_workbook
from regras import plan_batch, commission
from sincronizador import apply, digest

DATA=Path(os.environ.get('SEI_DATA_DIR','/data'))
ORIGIN=os.environ.get('SEI_ORIGIN','')
USERS=json.loads(os.environ.get('SEI_USERS_JSON','{}'))
CREDENTIAL_ROTATION=os.environ.get('SEI_CREDENTIAL_ROTATION','')
TTL=8*3600
COOKIE='sei_session'
MAX_FILE=30*1024*1024
MAX_BODY=125*1024*1024
WORK=threading.BoundedSemaphore(2)
AUTH=threading.BoundedSemaphore(4)
KINDS={'bruta','refinada'}
SOURCES={'1','2','3','4','5','DEFOF'}
class APIError(Exception):
 def __init__(self,status,msg):self.status=status;super().__init__(msg)
def fail(status,msg):raise APIError(status,msg)
def now():return datetime.now(timezone.utc).isoformat()
def dumps(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def phash(p,s):return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),600000).hex()
def token_hash(t):return hashlib.sha256(t.encode()).hexdigest()
@contextmanager
def db(write=False):
 c=sqlite3.connect(DATA/'sei.sqlite3',timeout=20)
 c.row_factory=sqlite3.Row
 c.execute('PRAGMA foreign_keys=ON')
 try:
  if write:c.execute('BEGIN IMMEDIATE')
  yield c
  if write:c.commit()
 except BaseException:
  c.rollback();raise
 finally:c.close()
def init():
 if not ORIGIN.startswith('https://') or not USERS:raise RuntimeError('Configure SEI_ORIGIN e SEI_USERS_JSON')
 DATA.mkdir(parents=True,exist_ok=True)
 if os.getuid()==0:
  import pwd
  u=pwd.getpwnam('appuser')
  os.chown(DATA,u.pw_uid,u.pw_gid);os.chmod(DATA,0o700)
  os.setgid(u.pw_gid);os.setuid(u.pw_uid)
 os.umask(0o077)
 with db() as c:
  c.execute('PRAGMA journal_mode=WAL')
  c.executescript("""
  CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,salt TEXT NOT NULL,hash TEXT NOT NULL,role TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,id TEXT UNIQUE NOT NULL,user TEXT NOT NULL,started INTEGER NOT NULL,stamp TEXT NOT NULL,expires INTEGER NOT NULL,ip TEXT NOT NULL,ended TEXT,FOREIGN KEY(user) REFERENCES users(name));
  CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY,n INTEGER NOT NULL,until INTEGER NOT NULL);
  CREATE TABLE IF NOT EXISTS versions(id TEXT PRIMARY KEY,kind TEXT NOT NULL,sha TEXT NOT NULL,name TEXT NOT NULL,stamp TEXT NOT NULL,blob BLOB NOT NULL,report TEXT NOT NULL,UNIQUE(kind,sha));
  CREATE TABLE IF NOT EXISTS lots(id TEXT PRIMARY KEY,period TEXT NOT NULL,stamp TEXT NOT NULL,user TEXT NOT NULL,session_id TEXT NOT NULL,ip TEXT NOT NULL,payload TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,stamp TEXT NOT NULL,user TEXT NOT NULL,action TEXT NOT NULL,detail TEXT NOT NULL);
  """)
  c.execute('CREATE TABLE IF NOT EXISTS credential_rotations (id TEXT PRIMARY KEY, applied_at TEXT NOT NULL)')
  c.execute('BEGIN IMMEDIATE')
  rotate=bool(CREDENTIAL_ROTATION and not c.execute('SELECT 1 FROM credential_rotations WHERE id=?',(CREDENTIAL_ROTATION,)).fetchone())
  for name,v in USERS.items():
   if not re.fullmatch(r'[a-z0-9_]{1,40}',name) or v['role'] not in ('admin','operator') or not re.fullmatch(r'[a-f0-9]{32}',v['salt']) or not re.fullmatch(r'[a-f0-9]{64}',v['hash']):raise RuntimeError('Configuração de usuário inválida')
   c.execute('INSERT OR IGNORE INTO users VALUES(?,?,?,?)',(name,v['salt'],v['hash'],v['role']))
   if rotate:
    c.execute('UPDATE users SET salt=?, hash=?, role=? WHERE name=?',(v['salt'],v['hash'],v['role'],name))
    c.execute('UPDATE sessions SET ended=? WHERE user=? AND ended IS NULL',(now(),name))
  if rotate:
   c.execute('DELETE FROM attempts')
   c.execute('INSERT INTO credential_rotations VALUES(?,?)',(CREDENTIAL_ROTATION,now()))
   c.execute('INSERT INTO audit(stamp,user,action,detail) VALUES(?,?,?,?)',(now(),'system','credential_rotation',CREDENTIAL_ROTATION))
  c.commit()
  if rotate:print('Credential rotation applied: '+CREDENTIAL_ROTATION,flush=True)
def event(c,user,action,detail=''):c.execute('INSERT INTO audit(stamp,user,action,detail) VALUES(?,?,?,?)',(now(),user,action,detail))
def current(c,kind):return c.execute('SELECT * FROM versions WHERE kind=? ORDER BY rowid DESC LIMIT 1',(kind,)).fetchone()
def state(c):
 out={'bruta':[],'refinada':[],'lotes':[]}
 for row in c.execute('SELECT id,kind,sha,name,stamp,report FROM versions ORDER BY rowid DESC'):
  out[row['kind']].append({'id':row['id'],'hash':row['sha'],'name':row['name'],'time':row['stamp'],'report':json.loads(row['report'])})
 for row in c.execute('SELECT payload FROM lots ORDER BY rowid DESC'):out['lotes'].append(json.loads(row['payload']))
 return out
def safe_name(s):
 if not isinstance(s,str) or len(s)>240 or not s or '/' in s or '\\' in s or any(ord(k)<32 for k in s):fail(400,'Nome de arquivo inválido.')
 return s
def decode_file(obj,exts):
 if not isinstance(obj,dict):fail(400,'Arquivo inválido.')
 name=safe_name(obj.get('name'))
 if Path(name).suffix.lower() not in exts:fail(400,'Formato inválido.')
 raw=obj.get('data')
 if not isinstance(raw,str) or len(raw)>4*((MAX_FILE+2)//3):fail(413,'Arquivo acima de 30 MB.')
 try:b=base64.b64decode(raw,validate=True)
 except Exception:fail(400,'Arquivo inválido.')
 if not b or len(b)>MAX_FILE:fail(413,'Arquivo vazio ou acima de 30 MB.')
 return name,b
def check_zip(p):
 if p.suffix.lower()!='.xlsx':return
 with ZipFile(p) as z:
  infos=z.infolist()
  if len(infos)>5000 or sum(i.file_size for i in infos)>150*1024*1024 or any(i.flag_bits&1 for i in infos):fail(400,'Pacote XLSX excede limites seguros ou está protegido.')
def report_bytes(kind,name,b):
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'file.xlsx';p.write_bytes(b);check_zip(p)
  return inspect_workbook(p,kind)
def save_version(c,kind,name,b,report):
 sha=hashlib.sha256(b).hexdigest()
 if sha!=report['sha256']:fail(400,'Hash divergente.')
 old=current(c,kind)
 if old and old['sha']==sha:
  c.execute('UPDATE versions SET report=? WHERE id=?',(dumps(report),old['id']))
  return old['id']
 c.execute('DELETE FROM versions WHERE kind=? AND sha=?',(kind,sha))
 id=secrets.token_hex(16)
 c.execute('INSERT INTO versions VALUES(?,?,?,?,?,?,?)',(id,kind,sha,name,now(),b,dumps(report)))
 c.execute('DELETE FROM versions WHERE kind=? AND id NOT IN (SELECT id FROM versions WHERE kind=? ORDER BY rowid DESC LIMIT 2)',(kind,kind))
 return id
def period(d):
 try:v=date.fromisoformat(d)
 except Exception:fail(400,'Data de referência inválida.')
 return v.strftime('%Y-%m')+' · '+('1ª quinzena' if v.day<=15 else '2ª quinzena')
def history(c):
 result=[]
 for r in c.execute('SELECT * FROM lots ORDER BY rowid DESC'):
  l=json.loads(r['payload'])
  if not any(i['status'] in ('NOVO','ATUALIZADO','SÓ REVISÃO') for i in l['items']):continue
  result.append({'id':r['id'],'time':r['stamp'],'user':r['user'],'sessionId':r['session_id'],'ipSample':r['ip'],'sources':l['sources'],'rows':[{'source':i['tipo'],'commission':commission(i.get('comissao')) or '?','origin':i['origem'],'destination':i['destino'],'status':i['status'],'columns':[a['coluna'] for a in i['alteracoes']]} for i in l['items']]})
 return result
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
 def list_directory(self,path):self.send_error(404);return None
 def setup(self):
  super().setup();self.connection.settimeout(90)
 def log_message(self,fmt,*args):
  # Avoid recording filenames, credentials, session tokens or query parameters.
  pass
 def end_headers(self):
  for k,v in {'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Permissions-Policy':'camera=(), microphone=(), geolocation=()','Cache-Control':'no-store','Strict-Transport-Security':'max-age=31536000'}.items():self.send_header(k,v)
  super().end_headers()
 def send_json(self,obj,status=200,cookie=None):
  b=dumps(obj).encode()
  self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(b)))
  if cookie:self.send_header('Set-Cookie',cookie)
  self.end_headers();self.wfile.write(b)
 def body(self,limit=MAX_BODY):
  if self.headers.get('Origin')!=ORIGIN:fail(403,'Origem não autorizada.')
  if self.headers.get('Content-Type','').split(';')[0]!='application/json':fail(415,'Formato de requisição inválido.')
  try:n=int(self.headers.get('Content-Length','0'))
  except ValueError:fail(400,'Tamanho inválido.')
  if n<=0 or n>limit:fail(413,'Lote acima do limite permitido.')
  try:
   obj=json.loads(self.rfile.read(n))
   if not isinstance(obj,dict):raise ValueError()
   return obj
  except Exception:fail(400,'Requisição inválida.')
 def ip(self):
  # Railway proxy header is an observation, not proof of the user's identity.
  ip=self.headers.get('X-Real-IP','') or self.headers.get('X-Forwarded-For','').split(',')[-1].strip() or self.client_address[0]
  try:return str(ipaddress.ip_address(ip))
  except ValueError:return self.client_address[0]
 def session(self,c):
  jar=SimpleCookie()
  try:jar.load(self.headers.get('Cookie',''));token=jar[COOKIE].value
  except Exception:fail(401,'Entre novamente.')
  row=c.execute('SELECT s.*,u.role FROM sessions s JOIN users u ON u.name=s.user WHERE token=? AND ended IS NULL AND expires>?',(token_hash(token),int(time.time()))).fetchone()
  if not row:fail(401,'Sessão expirada. Entre novamente.')
  return row
 def session_obj(self,s):return {'id':s['id'],'user':s['user'],'time':s['stamp'],'ip':s['ip'],'ipType':'proxy','role':s['role'],'end':None}
 def admin(self,s):
  if s['role']!='admin':fail(403,'Somente administrador.')
 def login(self,body):
  name=body.get('user');password=body.get('password')
  if not isinstance(name,str) or not isinstance(password,str) or len(name)>40 or len(password)>150:fail(400,'Credenciais inválidas.')
  name=name.strip().lower();key=token_hash('ip:'+self.ip());account_key=token_hash('user:'+name);t=int(time.time())
  if not AUTH.acquire(False):fail(429,'Muitas tentativas. Tente novamente.')
  try:
   with db(True) as c:
    c.execute('DELETE FROM attempts WHERE until<=?',(t,))
    for k,maximum in ((key,25),(account_key,8)):
     a=c.execute('SELECT * FROM attempts WHERE key=?',(k,)).fetchone()
     if a and a['n']>=maximum:fail(429,'Limite de tentativas. Tente novamente em 15 minutos.')
    for k in (key,account_key):c.execute('INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET n=n+1',(k,t+900))
    u=c.execute('SELECT * FROM users WHERE name=?',(name,)).fetchone()
   got=phash(password,u['salt'] if u else '0'*32)
   if not u or not hmac.compare_digest(got,u['hash']):fail(401,'Usuário ou senha incorretos.')
   token=secrets.token_urlsafe(32);id='SEI-'+secrets.token_hex(16).upper()
   with db(True) as c:
    c.execute('DELETE FROM attempts WHERE key=?',(account_key,))
    c.execute('INSERT INTO sessions VALUES(?,?,?,?,?,?,?,NULL)',(token_hash(token),id,name,t,now(),t+TTL,self.ip()))
    event(c,name,'login')
    s=c.execute('SELECT s.*,u.role FROM sessions s JOIN users u ON u.name=s.user WHERE id=?',(id,)).fetchone()
   self.send_json(self.session_obj(s),cookie=f'{COOKIE}={token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age={TTL}')
  finally:AUTH.release()
 def do_GET(self):
  path=urlsplit(self.path).path
  if path=='/health':
   try:
    with db() as c:c.execute('SELECT 1 FROM users').fetchone()
    self.send_json({'ok':True})
   except Exception:self.send_json({'ok':False},503)
   return
  if not path.startswith('/api/'):
   return super().do_GET()
  try:
   with db() as c:
    s=self.session(c)
    if path=='/api/me':return self.send_json(self.session_obj(s))
    if path=='/api/archive':return self.send_json(state(c))
    if path=='/api/history':return self.send_json(history(c))
    if path=='/api/access':
     rows=c.execute('SELECT id,user,stamp AS time,ip,ended AS end FROM sessions WHERE user=? OR ?="admin" ORDER BY started DESC LIMIT 1000',(s['user'],s['role'])).fetchall()
     return self.send_json([dict(r) for r in rows])
    if path=='/api/events':
     self.admin(s);return self.send_json([dict(r) for r in c.execute('SELECT stamp,user,action,detail FROM audit ORDER BY id DESC LIMIT 1000')])
    m=re.fullmatch(r'/api/file/([a-f0-9]{32})',path)
    if m:
     r=c.execute('SELECT blob FROM versions WHERE id=?',(m[1],)).fetchone()
     if not r:fail(404,'Versão não encontrada.')
     b=r['blob'];self.send_response(200);self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b);return
    fail(404,'Rota não encontrada.')
  except APIError as e:self.send_json({'error':str(e)},e.status)
  except (BrokenPipeError,ConnectionResetError):pass
  except Exception:self.send_json({'error':'Erro interno.'},500)
 def do_POST(self):
  path=urlsplit(self.path).path
  try:
   if path=='/api/login':return self.login(self.body(8192))
   with db() as c:s=self.session(c)
   body=self.body(MAX_BODY if path in ('/api/version','/api/commit') else 16384)
   if path=='/api/logout':
    with db(True) as c:
     c.execute('UPDATE sessions SET ended=? WHERE id=?',(now(),s['id']));event(c,s['user'],'logout')
    return self.send_json({'ok':True},cookie=f'{COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0')
   if path=='/api/password':
    old=body.get('old');new=body.get('new')
    if not isinstance(old,str) or not isinstance(new,str) or not 12<=len(new)<=100 or len(old)>150:fail(400,'Use uma nova senha de 12 a 100 caracteres.')
    if not AUTH.acquire(False):fail(429,'Muitas tentativas.')
    try:
     with db(True) as c:
      s=self.session(c);u=c.execute('SELECT * FROM users WHERE name=?',(s['user'],)).fetchone()
      if not hmac.compare_digest(phash(old,u['salt']),u['hash']):fail(403,'Senha atual incorreta.')
      salt=secrets.token_hex(16);c.execute('UPDATE users SET salt=?,hash=? WHERE name=?',(salt,phash(new,salt),s['user']))
      c.execute('UPDATE sessions SET ended=? WHERE user=?',(now(),s['user']));event(c,s['user'],'password_change')
    finally:AUTH.release()
    return self.send_json({'ok':True},cookie=f'{COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0')
   if path=='/api/reset-periods':
    self.admin(s);p=body.get('period','')
    if not isinstance(p,str) or len(p)>40:fail(400,'Período inválido.')
    with db(True) as c:
     s=self.session(c);self.admin(s)
     if p:c.execute('DELETE FROM lots WHERE period=?',(p,))
     else:c.execute('DELETE FROM lots')
     event(c,s['user'],'reset_periods',p or 'all')
    return self.send_json({'ok':True})
   if path=='/api/reset-archive':
    self.admin(s)
    with db(True) as c:
     s=self.session(c);self.admin(s);c.execute('DELETE FROM versions');c.execute('DELETE FROM lots');event(c,s['user'],'reset_archive')
    return self.send_json({'ok':True})
   if path not in ('/api/version','/api/reanalyse','/api/commit'):fail(404,'Rota não encontrada.')
   if not WORK.acquire(False):fail(429,'Servidor ocupado. Tente novamente.')
   try:
    if path=='/api/version':
     kind=body.get('kind')
     if kind not in KINDS:fail(400,'Tipo inválido.')
     name,b=decode_file(body.get('file'),{'.xlsx'})
     report=report_bytes(kind,name,b)
     with db(True) as c:
      s=self.session(c)
      old=current(c,kind)
      if (old['sha'] if old else None)!=body.get('expected'):fail(409,'Outra pessoa atualizou a planilha. Recarregue e confira.')
      id=save_version(c,kind,name,b,report);event(c,s['user'],'save_version',kind+':'+report['sha256'])
     return self.send_json({'id':id})
    if path=='/api/reanalyse':
     with db() as c:r=c.execute('SELECT * FROM versions WHERE id=?',(body.get('id'),)).fetchone()
     if not r:fail(404,'Versão não encontrada.')
     report=report_bytes(r['kind'],r['name'],r['blob'])
     with db(True) as c:
      s=self.session(c);c.execute('UPDATE versions SET report=? WHERE id=? AND sha=?',(dumps(report),r['id'],r['sha']))
     return self.send_json({'ok':True})
    return self.commit(body)
   finally:WORK.release()
  except APIError as e:self.send_json({'error':str(e)},e.status)
  except (BrokenPipeError,ConnectionResetError):pass
  except (ValueError,KeyError,TypeError,ArithmeticError):self.send_json({'error':'Não foi possível validar a planilha ou os parâmetros. Confira o formato e a estrutura.'},400)
  except Exception as e:
   print('API error:',type(e).__name__,flush=True)
   self.send_json({'error':'Não foi possível concluir a operação.'},500)
 def commit(self,body):
  expected=body.get('batch_id');target_hash=body.get('target_sha256')
  if not isinstance(expected,str) or not re.fullmatch(r'[a-f0-9]{64}',expected):fail(400,'Lote inválido.')
  if not isinstance(target_hash,str) or not re.fullmatch(r'[a-f0-9]{64}',target_hash):fail(400,'Origem inválida.')
  stamp=date.fromisoformat(body.get('date',''));p=period(body.get('period'))
  sources=body.get('sources')
  if not isinstance(sources,list) or not 1<=len(sources)<=6:fail(400,'Fontes inválidas.')
  with db() as c:
   s=self.session(c)
   if c.execute('SELECT 1 FROM lots WHERE id=?',(expected,)).fetchone():return self.send_json({'ok':True,'duplicate':True})
   cur=current(c,'bruta')
   if cur and cur['sha']!=target_hash:fail(409,'A versão atual mudou. Use a Bruta atual e refaça a análise.')
   if cur:original_name,original=cur['name'],cur['blob']
   else:original_name,original=decode_file(body.get('original'),{'.xlsx'})
  if hashlib.sha256(original).hexdigest()!=target_hash:fail(409,'Hash da planilha principal divergente.')
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);dest=root/'target.xlsx';dest.write_bytes(original);check_zip(dest)
   inputs=[];total=len(original)
   for item in sources:
    kind=item.get('kind')
    if kind not in SOURCES:fail(400,'Fonte inválida.')
    name,b=decode_file(item.get('file'),{'.xlsx'} if kind=='4' else {'.xlsx','.xls'})
    total+=len(b)
    if total>90*1024*1024:fail(413,'Lote acima de 90 MB.')
    path=root/('source-'+kind+Path(name).suffix.lower());path.write_bytes(b);check_zip(path);inputs.append((kind,path))
   plan=plan_batch(inputs,dest,today=stamp,decisions=body.get('decisions') or {})
   if plan['manifest']['batch_id']!=expected:fail(409,'A análise no servidor divergiu da prévia. Refaça a análise.')
   written=any(i['status'] in ('NOVO','ATUALIZADO','SÓ REVISÃO') for i in plan['items'])
   baseline=inspect_workbook(dest,'bruta')
   output=None;report=None
   if written:
    out=root/'result.xlsx';apply(plan,out);output=out.read_bytes();report=inspect_workbook(out,'bruta')
   with db(True) as c:
    s=self.session(c)
    if c.execute('SELECT 1 FROM lots WHERE id=?',(expected,)).fetchone():return self.send_json({'ok':True,'duplicate':True})
    cur=current(c,'bruta')
    if cur and cur['sha']!=target_hash:fail(409,'Outra pessoa atualizou a Bruta durante a validação.')
    if not cur:save_version(c,'bruta',original_name,original,baseline)
    id=save_version(c,'bruta','Corregedoria_atualizada_'+stamp.strftime('%d-%m-%Y')+'.xlsx',output,report) if written else None
    time_text=now()
    lot={'id':expected,'period':p,'time':time_text,'user':s['user'],'sources':[k for k,path in inputs],'manifest':plan['manifest'],'items':plan['items']}
    c.execute('INSERT INTO lots VALUES(?,?,?,?,?,?,?)',(expected,p,time_text,s['user'],s['id'],s['ip'],dumps(lot)))
    event(c,s['user'],'commit',expected)
   return self.send_json({'ok':True,'version_id':id})
if __name__=='__main__':
 init()
 server=ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler)
 server.daemon_threads=True
 print('Sincronizador SEI API ready',flush=True)
 server.serve_forever()
