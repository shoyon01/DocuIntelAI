from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
import hashlib,uuid,shutil,os
from fastapi import FastAPI,UploadFile,File,HTTPException,Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field,ConfigDict
from starlette.concurrency import run_in_threadpool
from . import config,jobs
from .db import db,init,now,event,public,row_invoice,dump,load
from .extraction import FIELDS,norm,number
from .validation import validate,verify
from .search import document_search,embedding

@asynccontextmanager
async def lifespan(app):
    init();jobs.start()
    try: yield
    finally: jobs.stop()
app=FastAPI(title='DocuIntel AI',version='1.0.0',lifespan=lifespan)

class Item(BaseModel):
    model_config=ConfigDict(extra='forbid')
    description:str=Field(min_length=1,max_length=500)
    quantity:str|int|float|None=None
    unit_price:str|int|float|None=None
    amount:str|int|float|None=None
class Correction(BaseModel):
    model_config=ConfigDict(extra='forbid')
    invoice_number:str|None=None;invoice_date:str|None=None;supplier_name:str|None=None;customer_name:str|None=None
    subtotal:str|int|float|None=None;tax:str|int|float|None=None;total:str|int|float|None=None;currency:str|None=None
    line_items:list[Item]|None=Field(default=None,max_length=1000)
    reason:str=Field(min_length=3,max_length=500)
class Compare(BaseModel):
    left_id:int;right_id:int

@app.get('/api/health')
def health():return {'status':'ok','ai_model':config.AI_MODEL or None,'embedding_model':config.EMBED_MODEL or None,'workers':config.WORKERS}

@app.post('/api/documents/upload',status_code=202)
async def upload(files:list[UploadFile]=File(...)):
    if not 1<=len(files)<=20: raise HTTPException(400,'Upload 1–20 files at a time.')
    dest=config.DATA/'uploads';dest.mkdir(parents=True,exist_ok=True);results=[]
    for f in files:
        filename=Path((f.filename or 'document').replace('\\','/')).name[:180];ext=Path(filename).suffix.lower()
        if ext not in config.ALLOWED:
            results.append({'filename':filename,'error':'Unsupported file type.'});await f.close();continue
        did=uuid.uuid4().hex;p=dest/(did+ext);sha=hashlib.sha256();size=0
        try:
            with p.open('xb') as target:
                while chunk:=await f.read(1024*1024):
                    size+=len(chunk)
                    if size>config.MAX_BYTES: raise ValueError('File exceeds configured size limit.')
                    sha.update(chunk);target.write(chunk)
            if not size:raise ValueError('Empty file.')
            with db() as c:
                ts=now();c.execute('INSERT INTO documents(id,filename,path,sha256,size,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)',(did,filename,str(p),sha.hexdigest(),size,'queued',ts,ts));event(c,did,'uploaded',filename)
            jobs.enqueue(did);results.append({'id':did,'filename':filename,'status':'queued'})
        except (ValueError,OSError) as e:
            p.unlink(missing_ok=True);results.append({'filename':filename,'error':str(e) if isinstance(e,ValueError) else 'Could not store file.'})
        finally: await f.close()
    return {'files':results}

@app.get('/api/documents')
def documents(status:Literal['queued','processing','completed','review','failed']|None=None,limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0)):
    with db() as c:
        sql='SELECT * FROM documents';params=[]
        if status:sql+=' WHERE status=?';params.append(status)
        rows=c.execute(sql+' ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?',(*params,limit,offset)).fetchall()
        counts={r[0]:r[1] for r in c.execute('SELECT status,count(*) FROM documents GROUP BY status')}
        return {'documents':[public(r) for r in rows],'counts':counts}

@app.get('/api/search')
def search(q:str=Query('',max_length=300),mode:Literal['keyword','semantic']='keyword',limit:int=Query(30,ge=1,le=100)):
    try:return document_search(q,mode,limit)
    except ValueError as e:raise HTTPException(503,str(e))

def doc_or_404(c,did):
    row=c.execute('SELECT * FROM documents WHERE id=?',(did,)).fetchone()
    if not row: raise HTTPException(404,'Document not found.')
    return row

@app.get('/api/documents/{did}')
def detail(did:str):
    with db() as c:
        row=doc_or_404(c,did);d=public(row)
        d['invoices']=[row_invoice(r) for r in c.execute('SELECT * FROM invoices WHERE document_id=? ORDER BY id',(did,))]
        d['history']=[dict(r) for r in c.execute('SELECT timestamp,event,detail FROM history WHERE document_id=? ORDER BY id DESC LIMIT 100',(did,))]
        d['unit_count']=c.execute('SELECT count(*) FROM units WHERE document_id=?',(did,)).fetchone()[0]
        return d

@app.get('/api/documents/{did}/text')
def extracted_text(did:str,offset:int=Query(0,ge=0),limit:int=Query(10,ge=1,le=50)):
    with db() as c:
        doc_or_404(c,did)
        return {'units':[dict(r) for r in c.execute('SELECT source,substr(text,1,30000) AS text,method FROM units WHERE document_id=? ORDER BY id LIMIT ? OFFSET ?',(did,limit,offset))]}

