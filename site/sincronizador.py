"""Sincronizador local: leitura XLS/XLSX e alterações restritas no pacote XLSX."""
from pathlib import Path
from zipfile import ZipFile
from collections import defaultdict, Counter
from datetime import date, datetime, timedelta
import re, hashlib, os, tempfile, json, shutil, copy, csv
from lxml import etree as ET

NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
RNS='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
Q=lambda x:f'{{{NS}}}{x}'
SOURCE=['Nº DO PROCESSO','ÓRGÃO DE ORIGEM','ASSUNTO','Nº PROCESSO ORIGINAL','DATA DE INSTAURAÇÃO','FASE','PROPOSTA COMISSÃO','ANOTAÇÕES','PREVISÃO DE TÉRMINO']
TARGET=['Nº DO PROCESSO','UNIDADE DE ORIGEM','ASSUNTO','TIPO DE INFRAÇÃO','INSTAURAÇÃO DO JAD','JAD POSITIVO/NEGATIVO','PRESCRIÇÃO','Nº PROCESSO INSTAURADO/RELACIONADO','DATA DE INSTAURAÇÃO DE PAD','PAUSA DE 110 DIAS (Prescrição)','CPPAD','FASE','PROPOSTA CPPAD','PROPOSTA COOPAD','RESULTADO DO PAD','DATA DE CONCLUSÃO DO PAD','ANOTAÇÕES','DATA DE REVISÃO']
MAP={1:'B',2:'C',4:'I',5:'L',6:'M',7:'Q'}
LABEL=dict(zip('ABCDEFGHIJKLMNOPQR',TARGET))
BLANK=lambda v:v is None or isinstance(v,str) and not v.strip()
def norm(v):return re.sub(r'[\s\u200b\ufeff]+','',str(v or '')).upper()
def header(v):return ' '.join(str(v or '').split()).upper()
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def xml(b):return ET.fromstring(b,ET.XMLParser(resolve_entities=False,no_network=True,remove_blank_text=False))
def serialize(t):return ET.tostring(t,encoding='UTF-8',xml_declaration=True,standalone=True)
def serial(d):return (d-date(1899,12,30)).days
def dateval(v):
 if isinstance(v,datetime):return serial(v.date())
 if isinstance(v,date):return serial(v)
 if isinstance(v,(int,float)) and not isinstance(v,bool) and 1<=v<=100000:return int(v)
 if isinstance(v,str):
  for fmt in ('%d/%m/%Y','%Y-%m-%d','%d-%m-%Y','%d/%m/%y'):
   try:return serial(datetime.strptime(v.strip(),fmt).date())
   except ValueError:pass
 raise ValueError('data de instauração inválida')
def valid_key(k):return bool(re.fullmatch(r'(?:SEI-)?[A-Z0-9]+(?:[-/][A-Z0-9]+)+/\d{4}',k))
def colnum(c):
 n=0
 for x in c:n=n*26+ord(x)-64
 return n

