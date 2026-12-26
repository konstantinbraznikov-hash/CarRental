"""SQLite storage and demonstration reference data."""
import sqlite3
from pathlib import Path
import hashlib, secrets

SCHEMA = """
CREATE TABLE IF NOT EXISTS Brands(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS CarTypes(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS Cars(id INTEGER PRIMARY KEY, brand_id INTEGER NOT NULL REFERENCES Brands(id), type_id INTEGER NOT NULL REFERENCES CarTypes(id), model TEXT NOT NULL, year INTEGER NOT NULL CHECK(year BETWEEN 1990 AND 2100), plate TEXT NOT NULL UNIQUE, car_value REAL NOT NULL CHECK(car_value>0), base_rate REAL NOT NULL CHECK(base_rate>0));
CREATE TABLE IF NOT EXISTS Clients(id INTEGER PRIMARY KEY, full_name TEXT NOT NULL CHECK(length(trim(full_name))>0), phone TEXT NOT NULL UNIQUE CHECK(phone LIKE '+7%' AND length(phone)=12), address TEXT NOT NULL CHECK(length(trim(address))>0), reg_date TEXT NOT NULL CHECK(date(reg_date) IS NOT NULL));
CREATE TABLE IF NOT EXISTS Rentals(id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES Clients(id), car_id INTEGER NOT NULL REFERENCES Cars(id), issue_date TEXT NOT NULL CHECK(date(issue_date) IS NOT NULL), expected_date TEXT NOT NULL CHECK(date(expected_date) IS NOT NULL AND expected_date>issue_date AND julianday(expected_date)-julianday(issue_date)<=90), return_date TEXT CHECK(return_date IS NULL OR (date(return_date) IS NOT NULL AND return_date>=issue_date)), discount REAL NOT NULL CHECK(discount BETWEEN 0 AND 30), daily_rate REAL NOT NULL CHECK(daily_rate>0), term_coef REAL NOT NULL CHECK(term_coef BETWEEN 0.5 AND 2));
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_car ON Rentals(car_id) WHERE return_date IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_client ON Rentals(client_id) WHERE return_date IS NULL;
CREATE TABLE IF NOT EXISTS FineTypes(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, amount REAL NOT NULL CHECK(amount>0));
CREATE TABLE IF NOT EXISTS RentalFines(id INTEGER PRIMARY KEY, rental_id INTEGER NOT NULL REFERENCES Rentals(id) ON DELETE CASCADE, fine_type_id INTEGER NOT NULL REFERENCES FineTypes(id), amount REAL NOT NULL CHECK(amount>0), UNIQUE(rental_id,fine_type_id));
CREATE TABLE IF NOT EXISTS DiscountLevels(id INTEGER PRIMARY KEY, min_rentals INTEGER NOT NULL UNIQUE CHECK(min_rentals>=0), discount REAL NOT NULL CHECK(discount BETWEEN 0 AND 30));
CREATE TABLE IF NOT EXISTS TermRates(id INTEGER PRIMARY KEY, min_days INTEGER NOT NULL UNIQUE CHECK(min_days>=1), coef REAL NOT NULL CHECK(coef BETWEEN 0.5 AND 2));
CREATE TABLE IF NOT EXISTS AgeRates(id INTEGER PRIMARY KEY, min_age INTEGER NOT NULL UNIQUE CHECK(min_age>=0), coef REAL NOT NULL CHECK(coef BETWEEN 0.5 AND 2));
CREATE TABLE IF NOT EXISTS Users(id INTEGER PRIMARY KEY, login TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, salt TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','manager','client','director')), client_id INTEGER UNIQUE REFERENCES Clients(id) ON DELETE SET NULL, CHECK(role!='client' OR client_id IS NOT NULL));
"""
def password_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 120000).hex()

class SqliteStorage:
    def __init__(self, path='rental.db'):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute('PRAGMA foreign_keys=ON')
        self.conn.executescript(SCHEMA)
        if not self.one('SELECT id FROM Users LIMIT 1'):
            self.seed()

    def all(self, sql, args=()):
        return [dict(row) for row in self.conn.execute(sql,args)]
    def one(self, sql, args=()):
        row=self.conn.execute(sql,args).fetchone()
        return dict(row) if row else None
    def write(self, sql, args=()):
        with self.conn:
            return self.conn.execute(sql,args).lastrowid
    def close(self):
        self.conn.close()
    def create_user(self, login, password, role, client_id=None):
        salt=secrets.token_hex(16)
        return self.write('INSERT INTO Users(login,password_hash,salt,role,client_id) VALUES(?,?,?,?,?)',
                          (login,password_hash(password,salt),salt,role,client_id))
    def seed(self):
        with self.conn:
            for tbl,names in [('Brands',['Toyota','Renault','Kia','Hyundai','Lada']),('CarTypes',['Седан','Кроссовер','Универсал'])]:
                self.conn.executemany(f'INSERT INTO {tbl}(name) VALUES(?)',[(n,) for n in names])
            cars=[(1,1,'Camry',2025,'А123ВС124',3500000,5200),(2,2,'Duster',2019,'В234КМ124',1500000,2600),(3,1,'Rio',2023,'Е345ОР124',1700000,3000),(4,2,'Creta',2022,'К456МН124',2100000,3800),(5,3,'Vesta',2024,'М567РС124',1400000,2500)]
            self.conn.executemany('INSERT INTO Cars(brand_id,type_id,model,year,plate,car_value,base_rate) VALUES(?,?,?,?,?,?,?)',cars)
            self.conn.executemany('INSERT INTO Clients(full_name,phone,address,reg_date) VALUES(?,?,?,?)',[
                ('Иванов Иван Иванович','+79000000001','Красноярск, ул. Мира, 1','2026-01-10'),
                ('Петров Пётр Петрович','+79000000002','Красноярск, ул. Ленина, 2','2026-01-11'),
                ('Сидорова Анна Олеговна','+79000000003','Красноярск, ул. Лесная, 3','2026-01-12')])
            self.conn.executemany('INSERT INTO FineTypes(name,amount) VALUES(?,?)',[('Загрязнение салона',1500),('Повреждение кузова',5000),('Неполный бак',1000)])
            self.conn.executemany('INSERT INTO DiscountLevels(min_rentals,discount) VALUES(?,?)',[(0,0),(2,5),(5,10),(10,15)])
            self.conn.executemany('INSERT INTO TermRates(min_days,coef) VALUES(?,?)',[(1,1),(4,.95),(7,.9),(14,.85),(30,.8)])
            self.conn.executemany('INSERT INTO AgeRates(min_age,coef) VALUES(?,?)',[(0,1.2),(3,1),(7,.9),(10,.8)])
            # Two completed contracts for the first customer (5% loyalty discount).
            self.conn.executemany('INSERT INTO Rentals(client_id,car_id,issue_date,expected_date,return_date,discount,daily_rate,term_coef) VALUES(?,?,?,?,?,?,?,?)',[
                (1,1,'2026-06-01','2026-06-03','2026-06-03',0,6240,1),
                (1,2,'2026-07-01','2026-07-05','2026-07-08',0,2340,.95),
                (2,3,'2026-12-20','2026-12-24',None,0,3000,.95)])
            self.conn.execute('INSERT INTO RentalFines(rental_id,fine_type_id,amount) VALUES(2,1,1500)')
        for login,role,client in [('admin','admin',None),('manager','manager',None),('client','client',1),('director','director',None)]:
            self.create_user(login,'demo123',role,client)
