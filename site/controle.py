"""Read-only comparison and metrics. Never modify source workbooks."""
from sincronizador import *
from indicadores import tabnames,date_iso,inspect_workbook
from regras import canon,commission,phase
from collections import defaultdict,Counter
COLS='ABCDEFGHIJKLMNOPQR'
STAGE={k:i for i,k in enumerate(('INSTAURACAO','INSTRUCAO','DEFESA','RELATORIO FINAL','FINALIZADO'))}
DATES=set('EGIJPR')
def cell(b,r,c):
 x=b.cells(r).get(c)
 if x is None:return None
 f=x.find(Q('f'))
 if f is not None:return {'formula':f.text or '', 'attributes':dict(f.attrib)}
 v=b.value(x)
 if BLANK(v):return None
 if c in DATES and b.root is not None:
  return date_iso(v,1462 if b.date1904 else 0) or v
 return v
def records(path):
 b=Book(path,'SUPRA')
 try:
  if [header(b.get(1,c)) for c in COLS]!=list(map(header,TARGET)):raise ValueError('Estrutura SUPRA incompatível.')
  out=[]
  for r in sorted(b.rows):
   if r<=1:continue
   values={c:cell(b,r,c) for c in COLS}
   if not any(v is not None and not isinstance(v,dict) for v in values.values()):continue
   a=norm(b.get(r,'A'));h=norm(b.get(r,'H'))
   out.append({'row':r,'a':a,'h':h,'values':values})
  return out
 finally:b.close()
def primary(x):return x['a'] or x['h']
def fingerprint(x):return json.dumps(x['values'],sort_keys=True,ensure_ascii=False)
def compare(old,new):
 left,right=records(old),records(new)
 # Match exact unchanged rows first, including duplicate identities, then unique primary.
 # Never infer a match between ambiguous duplicates or missing identities.
 by=defaultdict(list)
 for y in right:by[(primary(y),fingerprint(y))].append(y)
 pairs=[];unmatched=[];used=set()
 for x in left:
  ys=by[(primary(x),fingerprint(x))]
  if ys:
   y=ys.pop(0);used.add(y['row']);pairs.append((x,y))
  else:unmatched.append(x)
 lidx=defaultdict(list);ridx=defaultdict(list)
 for x in unmatched:lidx[primary(x)].append(x)
 for y in right:
  if y['row'] not in used:ridx[primary(y)].append(y)
 issues=[];missing=[];added=[];ambiguous=[]
 for k in sorted(set(lidx)|set(ridx)):
  a,b=lidx[k],ridx[k]
  if k and len(a)==len(b)==1:pairs.append((a[0],b[0]))
  elif a and b:ambiguous.append({'key':k or 'Sem identificação','old_rows':[x['row'] for x in a],'new_rows':[y['row'] for y in b]})
  else:
   missing.extend({'key':primary(x),'row':x['row']} for x in a)
   added.extend({'key':primary(y),'row':y['row']} for y in b)
 for x,y in pairs:
  a,b=x['values'],y['values'];r1,r2=a['R'],b['R']
  newer='indeterminada'
  if isinstance(r1,str) and isinstance(r2,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',r1) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',r2):
   newer='candidata' if r2>r1 else 'atual' if r1>r2 else 'igual'
  for c in COLS:
   if a[c]==b[c]:continue
   typ='divergência'
   if isinstance(a[c],dict):typ='fórmula alterada'
   elif a[c] is not None and b[c] is None:typ='perda de preenchimento'
   elif a[c] is None and b[c] is not None:typ='novo preenchimento'
   elif c=='L' and (canon(a[c])=='FINALIZADO' and canon(b[c])!='FINALIZADO' or canon(a[c]) in STAGE and canon(b[c]) in STAGE and STAGE[canon(b[c])]<STAGE[canon(a[c])]):typ='reabertura a conferir'
   issues.append({'key':primary(x),'old_row':x['row'],'new_row':y['row'],'column':c,'field':LABEL[c],'old':a[c],'new':b[c],'type':typ,'newer':newer})
 # Protect formula-only/template rows that were excluded from records.
 template_formulas=[]
 a=Book(old,'SUPRA');b=Book(new,'SUPRA')
 try:
  active={x['row'] for x in left}
  for r in set(a.rows)-active:
   for col,x in a.cells(r).items():
    f=x.find(Q('f'));y=b.cells(r).get(col);g=y.find(Q('f')) if y is not None else None
    if f is not None and (g is None or (f.text,dict(f.attrib))!=(g.text,dict(g.attrib))):template_formulas.append({'sheet':'SUPRA','cell':col+str(r),'type':'fórmula alterada'})
 finally:a.close();b.close()
 # Protect auxiliary tabs and formulas, even when main records align.
 tabs_old=tabnames(old);tabs_new=tabnames(new);removed_tabs=[n for n in tabs_old if n not in tabs_new]
 auxiliary=template_formulas
 for name in tabs_old:
  if name=='SUPRA' or name not in tabs_new:continue
  a=Book(old,name);b=Book(new,name)
  try:
   for r in sorted(a.rows):
    for c,x in a.cells(r).items():
     f=x.find(Q('f'));v=a.value(x);y=b.cells(r).get(c);g=y.find(Q('f')) if y is not None else None
     if f is not None and (g is None or (f.text,dict(f.attrib))!=(g.text,dict(g.attrib))):auxiliary.append({'sheet':name,'cell':c+str(r),'type':'fórmula alterada'})
     elif f is None and not BLANK(v) and BLANK(b.value(y)):auxiliary.append({'sheet':name,'cell':c+str(r),'type':'perda de preenchimento'})
  finally:a.close();b.close()
 blocked=bool(missing or ambiguous or removed_tabs or auxiliary or any(i['type'] in ('fórmula alterada','perda de preenchimento') for i in issues))
 return {'old_count':len(left),'new_count':len(right),'matched':len(pairs),'added':added,'missing':missing,'ambiguous':ambiguous,'removed_tabs':removed_tabs,'auxiliary':auxiliary,'changes':issues,'blocked':blocked,'requires_review':any(i['type']=='reabertura a conferir' for i in issues)}
