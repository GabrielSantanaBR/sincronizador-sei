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
if __name__=='__main__':unittest.main()
