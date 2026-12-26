"""Pure validation and calculation functions."""
import re
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

def date_iso(value):
    value=str(value).strip()
    for fmt in ('%d.%m.%Y','%Y-%m-%d'):
        try: return datetime.strptime(value,fmt).date().isoformat()
        except ValueError: pass
    raise ValueError('Введите дату в формате ДД.ММ.ГГГГ')
def date_gui(value):
    return date.fromisoformat(value).strftime('%d.%m.%Y') if value else ''
def duration(start,end, maximum=None):
    n=(date.fromisoformat(date_iso(end))-date.fromisoformat(date_iso(start))).days
    if n<1 or (maximum and n>maximum):
        raise ValueError('Срок проката должен быть от 1 до 90 суток' if maximum else 'Дата окончания должна быть позже начала')
    return n
def normalize_phone(value):
    digits=re.sub(r'\D','',str(value))
    if len(digits)==11 and digits[0] in '78': return '+7'+digits[1:]
    raise ValueError('Телефон: +7 (XXX) XXX-XX-XX')
def normalize_plate(value):
    plate=re.sub(r'\s','',value).upper()
    if not re.fullmatch(r'[АВЕКМНОРСТУХ]\d{3}[АВЕКМНОРСТУХ]{2}\d{2,3}',plate):
        raise ValueError('Госномер: А123ВС124')
    return plate
def positive(value):
    try: number=Decimal(str(value).replace(',','.'))
    except Exception: raise ValueError('Введите число') from None
    if not number.is_finite() or number<=0: raise ValueError('Число должно быть положительным')
    return float(number)
def text_required(value):
    value=str(value).strip()
    if not value: raise ValueError('Обязательное поле не заполнено')
    return value
def money(value):
    return Decimal(str(value)).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
def cost(daily,days,coef,discount,late=0,fines=0):
    d,t,s=map(lambda x: Decimal(str(x)), (daily,coef,discount))
    rent=money(d*days*t*(1-s/100))
    overdue=money(d*late*Decimal('1.5'))
    fine=money(fines)
    return dict(rent=rent,overdue=overdue,fines=fine,total=rent+overdue+fine)
def status(rental,today=None):
    if rental['return_date']: return 'Завершён'
    return 'Просрочен' if rental['expected_date']<(today or date.today().isoformat()) else 'В прокате'
