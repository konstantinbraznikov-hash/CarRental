"""Role-based domain services, independent of Tkinter."""
from datetime import date
import hmac
from .db import password_hash
from .rules import date_iso, duration, normalize_phone, normalize_plate, positive, text_required, money, cost, status

class RentalService:
    def __init__(self,db,year=2026):
        self.db=db
        self.year=year
        self.user=None
    def login(self,login,password):
        row=self.db.one('SELECT * FROM Users WHERE login=?',(login.strip(),))
        self.user=None
        if not row or not hmac.compare_digest(row['password_hash'],password_hash(password,row['salt'])):
            raise ValueError('Неверный логин или пароль')
        self.user=row
        return row['role']
    def require(self,*roles):
        if not self.user or self.user['role'] not in roles: raise PermissionError('Недостаточно прав')
    def register(self,login,password,phone):
        login=text_required(login)
        if len(password)<6: raise ValueError('Пароль должен содержать не менее 6 символов')
        c=self.db.one('SELECT id FROM Clients WHERE phone=?',(normalize_phone(phone),))
        if not c: raise ValueError('Сначала зарегистрируйтесь у менеджера')
        return self.db.create_user(login,password,'client',c['id'])
    def lookup(self,table):
        if table not in ('Brands','CarTypes','FineTypes','DiscountLevels','TermRates','AgeRates','Clients','Users'):
            raise ValueError('Неизвестный справочник')
        if table=='Clients': self.require('manager','director')
        elif table=='Users': self.require('admin')
        else: self.require('admin','manager','director','client')
        cols='id, login, role, client_id' if table=='Users' else '*'
        return self.db.all(f'SELECT {cols} FROM {table} ORDER BY id')
    def add_named(self,table,name,amount=None):
        self.require('admin')
        name=text_required(name)
        if table in ('Brands','CarTypes'): return self.db.write(f'INSERT INTO {table}(name) VALUES(?)',(name,))
        if table=='FineTypes': return self.db.write('INSERT INTO FineTypes(name,amount) VALUES(?,?)',(name,positive(amount)))
        raise ValueError('Неизвестный справочник')
    def set_scale(self,table,threshold,value):
        self.require('admin')
        columns={'DiscountLevels':('min_rentals','discount',0,30,0),'TermRates':('min_days','coef',.5,2,1),'AgeRates':('min_age','coef',.5,2,0)}
        if table not in columns: raise ValueError('Неизвестная шкала')
        key,val,lo,hi,minkey=columns[table]
        threshold=int(threshold); value=float(str(value).replace(',','.'))
        if threshold<minkey or not lo<=value<=hi: raise ValueError('Значение вне допустимого диапазона')
        self.db.write(f'INSERT INTO {table}({key},{val}) VALUES(?,?) ON CONFLICT({key}) DO UPDATE SET {val}=excluded.{val}',(threshold,value))
    def add_car(self,brand,kind,model,year,plate,value,rate):
        self.require('admin')
        year=int(year)
        if not 1990<=year<=self.year: raise ValueError('Недопустимый год выпуска')
        return self.db.write('INSERT INTO Cars(brand_id,type_id,model,year,plate,car_value,base_rate) VALUES(?,?,?,?,?,?,?)',
             (int(brand),int(kind),text_required(model),year,normalize_plate(plate),positive(value),positive(rate)))
    def delete_car(self,id):
        self.require('admin'); self.db.write('DELETE FROM Cars WHERE id=?',(id,))
    def add_client(self,name,phone,address):
        self.require('manager')
        if not all(s.replace('-','').isalpha() for s in text_required(name).split()) or len(name.split())<2:
            raise ValueError('Введите фамилию и имя буквами')
        return self.db.write('INSERT INTO Clients(full_name,phone,address,reg_date) VALUES(?,?,?,?)',
            (' '.join(name.split()),normalize_phone(phone),text_required(address),date.today().isoformat()))
    def delete_client(self,id):
        self.require('manager'); self.db.write('DELETE FROM Clients WHERE id=?',(id,))
    def tier(self,table,key,col,value):
        if (table,key,col) not in (("DiscountLevels","min_rentals","discount"),("TermRates","min_days","coef"),("AgeRates","min_age","coef")): raise ValueError("Неизвестная шкала")
        row=self.db.one(f'SELECT {col} FROM {table} WHERE {key}<=? ORDER BY {key} DESC LIMIT 1',(value,))
        return row[col] if row else (0 if col=='discount' else 1)
    def discount(self,client):
        count=self.db.one('SELECT count(*) n FROM Rentals WHERE client_id=? AND return_date IS NOT NULL',(client,))['n']
        return self.tier('DiscountLevels','min_rentals','discount',count)
    def daily(self,car):
        return money(car['base_rate']*self.tier('AgeRates','min_age','coef',self.year-car['year']))
    def cars(self,available=False):
        self.require('admin','manager','director','client')
        rows=self.db.all('SELECT c.*,b.name brand,t.name car_type,r.id active_rental,r.expected_date FROM Cars c JOIN Brands b ON c.brand_id=b.id JOIN CarTypes t ON c.type_id=t.id LEFT JOIN Rentals r ON r.car_id=c.id AND r.return_date IS NULL ORDER BY c.id')
        if available or self.user['role']=='client': rows=[r for r in rows if r['active_rental'] is None]
        for r in rows:
            r['daily']=self.daily(r)
            r['status']='Свободен' if r['active_rental'] is None else ('Просрочен' if r['expected_date']<date.today().isoformat() else 'В прокате')
        return rows
    def quote(self,car_id,days,client_id=None):
        self.require('manager','client','director','admin')
        if self.user['role']=='client': client_id=self.user['client_id']
        days=int(days)
        if not 1<=days<=90: raise ValueError('Срок от 1 до 90 суток')
        car=self.db.one('SELECT * FROM Cars WHERE id=?',(car_id,))
        if not car: raise ValueError('Автомобиль не найден')
        daily=self.daily(car); coef=self.tier('TermRates','min_days','coef',days); disc=self.discount(client_id) if client_id else 0
        return dict(daily=daily,coef=coef,discount=disc,**cost(daily,days,coef,disc))
    def issue(self,client,car,start,end):
        self.require('manager'); start,end=date_iso(start),date_iso(end)
        days=duration(start,end,90)
        if not self.db.one('SELECT id FROM Clients WHERE id=?',(client,)): raise ValueError('Клиент не найден')
        if self.db.one('SELECT id FROM Rentals WHERE car_id=? AND return_date IS NULL',(car,)): raise ValueError('Автомобиль занят')
        if self.db.one('SELECT id FROM Rentals WHERE client_id=? AND return_date IS NULL',(client,)): raise ValueError('У клиента уже есть незавершённый прокат')
        q=self.quote(car,days,client)
        return self.db.write('INSERT INTO Rentals(client_id,car_id,issue_date,expected_date,discount,daily_rate,term_coef) VALUES(?,?,?,?,?,?,?)',
          (client,car,start,end,q['discount'],float(q['daily']),q['coef']))
    def accept(self,rental,end,fine_ids=()):
        self.require('manager'); end=date_iso(end)
        r=self.db.one('SELECT * FROM Rentals WHERE id=?',(rental,))
        if not r or r['return_date']: raise ValueError('Нет открытого проката')
        if end<r['issue_date']: raise ValueError('Возврат раньше выдачи')
        with self.db.conn:
            for fid in set(fine_ids):
                fine=self.db.one('SELECT * FROM FineTypes WHERE id=?',(fid,))
                if not fine: raise ValueError('Штраф не найден')
                self.db.conn.execute('INSERT INTO RentalFines(rental_id,fine_type_id,amount) VALUES(?,?,?)',(rental,fid,fine['amount']))
            self.db.conn.execute('UPDATE Rentals SET return_date=? WHERE id=?',(end,rental))
        return self.total(self.db.one('SELECT * FROM Rentals WHERE id=?',(rental,)))
    def total(self,r):
        days=duration(r['issue_date'],r['expected_date'])
        late=max(0,(date.fromisoformat(r['return_date'])-date.fromisoformat(r['expected_date'])).days) if r['return_date'] else 0
        fine=self.db.one('SELECT COALESCE(sum(amount),0) n FROM RentalFines WHERE rental_id=?',(r['id'],))['n']
        return cost(r['daily_rate'],days,r['term_coef'],r['discount'],late,fine)
    def rentals(self,start=None,end=None,search='',state='Все'):
        self.require('manager','client','director')
        if start: start=date_iso(start)
        if end: end=date_iso(end)
        if start and end and start>end: raise ValueError('Начало периода позже конца')
        rows=self.db.all('SELECT r.*,cl.full_name,b.name||\' \'||c.model vehicle FROM Rentals r JOIN Clients cl ON cl.id=r.client_id JOIN Cars c ON c.id=r.car_id JOIN Brands b ON b.id=c.brand_id ORDER BY r.id DESC')
        result=[]
        for r in rows:
            if self.user['role']=='client' and r['client_id']!=self.user['client_id']: continue
            r['status']=status(r)
            if (start and r['issue_date']<start) or (end and r['issue_date']>end) or (state!='Все' and state!=r['status']): continue
            if search.casefold() not in (r['full_name']+' '+r['vehicle']).casefold(): continue
            r.update(self.total(r)); result.append(r)
        return result
    def summary(self,start=None,end=None,search=''):
        self.require('director')
        rows=self.rentals(start,end,search)
        completed=[r for r in rows if r['return_date']]
        revenue=sum((r['total'] for r in completed),money(0))
        return dict(deals=len(rows),completed=len(completed),revenue=revenue,average=money(revenue/len(completed)) if completed else money(0),
                    fines=sum((r['fines']+r['overdue'] for r in completed),money(0)))