def col(c):return re.match('[A-Z]+',c.get('r')).group()
class Book:
 def __init__(self,p,sheet):
  self.p=Path(p); self.z=ZipFile(p)
  infos=self.z.infolist()
  if len(infos)>3000 or sum(i.file_size for i in infos)>150*1024*1024 or len({i.filename for i in infos})!=len(infos):
   self.z.close();raise ValueError('Arquivo XLSX excede limites de segurança ou possui componentes duplicados.')
  self.w=xml(self.z.read('xl/workbook.xml'))
  sheets=self.w.find(Q('sheets')); matches=[(i,x) for i,x in enumerate(sheets) if x.get('name').upper()==sheet.upper()]
  if len(matches)!=1:raise ValueError(f'Aba {sheet} não encontrada ou ambígua.')
  self.idx, sh=matches[0]; rid=sh.get(f'{{{RNS}}}id')
  rel=xml(self.z.read('xl/_rels/workbook.xml.rels')); target=next(x.get('Target') for x in rel if x.get('Id')==rid)
  import posixpath
  self.part=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
  self.root=xml(self.z.read(self.part)); self.data=self.root.find(Q('sheetData'))
  self.rows={int(r.get('r')):r for r in self.data.findall(Q('row'))}
  self.ss=[]
  if 'xl/sharedStrings.xml' in self.z.namelist():
   for si in xml(self.z.read('xl/sharedStrings.xml')):
    self.ss.append(''.join(t.text or '' for t in si.xpath('./m:t|./m:r/m:t',namespaces={'m':NS})))
  pr=self.w.find(Q('workbookPr')); self.date1904=pr is not None and pr.get('date1904') in ('1','true')
 def close(self):self.z.close()
 def cells(self,r):return {col(c):c for c in self.rows[r].findall(Q('c'))} if r in self.rows else {}
 def value(self,c):
  if c is None:return None
  typ=c.get('t'); v=c.findtext(Q('v'))
  if typ=='inlineStr':return ''.join(t.text or '' for t in c.xpath('./m:is/m:t|./m:is/m:r/m:t',namespaces={'m':NS}))
  if v is None:return None
  if typ=='s':return self.ss[int(v)]
  if typ in ('str','e','d'):return v
  if typ=='b':return v=='1'
  try:return int(v)
  except ValueError:
   try:return float(v)
   except ValueError:return v
 def get(self,r,c):return self.value(self.cells(r).get(c))
 def hascontent(self,r):return any(c.find(Q('f')) is not None or not BLANK(self.value(c)) for c in self.cells(r).values())
 def isformula(self,r,c):
  a=self.cells(r).get(c);return a is not None and a.find(Q('f')) is not None

# Cabeçalhos homologados: campos opcionais ausentes permanecem vazios.
ALIASES={0:('Nº DO PROCESSO',),1:('ÓRGÃO DE ORIGEM',),2:('ASSUNTO',),3:('Nº PROCESSO ORIGINAL','Nº DO PROCESSO INSTAURADO'),4:('DATA DE INSTAURAÇÃO',),5:('FASE',),6:('PROPOSTA COMISSÃO',),7:('ANOTAÇÕES',)}
def source_columns(headers):
 normalized=[header(v) for v in headers]; result={}
 for i,names in ALIASES.items():
  hits=[j for j,h in enumerate(normalized) if h in names]
  if len(hits)>1 or (not hits and i in (0,1,2,3,4,5)):raise ValueError('Cabeçalho ausente ou duplicado: '+names[0])
  if hits:result[i]=hits[0]
 return result

def read_source(p):
 p=Path(p); rows=[]
 if p.suffix.lower()=='.xls':
  import xlrd
  b=xlrd.open_workbook(str(p),on_demand=True)
  try:
   sh=b.sheet_by_name('COPPAD'); mapping=source_columns(sh.row_values(1))
   for r in range(2,sh.nrows):
    vals=[None]*9
    for i,j in mapping.items():
     cell=sh.cell(r,j); v=cell.value
     if cell.ctype==xlrd.XL_CELL_ERROR:raise ValueError(f'Erro Excel na origem: linha {r+1}, coluna {j+1}.')
     if i==4 and cell.ctype==xlrd.XL_CELL_DATE:v=xlrd.xldate_as_datetime(v,b.datemode).date()
     elif i==4 and isinstance(v,(float,int)) and v and b.datemode:v+=1462
     vals[i]=v
    if any(not BLANK(v) for v in vals):rows.append((r+1,vals))
  finally:b.release_resources()
 elif p.suffix.lower()=='.xlsx':
  b=Book(p,'COPPAD')
  try:
   cols=sorted(b.cells(2),key=colnum); mapping=source_columns([b.get(2,c) for c in cols])
   for r in sorted(b.rows):
    if r<=2:continue
    vals=[None]*9
    for i,j in mapping.items():
     c=cols[j]; x=b.cells(r).get(c)
     if x is not None and (x.get('t')=='e' or x.find(Q('f')) is not None):raise ValueError(f'Fórmula ou erro na origem, linha {r}, coluna {c}. Use valores simples.')
     vals[i]=b.get(r,c)
    if b.date1904 and isinstance(vals[4],(int,float)):vals[4]+=1462
    if any(not BLANK(v) for v in vals):rows.append((r,vals))
  finally:b.close()
 else:raise ValueError('Origem deve ser XLS ou XLSX.')
 return rows

