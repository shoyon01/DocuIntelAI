from decimal import Decimal
from .extraction import FIELDS, NUMERIC, number, canonical
TOL=Decimal('0.02')
def decimal(value):
    n=number(value);return Decimal(n) if n is not None else None

def validate(record):
    errors=[]
    def add(code,field,message,severity='error'): errors.append(dict(code=code,field=field,message=message,severity=severity))
    for f in FIELDS:
        if record.get(f) is None or record.get(f)=='': add('missing',f,f'{f.replace("_"," ")} is missing.')
        elif f in NUMERIC and decimal(record[f]) is None: add('invalid_number',f,'Expected an unambiguous numeric amount.')
    amounts={f:decimal(record.get(f)) for f in NUMERIC}
    for f,v in amounts.items():
        if v is not None and v<0: add('negative',f,'Negative amount requires review.','warning')
    if all(v is not None for v in amounts.values()) and abs(amounts['subtotal']+amounts['tax']-amounts['total'])>TOL:
        add('total_mismatch','total','Subtotal + tax does not equal total.')
    items=record.get('line_items',[])
    if not items: add('missing_items','line_items','No line items extracted.','warning')
    item_amounts=[]
    for i,item in enumerate(items):
        q,p,a=(decimal(item.get(x)) for x in ('quantity','unit_price','amount'))
        if None in (q,p,a): add('incomplete_item',f'line_items[{i}]','Missing or invalid line item quantity, price or amount.')
        elif abs(q*p-a)>TOL: add('item_mismatch',f'line_items[{i}]','Quantity × unit price does not equal line amount.')
        if any(x is not None and x<0 for x in (q,p,a)): add('negative_item',f'line_items[{i}]','Negative line item requires review.','warning')
        item_amounts.append(a)
    if items and all(x is not None for x in item_amounts) and amounts['subtotal'] is not None and abs(sum(item_amounts)-amounts['subtotal'])>TOL:
        add('subtotal_mismatch','subtotal','Line item amounts do not sum to subtotal.')
    for w in record.get('warnings',[]): add('extraction_warning','extraction',w,'warning')
    return errors

def verify(left,right):
    results=[]
    for f in FIELDS:
        a,b=left.get(f),right.get(f)
        if a is None or b is None: status='missing'
        elif f in NUMERIC:
            x,y=decimal(a),decimal(b);status='match' if x is not None and y is not None and abs(x-y)<=TOL else 'mismatch'
        else: status='match' if canonical(f,a)==canonical(f,b) else 'mismatch'
        results.append(dict(field=f,left=a,right=b,status=status))
    # Compare multiset of normalized line items; do not silently align by row order.
    def signature(r):
        return sorted((str(i.get('description','')).casefold().strip(),*(str(decimal(i.get(k)).normalize()) if decimal(i.get(k)) is not None else '?' for k in ('quantity','unit_price','amount'))) for i in r.get('line_items',[]))
    a,b=signature(left),signature(right)
    results.append(dict(field='line_items',left=len(a),right=len(b),status='missing' if not a or not b else 'match' if a==b else 'mismatch'))
    return results
