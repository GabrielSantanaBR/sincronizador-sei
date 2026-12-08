"""Synthetic regression fixtures only; no institutional files in the repository."""
import sys, tempfile, unittest
from pathlib import Path
from datetime import date
from zipfile import ZipFile
from openpyxl import Workbook, load_workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'site'))
from sincronizador import TARGET, apply, digest, serial
from regras import plan_batch

def key(n):return f'SEI-999999/{n:06d}/2026'
def main_book(path):
 w=Workbook();s=w.active;s.title='SUPRA';s.append(TARGET)
 for n in range(1,6):
  r=n+1
  s.cell(r,1,key(n));s.cell(r,2,'ORIGEM PRESERVADA');s.cell(r,3,'ASSUNTO PRESERVADO')
  s.cell(r,7,'=1+1');s.cell(r,8,key(n+20));s.cell(r,9,date(2026,1,1));s.cell(r,11,f'{n}ª CPPAD')
  s.cell(r,12,'INSTRUÇÃO');s.cell(r,15,'RESULTADO PRESERVADO');s.cell(r,17,'ANOTAÇÃO PRESERVADA');s.cell(r,18,date(2026,1,2))
  for c in range(1,19):s.cell(r,c).border=__import__('openpyxl').styles.Border()
 s.auto_filter.ref='A1:R6';other=w.create_sheet('SUPIES');other['A1']='NÃO MEXER';other['B1']=date(2026,1,1);other['B1'].number_format='mm/dd/yyyy';w.save(path)
def source(path,kind,rows):
 w=Workbook();s=w.active;s.title='COPPAD' if kind!='DEFOF' else 'DEFOF'
 s.append([f'COMISPD{kind} - 01/12/2026' if kind!='DEFOF' else 'DEFOF'])
 s.append(['Nº DO PROCESSO','ÓRGÃO DE ORIGEM','ASSUNTO','Nº DO PROCESSO INSTAURADO','DATA DE INSTAURAÇÃO','FASE','PREVISÃO DE TÉRMINO','ANOTAÇÕES','CPPAD'])
 if kind=='4':
  from openpyxl.styles import PatternFill
  for c in range(1,10):s.cell(3,c).fill=PatternFill('solid',fgColor='FF0000')
 for row in rows:s.append(row)
 w.save(path)