def equivalent(a,b,c):
 if c=='I':
  try:return dateval(a)==dateval(b)
  except ValueError:pass
 return ' '.join(str(a if a is not None else '').split()).casefold()==' '.join(str(b if b is not None else '').split()).casefold()

def plan(source,dest,rows=None,today=None):
 if Path(source).resolve()==Path(dest).resolve():raise ValueError('Origem e destino devem ser diferentes.')
 shash,dhash=digest(source),digest(dest)
 rows=read_source(source) if rows is None else rows
 b=Book(dest,'SUPRA'); result=[]; today=today or date.today()
 try:
  if b.date1904:raise ValueError('Destino com calendário 1904 não suportado.')
  if [header(b.get(1,c)) for c in 'ABCDEFGHIJKLMNOPQR']!=list(map(header,TARGET)):raise ValueError('Estrutura SUPRA mudou. Nenhuma alteração permitida.')
  if b.root.find(Q('sheetProtection')) is not None or b.root.find(Q('tableParts')) is not None or b.root.find(Q('mergeCells')) is not None:raise ValueError('Aba com proteção, tabela ou mesclagem: revisão técnica necessária.')
  idx=defaultdict(set); last=1
  for r in sorted(b.rows):
   if r<=1:continue
   if b.hascontent(r):last=r
   for c in 'AH':
    k=norm(b.get(r,c))
    if k:idx[k].add(r)
  counts=Counter(k for _,v in rows for k in set([norm(v[0]),norm(v[3])]) if k)
  proposed=set(); nextrow=last+1
  for sr,v in rows:
   a,d=norm(v[0]),norm(v[3]); item={'origem':sr,'sei':a,'alternativo':d,'destino':None,'status':'CONFLITO','motivo':'','alteracoes':[]}
   result.append(item)
   try:
    if not (a or d) or (a and not valid_key(a)) or (d and not valid_key(d)):raise ValueError('SEI ausente ou formato inválido.')
    if any(counts[k]>1 for k in {a,d}-{''}):raise ValueError('SEI repetido na origem.')
    p=idx.get(a,set()); q=idx.get(d,set()) if d else set()
    if len(p)>1 or (not p and len(q)>1):raise ValueError('SEI pesquisado identifica mais de uma linha no destino.')
    if p and q and not p.issubset(q):raise ValueError('Os dois SEIs apontam para linhas diferentes.')
    found=p or q; existing=bool(found); r=next(iter(found)) if existing else nextrow
    if r in proposed:raise ValueError('Outra linha de origem já aponta para este registro.')
    old={c:b.get(r,c) if existing else None for c in 'ABCDEFGHIJKLMNOPQR'}
    changes={}; ids={norm(old[c]) for c in 'AH'}-{''}
    if existing:
     missing={a,d}-{''}-ids
     if missing:
      if len(missing)>1 or len(ids)>=2:raise ValueError('SEI adicional diverge dos identificadores existentes; conferir manualmente.')
      free=next((c for c in 'AH' if BLANK(old[c])),None)
      if not free:raise ValueError('Não há campo livre para o SEI adicional.')
      changes[free]=next(iter(missing))
    else:
     changes['A']=d or a
     if a and d and d!=a:changes['H']=a
    for i,c in MAP.items():
     val=v[i]
     if BLANK(val):continue
     if c=='I':val=dateval(val)
     else:val=str(val).strip()
     if c=='L' and header(old[c])=='FINALIZADO' and header(val)!='FINALIZADO':raise ValueError('Processo já finalizado no destino; revisar divergência de fase manualmente.')
     if c=='L' and header(old[c])=='RELATÓRIO FINAL' and header(val)=='RELATÓRIO':continue
     if c=='Q' and not BLANK(old[c]):
      if equivalent(old[c],val,c) or val.casefold() in str(old[c]).casefold():continue
      val=str(old[c])+'\n'+val
     if not equivalent(old[c],val,c):changes[c]=val
    for c in list(changes)+['R']:
     if existing and b.isformula(r,c):raise ValueError(f'Célula {c}{r} contém fórmula protegida pela importação.')
    status='NOVO' if not existing else ('ATUALIZADO' if changes else 'SÓ REVISÃO')
    changes['R']=serial(today)
    item.update(destino=r,status=status,motivo='SEI principal' if p else ('SEI alternativo' if q else 'novo registro'),alteracoes=[{'coluna':c,'campo':LABEL[c],'antes':old[c],'depois':value} for c,value in changes.items()])
    proposed.add(r)
    if not existing:nextrow+=1
   except ValueError as e:item['motivo']=str(e)
  destinations=defaultdict(list)
  for item in result:
   for key in ([item['sei']] if idx.get(item['sei']) else [item['alternativo']]):
    for r in idx.get(key,set()):
     if item not in destinations[r]:destinations[r].append(item)
  for r,items in destinations.items():
   if len(items)>1:
    for item in items:item.update(status='CONFLITO',motivo='Mais de uma linha da origem aponta para o mesmo registro.',alteracoes=[],destino=None)
 finally:b.close()
 if digest(source)!=shash or digest(dest)!=dhash:raise ValueError('Arquivos mudaram durante a leitura. Analise novamente.')
 return {'source':str(source),'dest':str(dest),'source_hash':shash,'dest_hash':dhash,'last':last,'items':result,'date':today.isoformat()}

