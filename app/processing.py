"""Bounded, page/row-wise document reading. OCR is local, no remote transfer."""
import csv, io, subprocess, tempfile, re, zipfile
from pathlib import Path
import fitz
from PIL import Image, ImageOps, ImageFilter, ImageSequence
from openpyxl import load_workbook
import xlrd
from . import config

Image.MAX_IMAGE_PIXELS = 40_000_000

class ProcessingError(Exception): pass

def ocr(image):
    image = ImageOps.exif_transpose(image).convert('L')
    if image.width < 1200:
        scale = min(3, 1200 / max(1,image.width))
        image = image.resize((int(image.width*scale), int(image.height*scale)),Image.Resampling.LANCZOS)
    image.thumbnail((3500,3500))
    image = ImageOps.autocontrast(image).filter(ImageFilter.MedianFilter(3))
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'page.png'; image.save(p)
        try:
            args=[config.OCR_COMMAND,str(p),'stdout','--psm','6','-l','eng']
            res=subprocess.run(args,capture_output=True,timeout=90,check=True)
            return res.stdout.decode('utf-8',errors='replace').strip()
        except FileNotFoundError as exc: raise ProcessingError('Tesseract not found. Install it or configure TESSERACT_CMD.') from exc
        except subprocess.TimeoutExpired as exc: raise ProcessingError('OCR timed out.') from exc
        except subprocess.CalledProcessError as exc: raise ProcessingError('Tesseract failed to read image.') from exc

def clean(value):
    if value is None: return ''
    if hasattr(value,'isoformat'): return value.isoformat().split('T')[0]
    return str(value).strip()

def read_units(path, progress=lambda *a: None):
    """Yields (source label, text, method); never renders all PDF pages at once."""
    ext=path.suffix.lower()
    if ext=='.pdf':
        with fitz.open(path) as doc:
            if doc.needs_pass: raise ProcessingError('Encrypted PDF is not supported.')
            if not 0<len(doc)<=config.MAX_PAGES: raise ProcessingError('PDF page limit exceeded or empty.')
            for i,page in enumerate(doc,1):
                text=page.get_text('text',sort=True).strip(); method='digital'
                if len(re.sub(r'\W','',text))<20:
                    scale=min(2.5, 3500/max(1,page.rect.width,page.rect.height))
                    pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False)
                    text=ocr(Image.frombytes('RGB',(pix.width,pix.height),pix.samples)); method='ocr'
                yield f'page {i}',text,method
                progress(i,len(doc))
    elif ext in {'.jpg','.jpeg','.png','.tif','.tiff'}:
        with Image.open(path) as img:
            n=getattr(img,'n_frames',1)
            if n>config.MAX_PAGES: raise ProcessingError('Image frame limit exceeded.')
            for i,frame in enumerate(ImageSequence.Iterator(img),1):
                yield f'frame {i}',ocr(frame.copy()),'ocr'; progress(i,n)
    elif ext in {'.csv','.xlsx','.xls'}:
        yield from spreadsheet_units(path,progress)
    else: raise ProcessingError('Unsupported file extension.')

def spreadsheet_units(path,progress):
    ext=path.suffix.lower(); workbook=None
    if ext=='.csv':
        def rows():
            with path.open(encoding='utf-8-sig',newline='') as stream:
                sample=stream.read(4096);stream.seek(0)
                try: dialect=csv.Sniffer().sniff(sample,delimiters=',;\t')
                except csv.Error: dialect=csv.excel
                yield from csv.reader(stream,dialect)
        sheets=[('CSV',rows())]
    elif ext=='.xlsx':
        with zipfile.ZipFile(path) as archive:
            if sum(x.file_size for x in archive.infolist())>500*1024*1024: raise ProcessingError('Expanded workbook exceeds size limit.')
        workbook=load_workbook(path,read_only=True,data_only=True)
        sheets=[(s.title,s.iter_rows(values_only=True)) for s in workbook.worksheets]
    else:
        workbook=xlrd.open_workbook(str(path),on_demand=True)
        def xls_rows(s):
            for i in range(s.nrows):
                yield [xlrd.xldate.xldate_as_datetime(c.value,workbook.datemode) if c.ctype==xlrd.XL_CELL_DATE else c.value for c in s.row(i)]
        sheets=[(s.name,xls_rows(s)) for s in workbook.sheets()]
    count=0
    try:
        for si,(name,rows_iter) in enumerate(sheets,1):
            headers=None
            for row_num,row in enumerate(rows_iter,1):
                count+=1
                if count>config.MAX_ROWS: raise ProcessingError('Spreadsheet row limit exceeded.')
                values=[clean(v) for v in row]
                if not any(values): continue
                if len(values)>256: raise ProcessingError('Spreadsheet column limit exceeded.')
                if headers is None: headers=values; continue
                text='\n'.join(f'{h}: {v}' for h,v in zip(headers,values) if h and v)
                if text: yield f'{name} row {row_num}',text,'spreadsheet'
            progress(si,len(sheets))
    finally:
        if ext=='.xlsx' and workbook: workbook.close()
        if ext=='.xls' and workbook: workbook.release_resources()
