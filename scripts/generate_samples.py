"""Create synthetic, fully labeled demo files; no customer data."""
import json,csv,sys
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from openpyxl import Workbook
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'samples'
FIELDS=['invoice_number','invoice_date','supplier_name','customer_name','subtotal','tax','total','currency']
HEAD=['Invoice Number','Invoice Date','Supplier','Customer','Subtotal','Tax','Total','Currency','Description','Quantity','Unit Price','Line Amount']

def invoice(num,supplier='Northstar Office',customer='Atlas Studio',subtotal='100.00',tax='5.00',total='105.00',item='Office paper',qty='2',price='50.00'):
    return dict(zip(FIELDS,[num,'2026-12-20',supplier,customer,subtotal,tax,total,'USD']))|{'line_items':[{'description':item,'quantity':qty,'unit_price':price,'amount':subtotal}]}

def lines(r):
    a=[f'{h}: {r[k]}' for h,k in zip(HEAD,FIELDS) if r[k] is not None]
    for i in r['line_items']:a.append(' | '.join(str(i[k]) for k in ('description','quantity','unit_price','amount')))
    return a

def pdf(path,records):
    c=canvas.Canvas(str(path),pagesize=letter)
    for r in records:
        c.setFont('Helvetica-Bold',19);c.drawString(50,746,'INVOICE');c.setFont('Helvetica',13)
        for j,line in enumerate(lines(r)):c.drawString(50,700-j*24,line)
        c.showPage()
    c.save()

def font(size):
    for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','C:/Windows/Fonts/arial.ttf','/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf']:
        if Path(p).exists():return ImageFont.truetype(p,size)
    return ImageFont.load_default(size=size)

def image(r,degraded=False):
    im=Image.new('RGB',(1450,1100),'#ffffff' if not degraded else '#e7e3db');d=ImageDraw.Draw(im);d.text((60,35),'INVOICE',font=font(52),fill='#111111')
    for j,line in enumerate(lines(r)):
        d.text((60,130+j*79),line,font=font(39),fill='#222222' if not degraded else '#555555')
    if degraded: im=im.resize((1000,760)).filter(ImageFilter.GaussianBlur(.65))
    return im

def row(r):return [r[k] for k in FIELDS]+[r['line_items'][0][k] for k in ('description','quantity','unit_price','amount')]

def generate():
    OUT.mkdir(exist_ok=True);labels={}
    a=invoice('INV-1001');pdf(OUT/'invoice_reference.pdf',[a]);labels['invoice_reference.pdf']=[a]
    b=invoice('INV-1002','Harbor Supply',item='Printer toner');c=invoice('INV-1003','Cedar Logistics',item='Shipping cartons')
    pdf(OUT/'two_invoices.pdf',[b,c]);labels['two_invoices.pdf']=[b,c]
    d=invoice('INV-1004','Summit Goods',item='Desk mats');image(d).save(OUT/'invoice_photo.jpg',quality=85);labels['invoice_photo.jpg']=[d]
    e=invoice('INV-1005','Riverside Paper',item='Copy paper');image(e,True).save(OUT/'degraded_scan.png');labels['degraded_scan.png']=[e]
    f=invoice('INV-1006','Pine Office',item='Folders');image(f).save(OUT/'scanned_invoice.pdf','PDF',resolution=150);labels['scanned_invoice.pdf']=[f]
    g=invoice('INV-1007','Metro Supply',item='Labels');h=invoice('INV-1008','Evergreen Goods',item='Pens');image(g).save(OUT/'multi_frame.tiff',save_all=True,append_images=[image(h)],compression='tiff_deflate');labels['multi_frame.tiff']=[g,h]
    wb=Workbook();ws=wb.active;ws.title='December';ws.append(HEAD);ws.append(row(a));i=invoice('INV-1009','Orchid Office',item='Notebooks');ws=wb.create_sheet('Other');ws.append(HEAD);ws.append(row(i));wb.save(OUT/'invoice_register.xlsx');labels['invoice_register.xlsx']=[a,i]
    j=invoice('INV-1010','Maple Traders',total='108.00',item='Envelopes');j['customer_name']=None
    with (OUT/'needs_review.csv').open('w',encoding='utf-8',newline='') as stream: w=csv.writer(stream);w.writerow(HEAD);w.writerow(row(j))
    labels['needs_review.csv']=[j]
    try:
        import xlwt
        k=invoice('INV-1011','Lakefront Imports',item='Tape');w=xlwt.Workbook();s=w.add_sheet('Ledger')
        for ri,values in enumerate([HEAD,row(k)]):
            for ci,v in enumerate(values): s.write(ri,ci,v)
        w.save(str(OUT/'legacy_register.xls'));labels['legacy_register.xls']=[k]
    except ImportError:pass
    (OUT/'corrupted.pdf').write_bytes(b'%PDF-1.7\nThis file is deliberately corrupt.')
    (OUT/'labels.json').write_text(json.dumps(labels,indent=2),encoding='utf-8')
    return labels
if __name__=='__main__':generate()