def write_cell(b,r,c,value,style=None):
 row=b.rows.get(r)
 if row is None:
  row=ET.Element(Q('row'),r=str(r)); b.data.append(row);b.rows[r]=row
 cell=b.cells(r).get(c)
 if cell is None:
  cell=ET.Element(Q('c'),r=f'{c}{r}')
  following=next((x for x in row.findall(Q('c')) if colnum(col(x))>colnum(c)),None)
  if following is None:row.append(cell)
  else:row.insert(row.index(following),cell)
 if cell.find(Q('f')) is not None:raise ValueError('Tentativa de modificar fórmula.')
 if style is not None:cell.set('s',style)
 for x in list(cell):
  if x.tag in (Q('v'),Q('is')):cell.remove(x)
 if isinstance(value,(int,float)):
  cell.attrib.pop('t',None);ET.SubElement(cell,Q('v')).text=str(value)
 else:
  cell.set('t','inlineStr');t=ET.SubElement(ET.SubElement(cell,Q('is')),Q('t'));t.text=str(value)
  if str(value)!=str(value).strip():t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')

def brazilian_styles(raw):
 # Preserve all existing style indices, fonts, borders and fills.
 root=xml(raw); formats=root.find(Q('numFmts'))
 if formats is None:
  formats=ET.Element(Q('numFmts'),count='0');root.insert(0,formats)
 code='dd/mm/yyyy'
 used={int(x.get('numFmtId','0')) for x in root.xpath('.//m:xf|.//m:numFmt',namespaces={'m':NS})}
 fmt=next((int(x.get('numFmtId')) for x in formats if x.get('formatCode')==code),None)
 if fmt is None:
  fmt=max({163}|used)+1;ET.SubElement(formats,Q('numFmt'),numFmtId=str(fmt),formatCode=code)
 formats.set('count',str(len(formats)))
 xfs=root.find(Q('cellXfs'))
 # Existing style indices are immutable, including other worksheets.
 def date_style(style):
  index=int(style or '0');original=xfs[index]
  if original.get('numFmtId')==str(fmt):return str(index)
  clone=copy.deepcopy(original);clone.set('numFmtId',str(fmt));clone.set('applyNumberFormat','1')
  for j,xf in enumerate(xfs):
   if ET.tostring(xf)==ET.tostring(clone):return str(j)
  xfs.append(clone);xfs.set('count',str(len(xfs)));return str(len(xfs)-1)
 return root,date_style,fmt

