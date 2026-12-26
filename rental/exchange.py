"""CSV reports and client import with explicit modes."""
import csv
from .rules import normalize_phone

def export_report(service,path,start=None,end=None,search=''):
    service.require('director')
    rows=service.rentals(start,end,search)
    columns=['id','full_name','vehicle','issue_date','expected_date','return_date','status','rent','overdue','fines','total']
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore',delimiter=';')
        writer.writeheader(); writer.writerows(rows)
    return len(rows)

def import_clients(service,path,mode='auto'):
    service.require('manager')
    if mode not in ('auto','normalize'): raise ValueError('Неизвестный режим')
    result={'accepted':0,'errors':[],'changes':[]}
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f,delimiter=';')
        if not reader.fieldnames or not {'full_name','phone','address'}<=set(reader.fieldnames):
            raise ValueError('Нужны столбцы full_name;phone;address')
        for n,row in enumerate(reader,2):
            try:
                raw=row['phone']
                phone=normalize_phone(raw)
                if mode=='auto' and raw!=phone: raise ValueError('Телефон должен быть строго +7XXXXXXXXXX')
                service.add_client(row['full_name'],phone,row['address'])
                result['accepted']+=1
                if raw!=phone: result['changes'].append(f'Строка {n}: {raw} -> {phone}')
            except (ValueError,TypeError) as e: result['errors'].append(f'Строка {n}: {e}')
            except Exception as e:
                import sqlite3
                if isinstance(e,sqlite3.IntegrityError): result['errors'].append(f'Строка {n}: повтор или нарушение целостности')
                else: raise
    return result
