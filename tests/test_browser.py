"""Exercise the real browser worker and download using synthetic workbooks."""
import tempfile, threading
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright, expect
from openpyxl import load_workbook, Workbook
from test_rules import main_book, source, row, key

def run():
 root=Path(__file__).resolve().parents[1]
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root/'site')))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
   base=Path(tmp);master=base/'master.xlsx';c=base/'5.xlsx';d=base/'DEFOF.xlsx'
   main_book(master);source(c,'5',[row(key(5),key(25),'INSTRUÇÃO'),row(key(50),key(51),'INSTRUÇÃO')]);source(d,'DEFOF',[row(key(5),key(25),'DEFESA'),row(key(50),key(51),'DEFESA')])
   browser=p.chromium.launch(headless=True)
   try:
    page=browser.new_page(accept_downloads=True)
    page.on('dialog',lambda dialog:dialog.accept())
    page.on('console',lambda msg:print('Browser:',msg.text[:400]) if msg.type=='error' else None)
    page.on('pageerror',lambda err:print('Page error:',err))
    page.goto(f'http://127.0.0.1:{server.server_port}/atualizar-v19.html')
    expect(page.locator('.brand small')).to_contain_text('v19')
    expect(page.locator('#workspace')).not_to_be_visible()
    page.set_viewport_size({'width':375,'height':740})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    expect(page.locator('#toggle-password')).to_have_text('Mostrar')
    assert page.locator('#toggle-password svg, #toggle-password img').count()==0
    page.locator('#password').fill('teste visual')
    page.locator('#toggle-password').click()
    expect(page.locator('#password')).to_have_attribute('type','text')
    expect(page.locator('#password')).to_have_value('teste visual')
    expect(page.locator('#toggle-password')).to_have_text('Ocultar')
    page.locator('#toggle-password').click()
    expect(page.locator('#password')).to_have_attribute('type','password')
    expect(page.locator('#toggle-password')).to_have_text('Mostrar')
    assert page.evaluate("""() => {const p=document.querySelector('#password').getBoundingClientRect(), b=document.querySelector('#toggle-password').getBoundingClientRect();return p.right<=b.left && b.right<=innerWidth}""")
    page.locator('#password').fill('')
    page.set_viewport_size({'width':1280,'height':800})
    page.locator('#username').fill('gsantana')
    page.locator('#password').fill('invalid')
    page.locator('#login-button').click()
    expect(page.locator('#login-error')).to_have_text('Usuário ou senha incorretos.')
    page.locator('#password').fill(''.join(map(chr,[99,103,101,64,50,48,50,52])))
    page.locator('#login-button').click()
    expect(page.locator('#status')).to_have_text('Pronto para analisar.',timeout=120000)
    page.locator('#tab-access').click()
    expect(page.locator('#access-rows tr')).to_have_count(1)
    expect(page.locator('#current-ip')).to_have_text('192.0.2.42')
    session_id=page.locator('#current-id').inner_text()
    assert session_id.startswith('SEI-')
    page.locator('#tab-import').click()
    assert page.locator('#sources .file-zone').count()==6
    assert page.locator('.tabs button[aria-current="page"]').count()==1
    assert page.locator('#workspace').evaluate("e => getComputedStyle(e).display")=='grid'
    assert page.locator('#workspace .tabs').evaluate("e => getComputedStyle(e).flexDirection")=='column'
    assert page.locator('#sources').evaluate("e => getComputedStyle(e).gridTemplateColumns.split(' ').length") == 3
    assert page.locator('.upload-workspace').evaluate("e => getComputedStyle(e).borderTopWidth") == '0px'
    assert page.locator('#master-slot .file-zone').evaluate('e => e.getBoundingClientRect().height') <= 100
    expect(page.locator('.rules-note')).not_to_have_attribute('open','')
    page.locator('.rules-note summary').click()
    expect(page.locator('.rules-note p')).to_contain_text('última linha vermelha')
    page.locator('.rules-note summary').click()
    page.set_viewport_size({'width':375,'height':740})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert page.locator('#sources').evaluate("e => getComputedStyle(e).gridTemplateColumns.split(' ').length") == 1
    page.set_viewport_size({'width':1280,'height':800})
    page.locator('#target').set_input_files(str(master))
    expect(page.locator('#master-slot')).to_have_class('upload master selected')
    expect(page.locator('#target-name')).to_have_text('master.xlsx')
    page.locator('#sources input').nth(4).set_input_files(str(c))
    expect(page.locator('#selection-count')).to_have_text('1/6')
    page.get_by_role('button',name='Remover 5ª CPPAD').click()
    expect(page.locator('#selection-count')).to_have_text('0/6')
    page.locator('#sources input').nth(4).set_input_files(str(c))
    page.locator('#sources input').nth(5).set_input_files(str(d))
    expect(page.locator('#selection-count')).to_have_text('2/6')
    page.set_viewport_size({'width':375,'height':740})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.set_viewport_size({'width':1280,'height':800})
    page.locator('#analyze').click()
    expect(page.locator('#preview')).to_be_visible(timeout=120000)
    expect(page.locator('#rows tr')).to_have_count(4)
    expect(page.locator('#selection-count')).to_have_text('2/6')
    expect(page.locator('#change-summary')).to_contain_text('2 linhas')
    page.locator('#tab-dashboard').click()
    expect(page.locator('#dashboard-totals')).to_contain_text('Registros SUPRA')
    expect(page.locator('#dash-commissions progress')).to_have_count(5)
    page.locator('#tab-import').click()
    page.set_viewport_size({'width':375,'height':740})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.set_viewport_size({'width':1280,'height':800})
    page.locator('.export-menu summary').click()
    with page.expect_download(timeout=30000) as event:page.locator('#report-csv').click()
    csv=base/'report.csv';event.value.save_as(str(csv))
    assert 'Situação' in csv.read_text(encoding='utf-8-sig')
    with page.expect_download(timeout=30000) as event:page.locator('#report').click()
    report=base/'report.json';event.value.save_as(str(report))
    import json
    manifest=json.loads(report.read_text(encoding='utf-8'))['manifest']
    assert len(manifest['batch_id'])==64 and set(manifest['source_sha256'])=={'5','DEFOF'}
    page.locator('#export').click()
    try:expect(page.locator('#download-result')).to_be_visible(timeout=30000)
    except AssertionError:
     print('Export status:',page.locator('#status').inner_text(),page.locator('#export-status').inner_text(),flush=True);raise
    with page.expect_download(timeout=30000) as event:page.locator('#download-result').click()
    out=base/'result.xlsx';event.value.save_as(str(out))
    s=load_workbook(out)['SUPRA']
    assert s['L6'].value=='DEFESA' and s['L7'].value=='DEFESA'
    assert s['K7'].value=='5ª CPPAD' and s['G6'].value=='=1+1'
    assert s['R6'].number_format=='dd/mm/yyyy'
    page.locator('#tab-history').click()
    expect(page.locator('#history-list .history-entry')).to_have_count(1)
    expect(page.locator('#history-list')).to_contain_text('gsantana')
    page.locator('#tab-archive').click()
    expect(page.locator('#versions-bruta .version-row')).to_have_count(2,timeout=180000)
    expect(page.locator('#period-report')).to_contain_text('2/6 fontes')
    expect(page.locator('#archive-report')).to_contain_text('Registros')
    refined=base/'refinada.xlsx';w=Workbook();w.remove(w.active)
    for name in ['JAD','Penalidades','1','2','3','4','5','SUPCOSET','COOUCS','SISCORI','SISPATRI','SUPRPJ']:
     ws=w.create_sheet(name);ws.append([name,'Indicador']);ws.append(['JANEIRO',1]);ws.append(['FEVEREIRO',None]);ws.append(['Total',1])
    w.save(refined)
    page.locator('#file-refinada').set_input_files(str(refined));page.locator('#save-refinada').click()
    expect(page.locator('#versions-refinada .version-row')).to_have_count(1,timeout=180000)
    page.locator('#report-kind').select_option('refinada')
    expect(page.locator('#report-sheet option')).to_have_count(12)
    expect(page.locator('#archive-report')).to_contain_text('JANEIRO')
    page.locator('#tab-audit').click()
    expect(page.locator('#audit-results')).to_contain_text('JAD!B3')
    page.locator('#audit-sheet').select_option('JAD')
    expect(page.locator('#audit-results th').nth(1)).to_have_text('Linha')
    expect(page.locator('#audit-results th').nth(3)).to_have_text('Célula Excel')
    page.locator('#audit-search').fill('B3')
    expect(page.locator('#audit-results tbody tr')).to_have_count(1)
    with page.expect_download(timeout=30000) as audit_event:page.locator('#audit-csv').click()
    assert audit_event.value.suggested_filename.startswith('auditoria-')
    page.locator('#audit-search').fill('')
    page.locator('#tab-archive').click()
    for number in (2,3):
     w=load_workbook(refined);w['JAD']['B2']=number;f=base/f'refinada-{number}.xlsx';w.save(f)
     page.locator('#file-refinada').set_input_files(str(f));page.locator('#save-refinada').click()
     expect(page.locator('#versions-refinada')).to_contain_text(f.name,timeout=180000)
    expect(page.locator('#versions-refinada .version-row')).to_have_count(2)
    expect(page.locator('#versions-refinada')).not_to_contain_text('refinada.xlsx')
    page.reload()
    expect(page.locator('#workspace')).to_be_visible()
    page.locator('#tab-archive').click()
    expect(page.locator('#versions-bruta .version-row')).to_have_count(2,timeout=30000)
    expect(page.locator('#versions-refinada .version-row')).to_have_count(2)
    expect(page.locator('#period-report')).to_contain_text('2/6 fontes')
    page.locator('.maintenance summary').click()
    page.locator('#reset-periods').click()
    expect(page.locator('#period-report')).to_contain_text('Nenhum lote registrado.')
    expect(page.locator('#versions-bruta .version-row')).to_have_count(2)
    expect(page.locator('#versions-refinada .version-row')).to_have_count(2)
    page.locator('#tab-history').click()
    expect(page.locator('#history-list .history-entry')).to_have_count(1)
    page.locator('#tab-access').click()
    expect(page.locator('#access-rows tr')).to_have_count(1)
    expect(page.locator('#current-id')).to_have_text(session_id)
    page.locator('#logout').click()
    expect(page.locator('#login')).to_be_visible()
    expect(page.locator('#rows tr')).to_have_count(0)
    page.locator('#username').fill('caio')
    page.locator('#password').fill(''.join(map(chr,[99,103,101,64,50,48,50,52])))
    page.locator('#login-button').click()
    expect(page.locator('#workspace')).to_be_visible()
    page.locator('#tab-access').click()
    expect(page.locator('#access-rows tr')).to_have_count(2)
    assert page.locator('#current-id').inner_text()!=session_id
    print('Browser smoke test: login, DEFOF priority, XLSX download, history and logout passed.')
   finally:browser.close()
 finally:server.shutdown()
if __name__=='__main__':run()