def apply(p,output):
 out=Path(output); src=Path(p['source']); dest=Path(p['dest'])
 if out.suffix.lower()!='.xlsx' or out.exists() or out.resolve() in (src.resolve(),dest.resolve()):raise ValueError('Escolha um arquivo XLSX novo, sem sobrescrever arquivos existentes.')
 if digest(src)!=p['source_hash'] or digest(dest)!=p['dest_hash']:raise ValueError('Arquivos alterados após a prévia. Faça nova análise.')
 if any(digest(path)!=h for path,h in p.get('sources',{}).items()):raise ValueError('Uma fonte mudou após a prévia.')
 items=sorted((i for i in p['items'] if i['status'] in ('NOVO','ATUALIZADO','SÓ REVISÃO')),key=lambda i:i.get('tipo')=='DEFOF')
 if not items:raise ValueError('Nenhum registro válido para importar.')
 b=Book(dest,'SUPRA'); tmp=None
 try:
  template=next((r for r in sorted(b.rows,reverse=True) if r>1 and all(c in b.cells(r) for c in 'ABCDEFGHIJKLMNOPQR') and not BLANK(b.get(r,'A')) and not BLANK(b.get(r,'I'))),None)
  if template is None:raise ValueError('Não foi possível localizar uma linha de formatação de referência.')
  styles={c:x.get('s','0') for c,x in b.cells(template).items() if c in set('ABCDEFGHIJKLMNOPQR')}
  rev=next((r for r in sorted(b.rows,reverse=True) if isinstance(b.get(r,'R'),(int,float)) and b.cells(r).get('R') is not None),None)
  if rev:styles['R']=b.cells(rev)['R'].get('s','0')
  style_root,date_style,br_fmt=brazilian_styles(b.z.read('xl/styles.xml'))
  new=[]
  for item in items:
   r=item['destino']; fresh=item['status']=='NOVO'
   if fresh:
    if b.hascontent(r):raise ValueError(f'Linha {r} já contém dados; operação bloqueada.')
    new.append(r)
    row=b.rows.get(r)
    if row is None:row=ET.SubElement(b.data,Q('row'),r=str(r));b.rows[r]=row
    for c in 'ABCDEFGHIJKLMNOPQR':
     ce=b.cells(r).get(c)
     if ce is None:ce=ET.SubElement(row,Q('c'),r=f'{c}{r}')
     ce.set('s',styles[c])
    for ce in sorted(row.findall(Q('c')),key=lambda x:colnum(col(x))):row.remove(ce);row.append(ce)
   for change in item['alteracoes']:
    c=change['coluna']; current=b.cells(r).get(c)
    style=styles[c] if fresh or current is None or (c in ('I','R') and BLANK(b.value(current))) else None
    if c in ('I','R'):
     style=date_style(style if style is not None else current.get('s','0') if current is not None else styles[c])
    write_cell(b,r,c,change['depois'],style)
  if new:
   end=max(new); dim=b.root.find(Q('dimension'))
   if dim is not None:
    m=re.fullmatch(r'([A-Z]+\d+):([A-Z]+)(\d+)',dim.get('ref',''))
    if not m:raise ValueError('Dimensão inesperada.')
    dim.set('ref',f'{m[1]}:{m[2]}{max(end,int(m[3]))}')
  af=b.root.find(Q('autoFilter'))
  if af is not None:
   old=af.get('ref','');m=re.fullmatch(r'A1:R(\d+)',old)
   if not m:raise ValueError('Filtro não corresponde à estrutura esperada.')
   end=max([p['last'],int(m[1])]+new)
   af.set('ref',f'A1:R{end}')
   for dn in b.w.findall(f'{Q("definedNames")}/{Q("definedName")}'):
    if dn.get('name')=='_xlnm._FilterDatabase' and dn.get('localSheetId')==str(b.idx):dn.text='SUPRA!$A$1:$R
  for row in sorted(b.data.findall(Q('row')),key=lambda x:int(x.get('r'))):b.data.remove(row);b.data.append(row)
  calc=b.w.find(Q('calcPr'))
  if calc is not None:calc.set('fullCalcOnLoad','1');calc.set('forceFullCalc','1')
  replacements={b.part:serialize(b.root),'xl/workbook.xml':serialize(b.w),'xl/styles.xml':serialize(style_root)}
  fd,tmp=tempfile.mkstemp(suffix='.xlsx',dir=out.parent);os.close(fd)
  with ZipFile(tmp,'w') as z:
   for info in b.z.infolist():z.writestr(info,replacements.get(info.filename,b.z.read(info.filename)))
  verify(dest,tmp,p,items,b.part,serialize(style_root))
  if digest(src)!=p['source_hash'] or digest(dest)!=p['dest_hash'] or any(digest(path)!=h for path,h in p.get('sources',{}).items()):raise ValueError('Arquivo original mudou durante a gravação. Resultado descartado.')
  try:
   if __import__('sys').platform=='emscripten':raise NotImplementedError('MEMFS não oferece hard links')
   os.link(tmp,out)
  except (OSError,NotImplementedError,AttributeError):
   created=False
   try:
    with open(out,'xb') as f:
     created=True
     with open(tmp,'rb') as stream:shutil.copyfileobj(stream,f)
   except Exception:
    if created:out.unlink(missing_ok=True)
    raise
  return out
 finally:
  b.close()
  if tmp:Path(tmp).unlink(missing_ok=True)