def row(a,d=None,l='DEFESA',k=None):return [a,'OUTRA ORIGEM','OUTRO ASSUNTO',d,date(2026,11,25),l,date(2026,12,20),'NOVA ANOTAÇÃO',k]
class Rules(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.master=self.p/'master.xlsx';main_book(self.master);self.today=date(2026,12,1)
 def tearDown(self):self.tmp.cleanup()
 def src(self,kind,rows):
  p=self.p/f'{kind}.xlsx';source(p,kind,rows);return (kind,p)
 def test_all_sources_and_priority(self):
  sources=[self.src(str(i),[row(key(i),key(i+20),'INSTRUÇÃO')]) for i in range(1,5)]
  sources.append(self.src('5',[row(key(5),key(25),'INSTRUÇÃO'),row(key(50),key(51),'INSTRUÇÃO')]))
  sources.append(self.src('DEFOF',[row(key(5),key(25),'DEFESA'),row(key(50),key(51),'DEFESA')]))
  old=digest(self.master);p=plan_batch(sources,self.master,self.today)
  self.assertEqual(sum(x['status']=='SUBSTITUÍDO' for x in p['items']),2)
  self.assertEqual(sum(x['status']=='NOVO' for x in p['items']),1)
  self.assertEqual(sum(x['status']=='ATUALIZADO' for x in p['items']),1)
  out=self.p/'result.xlsx';apply(p,out);self.assertEqual(digest(self.master),old)
  b=load_workbook(out);s=b['SUPRA']
  self.assertEqual(s['L6'].value,'DEFESA');self.assertEqual(s['L7'].value,'DEFESA');self.assertEqual(s['K7'].value,'5ª CPPAD')
  self.assertEqual(s['A7'].value,key(51));self.assertEqual(s['H7'].value,key(50))
  self.assertEqual(s['B6'].value,'ORIGEM PRESERVADA');self.assertEqual(s['Q6'].value,'ANOTAÇÃO PRESERVADA');self.assertEqual(s['G6'].value,'=1+1')
  self.assertEqual(s['R6'].number_format,'dd/mm/yyyy');self.assertEqual(s['I7'].number_format,'dd/mm/yyyy')
  self.assertEqual(b['SUPIES']['B1'].number_format,'mm/dd/yyyy')
  with ZipFile(self.master) as z,ZipFile(out) as q:self.assertEqual(z.read('xl/worksheets/sheet2.xml'),q.read('xl/worksheets/sheet2.xml'))
  again=plan_batch(sources,out,self.today)
  self.assertFalse(any(x['status']=='NOVO' for x in again['items']))
 def test_fallback_and_mismatch(self):
  s=self.src('3',[row(' SEI-999999 /000080/2026 ',key(23),'RELATÓRIO'),row(key(4),None)])
  p=plan_batch([s],self.master,self.today);a,b=p['items']
  self.assertEqual((a['destino'],a['pesquisa'],a['status']),(4,'SEI alternativo','ATUALIZADO'))
  self.assertEqual(a['alteracoes'][0]['depois'],'RELATÓRIO FINAL')
  self.assertEqual((b['destino'],b['status']),(5,'CONFLITO'));self.assertTrue(b['avisos'])
  self.assertEqual({x['coluna'] for x in a['alteracoes']},{'L','R'})
 def test_primary_and_secondary_warning(self):
  s=self.src('3',[row(key(3),key(4))])
  a=plan_batch([s],self.master,self.today)['items'][0]
  self.assertEqual((a['destino'],a['status']),(4,'ATUALIZADO'));self.assertTrue(a['avisos']);self.assertEqual(len(a['encontrados']),2)
 def test_duplicate_and_missing_owner(self):
  s=self.src('DEFOF',[row(key(1)),row(key(21)),row(key(99))])
  p=plan_batch([s],self.master,self.today)
  self.assertTrue(all(i['status']=='CONFLITO' for i in p['items']))
 def test_def_of_alone_and_blank(self):
  s=self.src('DEFOF',[row(key(2),None,'DEFESA'),row(key(99),None,'DEFESA','4ª CPPAD')])
  p=plan_batch([s],self.master,self.today)
  self.assertEqual([i['status'] for i in p['items']],['ATUALIZADO','NOVO'])
  s=self.src('DEFOF',[row(key(2),None,None)])
  c=self.src('2',[row(key(2),None,'DEFESA')])
  p=plan_batch([c,s],self.master,self.today)
  self.assertEqual(p['items'][0]['status'],'ATUALIZADO')
  self.assertEqual(p['items'][1]['status'],'SUBSTITUÍDO')
 def test_changed_source_blocked(self):
  s=self.src('1',[row(key(1))]);p=plan_batch([s],self.master,self.today)
  source(s[1],'1',[row(key(1),None,'REEXAME')])
  with self.assertRaises(ValueError):apply(p,self.p/'result.xlsx')

 def test_fourth_last_separator_and_missing_separator(self):
  k,p=self.src('4',[row(key(4),key(24),'DEFESA')])
  w=load_workbook(p);s=w.active
  from openpyxl.styles import PatternFill
  for c in range(1,10):s.cell(5,c).fill=PatternFill('solid',fgColor='FF0000')
  s.append(row(key(4),key(24),'INSTRUÇÃO'));w.save(p)
  plan=plan_batch([(k,p)],self.master,self.today)
  self.assertEqual([x['origem'] for x in plan['items']],[6])
  w=load_workbook(p);s=w.active
  for r in (3,5):
   for c in range(1,10):s.cell(r,c).fill=PatternFill()
  w.save(p)
  with self.assertRaisesRegex(ValueError,'separador vermelho'):plan_batch([(k,p)],self.master,self.today)
 def test_old_def_of_does_not_override_new_batch(self):
  w=load_workbook(self.master);s=w['SUPRA'];s['Q3']='DEFOF';s['L3']='FINALIZADO';w.save(self.master)
  a=plan_batch([self.src('2',[row(key(2),key(22),'INSTRUÇÃO')])],self.master,self.today)['items'][0]
  self.assertEqual(a['status'],'ATUALIZADO')
  self.assertEqual(next(x['depois'] for x in a['alteracoes'] if x['coluna']=='L'),'INSTRUÇÃO')
  self.assertTrue(a['avisos'])
 def test_missing_data_and_duplicate_date(self):
  w=load_workbook(self.master);s=w['SUPRA'];s['K3']=None;s['H3']=None;s['I3']=None
  s['A7']=key(1);s['K7']='1ª CPPAD';s['I7']=date(2026,10,1);w.save(self.master)
  a=plan_batch([self.src('2',[row(key(2),key(22))])],self.master,self.today)['items'][0]
  self.assertEqual({x['coluna'] for x in a['alteracoes']},{'H','I','K','L','R'})
  r=row(key(1));r[4]=date(2026,1,1)
  a=plan_batch([self.src('1',[r])],self.master,self.today)['items'][0]
  self.assertEqual(a['destino'],2);self.assertTrue(a['avisos'])
 def test_commission_closed_is_not_pad_closed(self):
  a=plan_batch([self.src('4',[row(key(4),key(24),'finalizado Comissão')])],self.master,self.today)['items'][0]
  self.assertEqual(a['status'],'SÓ REVISÃO');self.assertEqual([x['coluna'] for x in a['alteracoes']],['R']);self.assertTrue(a['avisos'])
  a=plan_batch([self.src('4',[row(key(99),key(98),'finalizado Comissão')])],self.master,self.today)['items'][0]
  self.assertEqual(a['status'],'CONFLITO')
 def test_new_fourth_roles(self):
  a=plan_batch([self.src('4',[row(key(99),key(98),'INSTRUÇÃO')])],self.master,self.today)['items'][0]
  self.assertEqual({x['coluna']:x['depois'] for x in a['alteracoes']}['A'],key(99))
  self.assertEqual({x['coluna']:x['depois'] for x in a['alteracoes']}['H'],key(98))

 def test_fourth_footnotes_and_manifest(self):
  k,p=self.src('4',[row(key(4),key(24),'INSTRUÇÃO'),row('[12 sindicância] vide abaixo',key(97),'INSTRUÇÃO')])
  w=load_workbook(p);s=w.active
  s.append(['Ref. 4 Sind ->','lista de referências'])
  s.append(['[12 sindicância] vide abaixo','lista de referências'])
  w.save(p)
  plan=plan_batch([(k,p)],self.master,self.today)
  self.assertEqual(len(plan['items']),2)
  self.assertEqual(plan['items'][1]['status'],'CONFLITO')
  self.assertEqual(plan['manifest']['target_sha256'],digest(self.master))
  self.assertEqual(plan['manifest']['source_sha256'],{'4':digest(p)})
  self.assertEqual(plan['manifest']['batch_id'],plan_batch([(k,p)],self.master,self.today)['manifest']['batch_id'])

 def test_two_commissions_cannot_claim_empty_owner(self):
  w=load_workbook(self.master);s=w['SUPRA'];s['K3']=None;w.save(self.master)
  plan=plan_batch([self.src('2',[row(key(2))]),self.src('3',[row(key(2))])],self.master,self.today)
  self.assertTrue(all(x['status']=='CONFLITO' for x in plan['items']))
 def test_same_day_noop_and_missing_identifier(self):
  s=self.src('2',[row(key(2),key(22),'INSTRUÇÃO')])
  plan=plan_batch([s],self.master,self.today)
  out=self.p/'result.xlsx';apply(plan,out)
  again=plan_batch([s],out,self.today)['items'][0]
  self.assertEqual(again['status'],'SEM ALTERAÇÃO');self.assertEqual(again['alteracoes'],[])
  s=self.src('2',[row(None,None,'DEFESA')])
  self.assertEqual(plan_batch([s],out,self.today)['items'][0]['status'],'CONFLITO')
 def test_blocked_insert_does_not_leave_gap(self):
  plan=plan_batch([self.src('4',[row(key(99),key(98),'finalizado Comissão'),row(key(97),key(96),'DEFESA')])],self.master,self.today)
  self.assertEqual(plan['items'][0]['status'],'CONFLITO')
  self.assertIsNone(plan['items'][0]['destino'])
  self.assertEqual(plan['items'][1]['destino'],7)
  out=self.p/'result.xlsx';apply(plan,out)
  self.assertEqual(load_workbook(out)['SUPRA']['A7'].value,key(97))

 def test_unknown_phase_and_formula_guard(self):
  a=plan_batch([self.src('2',[row(key(2),key(22),'DEMISSÃO')])],self.master,self.today)['items'][0]
  self.assertEqual(a['status'],'CONFLITO');self.assertEqual(a['alteracoes'],[])
  w=load_workbook(self.master);s=w['SUPRA'];s['L3']='="INSTRUÇÃO"';w.save(self.master)
  a=plan_batch([self.src('2',[row(key(2),key(22),'DEFESA')])],self.master,self.today)['items'][0]
  self.assertEqual(a['status'],'CONFLITO');self.assertEqual(a['alteracoes'],[])

 def test_group_references_and_snapshot(self):
  k,p=self.src('4',[row(key(4),key(24),'INSTRUÇÃO'),row('[2 sindicância] vide abaixo',key(97),'finalizado Comissão')])
  w=load_workbook(p);s=w.active;s.append(['[2 sindicância] vide abaixo',key(4)+', '+key(99)]);w.save(p)
  plan=plan_batch([(k,p)],self.master,self.today)
  g=plan['items'][1]['grupo'];self.assertTrue(g['completo']);self.assertEqual(g['referencias'][0]['linhas'],[5]);self.assertEqual(g['referencias'][1]['linhas'],[])
  self.assertEqual(plan['items'][1]['status'],'CONFLITO');self.assertEqual(plan['snapshot']['total'],5)
 def test_explicit_duplicate_choice(self):
  w=load_workbook(self.master);s=w['SUPRA'];s['A7']=key(2);s['K7']='2ª CPPAD';s['I7']=date(2026,1,1);w.save(self.master)
  sources=[self.src('2',[row(key(2),None,'DEFESA')])]
  p=plan_batch(sources,self.master,self.today);self.assertEqual(p['items'][0]['status'],'CONFLITO')
  p=plan_batch(sources,self.master,self.today,{'2:3':{'linha':3,'justificativa':'Conferido na origem'}})
  self.assertEqual(p['items'][0]['destino'],3);self.assertEqual(p['items'][0]['decisao']['linha'],3)
  with self.assertRaises(ValueError):plan_batch(sources,self.master,self.today,{'2:3':{'linha':4,'justificativa':'Conferido na origem'}})

if __name__=='__main__':unittest.main()
