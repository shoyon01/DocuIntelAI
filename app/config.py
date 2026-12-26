import os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv('DOCUINTEL_DATA', ROOT / 'data')).resolve()
MAX_BYTES = int(os.getenv('MAX_UPLOAD_MB', '150')) * 1024 * 1024
MAX_PAGES = int(os.getenv('MAX_PAGES', '2000'))
MAX_ROWS = int(os.getenv('MAX_ROWS', '100000'))
OCR_COMMAND = os.getenv('TESSERACT_CMD', 'tesseract')
OLLAMA = os.getenv('OLLAMA_URL', 'http://127.0.0.1:11434').rstrip('/')
AI_MODEL = os.getenv('AI_MODEL', '')
EMBED_MODEL = os.getenv('EMBED_MODEL', '')
WORKERS = max(1, min(4, int(os.getenv('WORKERS', '2'))))
ALLOWED = {'.pdf','.jpg','.jpeg','.png','.tif','.tiff','.xlsx','.xls','.csv'}