def verify(old,new,p,items,part,expected_styles):
 a=Book(old,'SUPRA');b=Book(new,'SUPRA')
 try:
  if b.z.testzip() or set(a.z.namelist())!=set(b.z.namelist()):raise ValueError('Pacote XLSX inválido.')
  if b.z.read('xl/styles.xml')!=expected_styles:raise ValueError('Estilos de data não correspondem ao plano.')
  for n in a.z.namelist():
   if n not in (part,'xl/workbook.xml','xl/styles.xml') and a.z.read(n)!=b.z.read(n):raise ValueError('Componente não autorizado foi alterado: '+n)
  allowed={(i['destino'],c['coluna']):c['depois'] for i in items for c in i['alteracoes']}
  fresh={i['destino'] for i in items if i['status']=='NOVO'}
  for r in set(a.rows)|set(b.rows):
   ac,bc=a.cells(r),b.cells(r)
   for c in set(ac)|set(bc):
    x,y=ac.get(c),bc.get(c)
    if (r,c) in allowed:
     if b.value(y)!=allowed[r,c] or b.isformula(r,c):raise ValueError(f'Falha de validação: {c}{r}')
    elif r in fresh and c in set('ABCDEFGHIJKLMNOPQR') and BLANK(a.value(x)) and BLANK(b.value(y)) and not a.isformula(r,c) and not b.isformula(r,c):continue
    elif x is None or y is None or ET.tostring(x)!=ET.tostring(y):raise ValueError(f'Célula não autorizada mudou: {c}{r}')
  for node in a.root:
   if node.tag in (Q('sheetData'),Q('dimension'),Q('autoFilter')):continue
   other=b.root.find(node.tag) if node.tag!=Q('conditionalFormatting') else None
   if node.tag!=Q('conditionalFormatting') and (other is None or ET.tostring(node)!=ET.tostring(other)):raise ValueError('Estrutura da aba alterada.')
  if [ET.tostring(x) for x in a.root.findall(Q('conditionalFormatting'))]!=[ET.tostring(x) for x in b.root.findall(Q('conditionalFormatting'))]:raise ValueError('Formatação condicional alterada.')
 finally:a.close();b.close()
