import sys,tempfile,unittest
from pathlib import Path
from datetime import date
from openpyxl import load_workbook
from test_rules import main_book
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'site'))
from controle import compare,dashboard
class Control(unittest.TestCase):
 def test_compare(self):
  with tempfile.TemporaryDirectory() as d:
   a=Path(d)/'a.xlsx';b=Path(d)/'b.xlsx';main_book(a)
   r=compare(a,a);self.assertFalse(r['blocked']);self.assertFalse(r['changes'])
   w=load_workbook(a);s=w['SUPRA'];s['A6']=None;s['H6']=None;w.save(b)
   r=compare(a,b);self.assertTrue(r['blocked']);self.assertTrue(r['missing'])
   w=load_workbook(a);s=w['SUPRA'];s['G6']='=9+9';w.save(b)
   r=compare(a,b);self.assertTrue(r['blocked']);self.assertTrue(any(x['type']=='fórmula alterada' for x in r['changes']))
   r=dashboard(a,2026,date(2026,12,9));self.assertGreater(r['total'],0);self.assertEqual(len(r['refined_preview']),60)
if __name__=='__main__':unittest.main()