def dashboard(path,year,today):
 rows=records(path);counts=Counter();phases=Counter();alerts=[];monthly=defaultdict(lambda:[0,0])
 seen=Counter(primary(r) for r in rows if primary(r))
 for r in rows:
  v=r['values'];k=commission(v['K']);p=canon(v['L']);counts[k or 'Sem comissão']+=1;phases[phase(v['L']) if v['L'] is not None else 'Sem fase']+=1
  if not r['a'] or not valid_key(r['a']):alerts.append({'kind':'identificação','row':r['row'],'key':primary(r),'detail':'Identificador principal a conferir'})
  if primary(r) and seen[primary(r)]>1:alerts.append({'kind':'duplicidade','row':r['row'],'key':primary(r),'detail':'Identificador principal repetido'})
  if p=='FINALIZADO' and v['H'] and not v['P']:alerts.append({'kind':'conclusão','row':r['row'],'key':primary(r),'detail':'Fase finalizada sem data de conclusão'})
  # Only use recorded date, never invent legal deadline or recalculate suspensions.
  if p!='FINALIZADO' and p and isinstance(v['G'],str):
   try:
    delta=(date.fromisoformat(v['G'])-today).days
    if delta<=30:alerts.append({'kind':'prescrição','row':r['row'],'key':primary(r),'detail':('Data cadastrada vencida' if delta<0 else 'Data cadastrada em '+str(delta)+' dias')+' · '+v['G']})
   except ValueError:pass
  if k and v['H'] and valid_key(r['h']):
   for i,c in enumerate(('I','P')):
    d=v[c]
    if isinstance(d,str) and d.startswith(str(year)+'-'):
     try:month=date.fromisoformat(d).month
     except ValueError:continue
     # count distinct instituted PADs, not duplicate rows
     monthly[(k,month,i,r['h'])]=1
 refined=[]
 for k in '12345':
  for m in range(1,13):
   refined.append({'commission':k,'month':m,'opened':sum(1 for c,mo,i,h in monthly if c==k and mo==m and i==0),'closed':sum(1 for c,mo,i,h in monthly if c==k and mo==m and i==1)})
 return {'total':len(rows),'commissions':dict(counts),'phases':dict(phases),'finalized':sum(n for p,n in phases.items() if canon(p)=='FINALIZADO'),'ongoing':sum(n for p,n in phases.items() if canon(p) in ('INSTAURACAO','INSTRUCAO','DEFESA','RELATORIO FINAL','SOBRESTADO','REEXAME')),'alerts':alerts,'refined_preview':refined,'year':year}