+str(end)
  for row in sorted(b.data.findall(Q('row')),key=lambda x:int(x.get('r'))):b.data.remove(row);b.data.append(row)
  calc=b.w.find(Q('calcPr'))
  if calc is not None:calc.set('fullCalcOnLoad','1');calc.set('forceFullCalc','1')
  replacements={b.part:serialize(b.root),'xl/workbook.xml':serialize(b.w),'xl/styles.xml':serialize(style_root)}
  fd,tmp=tempfile.mkstemp(suffix='.xlsx',dir=out.parent);os.close(fd)
  with ZipFile(tmp,'w') as z:
   for info in b.z.infolist():z.writestr(info,replacements.get(info.filename,b.z.read(info.filename)))
  verify(dest,tmp,p,items,b.part,serialize(style_root))
  if digest(src)!=p['source_hash'] or digest(dest)!=p['dest_hash'] or any(digest(path)!=h for path,h in p.get('sources',{}).items()):raise ValueError('Arquivo original mudou durante a gravação. Resultado descartado.')
  try:
   if __import__('sys').platform=='emscripten':raise NotImplementedError('MEMFS não oferece hard links')
   os.link(tmp,out)
  except (OSError,NotImplementedError,AttributeError):
   created=False
   try:
    with open(out,'xb') as f:
     created=True
     with open(tmp,'rb') as stream:shutil.copyfileobj(stream,f)
   except Exception:
    if created:out.unlink(missing_ok=True)
    raise
  return out
 finally:
  b.close()
  if tmp:Path(tmp).unlink(missing_ok=True)

def verify(old,new,p,items,part,expected_styles):
 a=Book(old,'SUPRA');b=Book(new,'SUPRA')
 try:
  if b.z.testzip() or set(a.z.namelist())!=set(b.z.namelist()):raise ValueError('Pacote XLSX inválido.')
  if b.z.read('xl/styles.xml')!=expected_styles:raise ValueError('Estilos de data não correspondem ao plano.')
  for n in a.z.namelist():
   if n not in (part,'xl/workbook.xml','xl/styles.xml') and a.z.read(n)!=b.z.read(n):raise ValueError('Componente não autorizado foi alterado: '+n)
  allowed={(i['destino'],c['coluna']):c['depois'] for i in items for c in i['alteracoes']}
  fresh={i['destino'] for i in items if i['status']=='NOVO'}
  for r in set(a.rows)|set(b.rows):
   ac,bc=a.cells(r),b.cells(r)
   for c in set(ac)|set(bc):
    x,y=ac.get(c),bc.get(c)
    if (r,c) in allowed:
     if b.value(y)!=allowed[r,c] or b.isformula(r,c):raise ValueError(f'Falha de validação: {c}{r}')
    elif r in fresh and c in set('ABCDEFGHIJKLMNOPQR') and BLANK(a.value(x)) and BLANK(b.value(y)) and not a.isformula(r,c) and not b.isformula(r,c):continue
    elif x is None or y is None or ET.tostring(x)!=ET.tostring(y):raise ValueError(f'Célula não autorizada mudou: {c}{r}')
  for node in a.root:
   if node.tag in (Q('sheetData'),Q('dimension'),Q('autoFilter')):continue
   other=b.root.find(node.tag) if node.tag!=Q('conditionalFormatting') else None
   if node.tag!=Q('conditionalFormatting') and (other is None or ET.tostring(node)!=ET.tostring(other)):raise ValueError('Estrutura da aba alterada.')
  if [ET.tostring(x) for x in a.root.findall(Q('conditionalFormatting'))]!=[ET.tostring(x) for x in b.root.findall(Q('conditionalFormatting'))]:raise ValueError('Formatação condicional alterada.')
 finally:a.close();b.close()
