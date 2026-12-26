from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter
from . import config
from .db import db,now,event,dump,load
from .processing import read_units,ProcessingError
from .extraction import blank,extract,merge,FIELDS
from .validation import validate
from .search import embedding

pool=None

def key(data):
    a,b=data.get('invoice_number'),data.get('supplier_name')
    return (str(b).casefold().strip()+'|'+str(a).casefold().strip()) if a and b else None

def refresh_duplicates(c,keys):
    for k in set(k for k in keys if k):
        rows=c.execute('SELECT * FROM invoices WHERE invoice_key=?',(k,)).fetchall()
        for r in rows:
            errors=[e for e in load(r['validation']) if e['code']!='duplicate_invoice']
            if len(rows)>1: errors.append({'code':'duplicate_invoice','field':'invoice_number','message':'Invoice number and supplier match another record. Compare documents before approval.','severity':'warning'})
            c.execute('UPDATE invoices SET validation=? WHERE id=?',(dump(errors),r['id']))
        for did in {r['document_id'] for r in rows}: refresh_status(c,did)

def refresh_status(c,did):
    d=c.execute('SELECT status FROM documents WHERE id=?',(did,)).fetchone()
    if not d or d['status'] not in ('completed','review'):return
    errors=[e for r in c.execute('SELECT validation FROM invoices WHERE document_id=?',(did,)) for e in load(r['validation'])]
    c.execute('UPDATE documents SET status=?,updated_at=? WHERE id=?',('review' if errors else 'completed',now(),did))

def start():
    global pool
    pool=ThreadPoolExecutor(max_workers=config.WORKERS,thread_name_prefix='doc-worker')
    with db() as c:
        c.execute("UPDATE documents SET status='queued',progress=0 WHERE status='processing'")
        ids=[r['id'] for r in c.execute("SELECT id FROM documents WHERE status='queued'")]
    for did in ids: enqueue(did)

def stop():
    global pool
    if pool: pool.shutdown(wait=True);pool=None

def enqueue(did):
    if pool is None: raise RuntimeError('Worker unavailable')
    pool.submit(process,did)

def process(did):
    start_time=perf_counter();oldkeys=[]
    try:
        with db() as c:
            d=c.execute('SELECT * FROM documents WHERE id=?',(did,)).fetchone()
            if not d or d['status']!='queued': return
            c.execute("UPDATE documents SET status='processing',progress=0,error=NULL,updated_at=? WHERE id=?",(now(),did));event(c,did,'processing')
            oldkeys=[r[0] for r in c.execute('SELECT invoice_key FROM invoices WHERE document_id=?',(did,))]
            c.execute('DELETE FROM invoices WHERE document_id=?',(did,));c.execute('DELETE FROM units WHERE document_id=?',(did,));c.execute('DELETE FROM keyword WHERE document_id=?',(did,));refresh_duplicates(c,oldkeys)
        path=Path(d['path']);groups={};active=None;methods={};n=0
        def progress(i,total):
            with db() as c: c.execute('UPDATE documents SET progress=?,updated_at=? WHERE id=?',(min(90,int(i/max(1,total)*90)),now(),did))
        with db() as c: c.execute('INSERT INTO keyword(document_id,source,text) VALUES(?,?,?)',(did,'filename',d['filename']))
        for source,text,method in read_units(path,progress):
            n+=1;methods[method]=methods.get(method,0)+1
            with db() as c:
                c.execute('INSERT INTO units(document_id,source,text,method) VALUES(?,?,?,?)',(did,source,text,method))
                c.execute('INSERT INTO keyword(document_id,source,text) VALUES(?,?,?)',(did,source,text))
            out=extract(text)
            if out['invoice_number']:
                # A supplier-specific key when available; continue a current invoice without supplier.
                inv=str(out['invoice_number']).casefold().strip();supplier=str(out.get('supplier_name') or '').casefold().strip()
                ident=(inv,supplier)
                if active and active[0]==inv and (not supplier or not active[1] or supplier==active[1]): ident=active
                active=ident
            elif method=='spreadsheet' or active is None: active=(f'__unknown_{n}','')
            group=groups.setdefault(active,blank());merge(group,out,source)
        if n==0: raise ProcessingError('No readable document content.')
        prepared=[]
        for record in groups.values():
            errors=validate(record);emb=embedding(' '.join(str(record[f] or '') for f in FIELDS)+' '+ ' '.join(str(x.get('description','')) for x in record['line_items']))
            prepared.append((record,errors,emb,key(record)))
        with db() as c:
            hash_matches=c.execute('SELECT COUNT(*) FROM documents WHERE sha256=? AND id<>?',(d['sha256'],did)).fetchone()[0]
            for record,errors,emb,k in prepared:
                if hash_matches: errors.append({'code':'duplicate_file','field':'document','message':'Identical file already uploaded.','severity':'warning'})
                cursor=c.execute('INSERT INTO invoices(document_id,data,validation,embedding,embedding_model,invoice_key) VALUES(?,?,?,?,?,?)',(did,dump(record),dump(errors),dump(emb) if emb else None,config.EMBED_MODEL if emb else None,k))
                c.execute('INSERT INTO keyword(document_id,source,text) VALUES(?,?,?)',(did,f'invoice:{cursor.lastrowid}', ' '.join(str(record[f] or '') for f in FIELDS)+' '+' '.join(str(x.get('description','')) for x in record['line_items'])))
            c.execute('UPDATE documents SET status=?,progress=100,elapsed=?,methods=?,updated_at=? WHERE id=?',('review' if any(x[1] for x in prepared) else 'completed',round(perf_counter()-start_time,4),dump(methods),now(),did));refresh_duplicates(c,[p[3] for p in prepared]);event(c,did,'finished',f'{n} units; {len(prepared)} invoice records')
    except Exception as e:
        # Failure is visible and retryable; no partial invoice results are published.
        detail=str(e)[:300] if isinstance(e,ProcessingError) else f'{type(e).__name__}: document could not be processed.'
        with db() as c:
            c.execute("UPDATE documents SET status='failed',error=?,elapsed=?,updated_at=? WHERE id=?",(detail,round(perf_counter()-start_time,4),now(),did));event(c,did,'failed',detail)