@app.get('/api/documents/{did}/download')
def download(did:str):
    with db() as c: row=doc_or_404(c,did)
    return FileResponse(row['path'],filename=row['filename'],media_type='application/octet-stream',headers={'X-Content-Type-Options':'nosniff'})

@app.post('/api/documents/{did}/reprocess',status_code=202)
def retry(did:str):
    with db() as c:
        d=doc_or_404(c,did)
        if d['status'] in ('queued','processing'):raise HTTPException(409,'Document is already being processed.')
        if d['status'] not in ('failed','completed','review'):raise HTTPException(409,'Not retryable.')
        event(c,did,'reprocess_requested','Existing extracted results and corrections will be replaced during processing.')
        c.execute("UPDATE documents SET status='queued',progress=0,error=NULL,updated_at=? WHERE id=?",(now(),did))
    jobs.enqueue(did);return {'id':did,'status':'queued'}

@app.patch('/api/invoices/{iid}')
def correct(iid:int,request:Correction):
    changes=request.model_dump(exclude_unset=True);reason=changes.pop('reason')
    if not changes:raise HTTPException(400,'No correction fields supplied.')
    with db() as c:
        c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM invoices WHERE id=?',(iid,)).fetchone()
        if not r:raise HTTPException(404,'Invoice not found.')
        doc=doc_or_404(c,r['document_id'])
        if doc['status'] not in ('completed','review'):raise HTTPException(409,'Document not ready for correction.')
        data=load(r['data']);before={k:data.get(k) for k in changes}
        for f,v in list(changes.items()):
            if f=='line_items':
                if v is None:raise HTTPException(422,'Line items must be an array.')
                items=[]
                for item in v:
                    for k in ('quantity','unit_price','amount'):
                        if item[k] is not None and number(item[k]) is None:raise HTTPException(422,f'Invalid {k}.')
                        item[k]=number(item[k])
                    items.append({**item,'evidence':'Manual correction','source':'manual'})
                keys = ('description','quantity','unit_price','amount')
                if [{k:x.get(k) for k in keys} for x in items] == [{k:x.get(k) for k in keys} for x in data.get(f,[])]:
                    changes.pop(f)
                    continue
                data[f]=items
            else:
                value=norm(f,v)
                if v is not None and value is None:raise HTTPException(422,f'Invalid {f}.')
                if value == data.get(f):
                    changes.pop(f)
                    continue
                data[f]=value;data['evidence'][f]={'method':'manual','quote':reason,'source':'manual'}
        if not changes:
            return row_invoice(r)
        before={k:before[k] for k in changes}
        data['warnings']=[w for w in data.get('warnings',[]) if not any(w.endswith(': '+f) for f in changes)]
        errors=validate(data);old=load(r['validation']);errors.extend(e for e in old if e['code']=='duplicate_file')
        newkey=jobs.key(data)
        c.execute('UPDATE invoices SET data=?,validation=?,embedding=NULL,embedding_model=NULL,invoice_key=? WHERE id=?',(dump(data),dump(errors),newkey,iid))
        c.execute('DELETE FROM keyword WHERE document_id=? AND source=?',(r['document_id'],f'invoice:{iid}'))
        summary=' '.join(str(data[f] or '') for f in FIELDS)+' '+' '.join(str(x.get('description','')) for x in data['line_items'])
        c.execute('INSERT INTO keyword(document_id,source,text) VALUES(?,?,?)',(r['document_id'],f'invoice:{iid}',summary))
        event(c,r['document_id'],'manual_correction',dump({'invoice_id':iid,'reason':reason,'before':before,'after':{k:data.get(k) for k in changes}}));jobs.refresh_duplicates(c,[r['invoice_key'],newkey]);jobs.refresh_status(c,r['document_id'])
    # Do not hold a write transaction during local model inference.
    vec=embedding(summary)
    with db() as c:
        if vec: c.execute('UPDATE invoices SET embedding=?,embedding_model=? WHERE id=? AND data=?',(dump(vec),config.EMBED_MODEL,iid,dump(data)))
        final=c.execute('SELECT * FROM invoices WHERE id=?',(iid,)).fetchone()
        if not final:raise HTTPException(409,'Invoice was replaced during correction.')
        return row_invoice(final)

@app.post('/api/compare')
def compare(request:Compare):
    if request.left_id==request.right_id:raise HTTPException(400,'Choose two different invoices.')
    with db() as c:
        a=c.execute('SELECT * FROM invoices WHERE id=?',(request.left_id,)).fetchone();b=c.execute('SELECT * FROM invoices WHERE id=?',(request.right_id,)).fetchone()
        if not a or not b:raise HTTPException(404,'Invoice not found.')
        result=verify(load(a['data']),load(b['data']))
        return {'left_id':request.left_id,'right_id':request.right_id,'fields':result,'status':'match' if all(x['status']=='match' for x in result) else 'review'}

@app.middleware('http')
async def headers(request,call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff';response.headers['Referrer-Policy']='no-referrer';response.headers['X-Frame-Options']='DENY'
    return response

frontend=config.ROOT/'frontend'/'dist'
if frontend.exists():app.mount('/',StaticFiles(directory=frontend,html=True),name='frontend')
else:
    @app.get('/')
    def home():return {'message':'API running. Build or start the React frontend as documented.','docs':'/docs'}
