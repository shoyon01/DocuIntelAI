"""Optional real Chromium E2E browser smoke test; pip install playwright first.
Use playwright install chromium or pass --browser-path to an existing browser binary.
"""
import argparse,os,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]

def run(browser_path=None):
    with tempfile.TemporaryDirectory() as t:
        server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8765'],cwd=ROOT,env={**os.environ,'DOCUINTEL_DATA':t,'AI_MODEL':'','EMBED_MODEL':''},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    with urlopen('http://127.0.0.1:8765/api/health',timeout=1) as r: assert r.status==200
                    break
                except OSError:time.sleep(.1)
            else:raise RuntimeError('API startup timed out')
            with sync_playwright() as p:
                options={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
                if browser_path:options['executable_path']=browser_path
                browser=p.chromium.launch(**options);page=browser.new_page(viewport={'width':1440,'height':960});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto('http://127.0.0.1:8765');page.wait_for_selector('h1');page.locator('input[type=file]').set_input_files([ROOT/'samples'/n for n in ['invoice_reference.pdf','needs_review.csv','invoice_register.xlsx']]);page.wait_for_function("document.querySelectorAll('tbody > tr').length===3");page.wait_for_function("!document.querySelector('tbody .processing') && !document.querySelector('tbody .queued')");page.screenshot(path=ROOT/'docs'/'dashboard.png',full_page=True)
                page.get_by_role('button',name='Inspect').first.click();page.wait_for_selector('text=Extracted fields');page.screenshot(path=ROOT/'docs'/'review.png',full_page=True);page.get_by_role('button',name='Correct values').click();page.get_by_placeholder('Describe the reason based on source evidence').fill('Browser smoke test');page.get_by_role('button',name='Save corrections').click();page.wait_for_selector('text=Correction saved');page.get_by_role('button',name='Close details').click();page.get_by_role('button',name='Cross-verification').click();page.wait_for_selector('select option:nth-child(3)',state='attached');page.locator('select').nth(0).select_option(index=1);page.locator('select').nth(1).select_option(index=2);page.get_by_role('button',name='Run verification').click();page.wait_for_selector('text=Verification result');page.screenshot(path=ROOT/'docs'/'compare.png',full_page=True)
                page.set_viewport_size({'width':390,'height':850});page.get_by_role('button',name='Dashboard').click();page.screenshot(path=ROOT/'docs'/'mobile.png',full_page=True);assert not errors,errors
                print('PASS: real Chromium, upload 3 files, poll statuses, review drawer, save correction, cross-verification, mobile rendering; no uncaught page errors');browser.close()
        finally:server.terminate();server.wait(timeout=20)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--browser-path');args=parser.parse_args();run(args.browser_path)
