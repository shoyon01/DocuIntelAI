"""Run reproducible end-to-end evaluation on labeled synthetic fixtures and stress PDF."""
import argparse,json,time,platform,sys,tempfile,statistics
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app import config
from app.main import app
from app.extraction import FIELDS,canonical
from app.validation import verify
from scripts.generate_samples import invoice,pdf

def run(client,path,timeout=600):
    start=time.perf_counter()
    with path.open('rb') as stream:r=client.post('/api/documents/upload',files=[('files',(path.name,stream,'application/octet-stream'))]);r.raise_for_status()
    did=r.json()['files'][0]['id']
    while time.perf_counter()-start<timeout:
        d=client.get('/api/documents/'+did).json()
        if d['status'] in ('completed','review','failed'):return d,round(time.perf_counter()-start,3)
        time.sleep(.05)
    raise TimeoutError(path.name)

def evaluate(out,large=1000):
    labels=json.loads((ROOT/'samples'/'labels.json').read_text());rows=[];correct=expected=non_null=non_null_correct=missing_expected=missing_correct=items_correct=items_expected=unexpected=0
    with tempfile.TemporaryDirectory() as temp,patch.object(config,'DATA',Path(temp)/'data'),TestClient(app) as client:
        for name,truth in labels.items():
            d,wall=run(client,ROOT/'samples'/name);actual={str(x['data']['invoice_number']).strip():x['data'] for x in d['invoices']};fc=0;ic=0;errors=[]
            expected_ids={str(t['invoice_number']) for t in truth};unexpected+=len(set(actual)-expected_ids)
            for t in truth:
                r=actual.get(t['invoice_number']);items_expected+=1
                for f in FIELDS:
                    expected+=1;match=r is not None and canonical(f,r.get(f))==canonical(f,t[f]);fc+=int(match);correct+=int(match)
                    if t[f] is None:missing_expected+=1;missing_correct+=int(match)
                    else:non_null+=1;non_null_correct+=int(match)
                    if not match:errors.append({'invoice':t['invoice_number'],'field':f,'expected':t[f],'actual':None if r is None else r.get(f)})
                item_match=r is not None and verify(t,r)[-1]['status']=='match';ic+=int(item_match);items_correct+=int(item_match)
                if not item_match:errors.append({'invoice':t['invoice_number'],'field':'line_items','expected':t['line_items'],'actual':None if r is None else r.get('line_items')})
            rows.append({'file':name,'status':d['status'],'expected_invoices':len(truth),'actual_invoices':len(d['invoices']),'correct_fields':fc,'total_fields':len(truth)*len(FIELDS),'exact_line_item_sets':ic,'processing_seconds':d['elapsed'],'wall_seconds':wall,'methods':d['methods'],'mismatches':errors})
        d,wall=run(client,ROOT/'samples'/'corrupted.pdf');rows.append({'file':'corrupted.pdf','status':d['status'],'processing_seconds':d['elapsed'],'wall_seconds':wall,'error':d['error']})
        stress=None
        if large:
            p=Path(temp)/f'stress_{large}_pages.pdf';pdf(p,[invoice(f'STRESS-{i:04d}') for i in range(large)]);d,wall=run(client,p,timeout=1200)
            stress={'pages':large,'file_bytes':p.stat().st_size,'status':d['status'],'units':d['unit_count'],'invoices':len(d['invoices']),'processing_seconds':d['elapsed'],'wall_seconds':wall,'pages_per_second':round(large/d['elapsed'],2) if d['elapsed'] else None,'error':d['error']}
    success=sum(r['status'] in ('completed','review') for r in rows);n=len(rows)
    summary={'environment':{'platform':platform.platform(),'python':platform.python_version(),'ai_model':config.AI_MODEL or None,'embedding_model':config.EMBED_MODEL or None,'worker_count':config.WORKERS},'dataset':{'files':n,'labeled_invoices':items_expected,'synthetic':True},'field_exact_match':{'correct':correct,'expected':expected,'accuracy_percent':round(100*correct/expected,2)},'present_field_accuracy':{'correct':non_null_correct,'expected':non_null,'accuracy_percent':round(100*non_null_correct/non_null,2)},'missing_field_accuracy':{'correct':missing_correct,'expected':missing_expected},'exact_line_item_sets':{'correct':items_correct,'expected':items_expected,'accuracy_percent':round(100*items_correct/items_expected,2)},'unexpected_invoice_ids':unexpected,'document_success_rate_percent':round(100*success/n,2),'document_failure_rate_percent':round(100*(n-success)/n,2),'completed_count':sum(r['status']=='completed' for r in rows),'review_count':sum(r['status']=='review' for r in rows),'failed_count':n-success,'mean_processing_seconds':round(statistics.mean(r['processing_seconds'] for r in rows),3),'documents':rows,'stress_test':stress}
    out.write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8');print(json.dumps({k:v for k,v in summary.items() if k!='documents'},indent=2));return summary
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--large-pages',type=int,default=1000);p.add_argument('--output',type=Path,default=ROOT/'docs'/'evaluation.json');a=p.parse_args();evaluate(a.output,a.large_pages)
