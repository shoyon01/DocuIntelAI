import sqlite3, json
from contextlib import contextmanager
from datetime import datetime,timezone
from . import config

def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def dump(value): return json.dumps(value,ensure_ascii=False,allow_nan=False)
def load(value): return json.loads(value) if value else None

@contextmanager
def db():
    config.DATA.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(config.DATA/'docuintel.sqlite3',timeout=30)
    c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA busy_timeout=30000')
    try:
        yield c;c.commit()
    except Exception: c.rollback();raise
    finally: c.close()

def init():
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript('''CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, filename TEXT NOT NULL, path TEXT NOT NULL, sha256 TEXT NOT NULL, size INTEGER NOT NULL, status TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, elapsed REAL, methods TEXT);
        CREATE TABLE IF NOT EXISTS units(id INTEGER PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, source TEXT NOT NULL, text TEXT NOT NULL, method TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS invoices(id INTEGER PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, data TEXT NOT NULL, validation TEXT NOT NULL, embedding TEXT, embedding_model TEXT, invoice_key TEXT);
        CREATE INDEX IF NOT EXISTS invoice_key_idx ON invoices(invoice_key);
        CREATE INDEX IF NOT EXISTS doc_hash_idx ON documents(sha256);
        CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, timestamp TEXT NOT NULL, event TEXT NOT NULL, detail TEXT NOT NULL);
        CREATE VIRTUAL TABLE IF NOT EXISTS keyword USING fts5(document_id UNINDEXED, source UNINDEXED, text);
        ''')

def event(c,did,name,detail=''): c.execute('INSERT INTO history(document_id,timestamp,event,detail) VALUES(?,?,?,?)',(did,now(),name,detail))
def public(row):
    d=dict(row);d.pop('path',None);d['methods']=load(d.get('methods')) or {};return d

def row_invoice(row):
    r=dict(row);return {'id':r['id'],'document_id':r['document_id'],'data':load(r['data']),'validation':load(r['validation'])}
