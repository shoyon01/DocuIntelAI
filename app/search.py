import math,re,httpx
from . import config
from .db import db,load,public

def embedding(text):
    if not config.EMBED_MODEL: return None
    try:
        r=httpx.post(config.OLLAMA+'/api/embed',json={'model':config.EMBED_MODEL,'input':text[:10000]},timeout=60);r.raise_for_status()
        v=r.json()['embeddings'][0]
        if not isinstance(v,list) or not v or not all(isinstance(x,(float,int)) and math.isfinite(x) for x in v): return None
        return v
    except (httpx.HTTPError,ValueError,KeyError,IndexError,TypeError): return None

def cosine(a,b):
    if not a or not b or len(a)!=len(b): return -1
    denom=math.sqrt(sum(x*x for x in a)*sum(y*y for y in b))
    return sum(x*y for x,y in zip(a,b))/denom if denom else -1

def document_search(q,mode,limit=30):
    with db() as c:
        if not q.strip(): return {'mode':mode,'results':[public(r) for r in c.execute('SELECT * FROM documents ORDER BY created_at DESC LIMIT ?',(limit,))]}
        if mode=='semantic':
            vec=embedding(q)
            if vec is None: raise ValueError('Semantic search needs local Ollama plus EMBED_MODEL. See README.')
            candidates={}
            for r in c.execute('SELECT document_id,embedding FROM invoices WHERE embedding IS NOT NULL AND embedding_model=?',(config.EMBED_MODEL,)):
                score=cosine(vec,load(r['embedding']));did=r['document_id']
                if score>0: candidates[did]=max(score,candidates.get(did,-1))
            if not candidates: return {'mode':mode,'results':[],'note':'No matching indexed invoices. Reprocess after enabling embeddings.'}
            return {'mode':mode,'results':[{**public(c.execute('SELECT * FROM documents WHERE id=?',(did,)).fetchone()),'score':round(score,4)} for did,score in sorted(candidates.items(),key=lambda x:-x[1])[:limit]]}
        tokens=re.findall(r'\w+',q,flags=re.UNICODE)[:20]
        if not tokens:return {'mode':mode,'results':[]}
        match=' AND '.join('"'+t+'"*' for t in tokens)
        scores={}
        for r in c.execute('SELECT document_id,bm25(keyword) AS rank FROM keyword WHERE keyword MATCH ? ORDER BY rank LIMIT 1000',(match,)):
            scores.setdefault(r['document_id'],r['rank'])
        return {'mode':'keyword','results':[{**public(c.execute('SELECT * FROM documents WHERE id=?',(did,)).fetchone()),'score':round(score,4)} for did,score in list(scores.items())[:limit]]}
