"""HTTP API integration with synthetic records, no institutional data."""
import base64,http.client,json,os,tempfile,threading,unittest,sys
from pathlib import Path
from datetime import date
from openpyxl import load_workbook
from test_rules import main_book,source,row,key
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import serve
from regras import plan_batch
class Server(unittest.TestCase):
 def test_private_archive_and_commit(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);serve.DATA=root/'db';serve.ORIGIN='https://test.example';pw='synthetic-password-123'
   serve.USERS={n:{'salt':'a'*32,'hash':serve.phash(pw,'a'*32),'role':role} for n,role in [('admin','admin'),('operator','operator')]}
   serve.init()
   srv=serve.ThreadingHTTPServer(('127.0.0.1',0),serve.Handler)
   threading.Thread(target=srv.serve_forever,daemon=True).start()
   def call(path,body=None,cookie='',origin=serve.ORIGIN):
    conn=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=30)
    headers={'Cookie':cookie}
    if body is not None:headers.update({'Origin':origin,'Content-Type':'application/json'})
    conn.request('GET' if body is None else 'POST',path,body=json.dumps(body) if body is not None else None,headers=headers)
    r=conn.getresponse();raw=r.read();ck=r.getheader('Set-Cookie','').split(';')[0];status=r.status
    conn.close()
    return status,json.loads(raw) if path!='/api/file' and not path.startswith('/api/file/') else raw,ck
   def file(p):return {'name':p.name,'data':base64.b64encode(p.read_bytes()).decode()}
   try:
    self.assertEqual(call('/health')[0],200)
    self.assertEqual(call('/api/archive')[0],401)
    self.assertEqual(call('/api/file/'+'a'*32)[0],401)
    self.assertEqual(call('/api/login',{'user':'admin','password':pw},origin='https://evil.example')[0],403)
    self.assertEqual(call('/api/login',{'user':'admin','password':'bad'})[0],401)
    status,s,admin=call('/api/login',{'user':'admin','password':pw});self.assertEqual(status,200);self.assertEqual(s['role'],'admin')
    status,s,operator=call('/api/login',{'user':'operator','password':pw});self.assertEqual(status,200);self.assertEqual(s['role'],'operator')
    self.assertEqual(call('/api/reset-periods',{},operator)[0],403)
    self.assertEqual(call('/api/reset-archive',{},operator)[0],403)
    target=root/'master.xlsx';main_book(target)
    first=call('/api/version',{'kind':'bruta','expected':None,'file':file(target)},admin)
    self.assertEqual(first[0],200,first[1])
    state=call('/api/archive',cookie=operator)[1];self.assertEqual(len(state['bruta']),1)
    self.assertEqual(call('/api/file/'+state['bruta'][0]['id'],cookie=operator)[1],target.read_bytes())
    self.assertEqual(call('/api/version',{'kind':'bruta','expected':None,'file':file(target)},admin)[0],409)
    c=root/'5.xlsx';source(c,'5',[row(key(5),key(25),'DEFESA'),row(key(50),key(51),'INSTRUÇÃO')])
    stamp=date(2026,12,8);plan=plan_batch([('5',c)],target,today=stamp)
    body={'batch_id':plan['manifest']['batch_id'],'target_sha256':plan['manifest']['target_sha256'],'date':stamp.isoformat(),'period':stamp.isoformat(),'sources':[{'kind':'5','file':file(c)}],'decisions':{},'acknowledge_warnings':True}
    result=call('/api/commit',body,operator);self.assertEqual(result[0],200,result[1])
    st=call('/api/archive',cookie=admin)[1];self.assertEqual(len(st['bruta']),2);self.assertEqual(len(st['lotes']),1)
    self.assertEqual(call('/api/commit',body,operator)[1].get('duplicate'),True)
    self.assertEqual(call('/api/history',cookie=admin)[1][0]['user'],'operator')
    self.assertEqual(call('/api/reset-periods',{},admin)[0],200)
    self.assertEqual(len(call('/api/archive',cookie=admin)[1]['bruta']),2)
    current=st['bruta'][0]['hash'];new=root/'new.xlsx';latest=root/'latest.xlsx';latest.write_bytes(call('/api/file/'+st['bruta'][0]['id'],cookie=admin)[1]);w=load_workbook(latest);w['SUPRA']['B2']='Nova unidade';w.save(new)
    self.assertEqual(call('/api/version',{'kind':'bruta','expected':current,'file':file(new)},admin)[0],200)
    st=call('/api/archive',cookie=admin)[1];self.assertEqual(len(st['bruta']),2);self.assertEqual(st['bruta'][0]['name'],'new.xlsx');self.assertEqual(len(st['lotes']),0)
    self.assertGreater(len(call('/api/events',cookie=admin)[1]),3)
    self.assertEqual(call('/api/events',cookie=operator)[0],403)
    self.assertEqual(call('/api/control',cookie=operator)[0],200)
    result=call('/api/processes',{'query':'','filter':'','offset':0},operator);self.assertEqual(result[0],200,result[1]);self.assertGreater(result[1]['total'],0)
    item=result[1]['items'][0];self.assertEqual(call('/api/process',{'row':item['row'],'version':result[1]['version']},operator)[0],200)
    result=call('/api/compare',{'file':file(target)},operator);self.assertEqual(result[0],200,result[1]);self.assertTrue(result[1]['blocked'])
    self.assertEqual(call('/api/recoveries',cookie=operator)[0],403)
    checkpoints=call('/api/recoveries',cookie=admin)[1];self.assertGreater(len(checkpoints),0)
    self.assertEqual(call('/api/restore-version',{'id':checkpoints[0]['id'],'expected':'invalid','reason':'Teste de concorrência'},admin)[0],409)
    self.assertEqual(call('/api/restore-version',{'id':checkpoints[0]['id'],'expected':st['bruta'][0]['hash'],'reason':'Teste de recuperação'},admin)[0],200)
    self.assertEqual(call('/api/logout',{},operator)[0],200)
    self.assertEqual(call('/api/archive',cookie=operator)[0],401)
   finally:srv.shutdown();srv.server_close()
 def test_credential_rotation_is_one_time_and_preserves_archive(self):
  import hashlib
  original=(serve.DATA,serve.ORIGIN,serve.USERS,serve.CREDENTIAL_ROTATION)
  try:
   with tempfile.TemporaryDirectory() as d:
    serve.DATA=Path(d)/'db';serve.ORIGIN='https://test.example'
    name='admin';salt='a'*32;old_hash=serve.phash('old-synthetic-password',salt)
    serve.USERS={name:{'salt':salt,'hash':old_hash,'role':'admin'}}
    serve.CREDENTIAL_ROTATION=''
    serve.init()
    with serve.db(True) as c:
     c.execute("INSERT INTO sessions VALUES(?,?,?,?,?,?,?,NULL)",('test-token','test-session',name,1,serve.now(),9999999999,'127.0.0.1'))
     c.execute("INSERT INTO versions VALUES(?,?,?,?,?,?,?)",('test-version','bruta','a'*64,'test.xlsx',serve.now(),b'original','{}'))
    new_salt='b'*32;new_hash=serve.phash('new-synthetic-password',new_salt)
    serve.USERS={name:{'salt':new_salt,'hash':new_hash,'role':'admin'}}
    serve.CREDENTIAL_ROTATION='test-rotation-1'
    serve.init()
    with serve.db(True) as c:
     self.assertEqual(c.execute('SELECT hash FROM users WHERE name=?',(name,)).fetchone()['hash'],new_hash)
     self.assertIsNotNone(c.execute('SELECT ended FROM sessions WHERE id=?',('test-session',)).fetchone()['ended'])
     self.assertEqual(c.execute('SELECT blob FROM versions').fetchone()['blob'],b'original')
     c.execute("UPDATE users SET hash=? WHERE name=?",('c'*64,name))
    serve.init()
    with serve.db() as c:
     self.assertEqual(c.execute('SELECT hash FROM users').fetchone()['hash'],'c'*64)
     self.assertEqual(c.execute('SELECT count(*) FROM credential_rotations').fetchone()[0],1)
  finally:serve.DATA,serve.ORIGIN,serve.USERS,serve.CREDENTIAL_ROTATION=original
if __name__=='__main__':unittest.main()
