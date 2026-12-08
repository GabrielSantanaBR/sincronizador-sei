"""Report regressions use synthetic data only."""
import sys,tempfile,unittest
from pathlib import Path
from openpyxl import Workbook,load_workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'site'))
from indicadores import inspect_workbook,REFINED
from test_rules import main_book
class Reports(unittest.TestCase):
 def test_bruta(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bruta.xlsx';main_book(p)
   a=inspect_workbook(p,'bruta');self.assertEqual(a['tabs'][0]['total'],5)
   self.assertEqual(a['tabs'][0]['fields'][10]['values']['1ª CPPAD'],1)
   with self.assertRaises(ValueError):inspect_workbook(p,'refinada')
 def test_refinada(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'refinada.xlsx';w=Workbook();w.remove(w.active)
   for name in REFINED:
    s=w.create_sheet(name);s.append([name,'Indicador']);s.append(['JANEIRO',2]);s.append(['FEVEREIRO',None]);s.append(['Total',2])
   w.save(p);a=inspect_workbook(p,'refinada');self.assertEqual(len(a['tabs']),12)
   self.assertEqual(a['tabs'][0]['rows'],[['JANEIRO',2],['FEVEREIRO',None],['Total',2]])
 def test_audit_coordinates_and_formula(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bruta.xlsx';main_book(p);w=load_workbook(p);s=w['SUPRA'];s['R2']=None;s['P2']='=IF(1=1,"","x")';s['B3']='-';s['A8']=None;s['B8']='Unidade';w.save(p)
   a=inspect_workbook(p,'bruta')['tabs'][0]['auditoria'];by={i['celula']:i for i in a['issues']}
   self.assertEqual(by['R2']['tipo'],'Vazio');self.assertTrue(by['R2']['data'])
   self.assertEqual(by['P2']['tipo'],'Fórmula sem valor disponível')
   self.assertEqual(by['B3']['tipo'],'Marcador de ausência')
   self.assertEqual(by['A8']['nivel'],'Prioritário')
 def test_audit_refined_zero_is_not_missing(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'refinada.xlsx';w=Workbook();w.remove(w.active)
   for name in REFINED:
    s=w.create_sheet(name);s.append([name,'Indicador','DATA DE REVISAO']);s.append(['JANEIRO',0,None]);s.append(['FEVEREIRO',None,0]);s.append(['Total',None,None])
   w.save(p);a=inspect_workbook(p,'refinada')['tabs'][0]['auditoria'];by={i['celula']:i for i in a['issues']}
   self.assertNotIn('B2',by);self.assertIn('B3',by);self.assertTrue(by['C2']['data'])
if __name__=='__main__':unittest.main()
