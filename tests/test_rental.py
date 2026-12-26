import csv, tempfile, unittest, sqlite3
from pathlib import Path
from decimal import Decimal
from rental.db import SqliteStorage
from rental.service import RentalService
from rental.rules import cost,date_iso,date_gui,duration,normalize_phone,normalize_plate,status,positive
from rental.exchange import import_clients,export_report

class TestRules(unittest.TestCase):
    def test_camry(self): self.assertEqual(cost(6240,14,.85,5)['total'],Decimal('70543.20'))
    def test_discount10(self): self.assertEqual(cost(6240,14,.85,10)['total'],Decimal('66830.40'))
    def test_duster(self): self.assertEqual(cost(2340,4,.95,5,3,1500)['total'],Decimal('20477.40'))
    def test_late(self): self.assertEqual(cost(3360,7,.9,0,1)['overdue'],Decimal('5040.00'))
    def test_date(self): self.assertEqual(date_iso('26.12.2026'),'2026-12-26')
    def test_date_back(self): self.assertEqual(date_gui('2026-12-26'),'26.12.2026')
    def test_invalid_date(self): self.assertRaises(ValueError,date_iso,'31.02.2026')
    def test_duration(self): self.assertEqual(duration('01.07.2026','15.07.2026',90),14)
    def test_same_day(self): self.assertRaises(ValueError,duration,'01.07.2026','01.07.2026',90)
    def test_long(self): self.assertRaises(ValueError,duration,'01.01.2026','05.05.2026',90)
    def test_phone(self): self.assertEqual(normalize_phone('8 (900) 000-00-01'),'+79000000001')
    def test_bad_phone(self): self.assertRaises(ValueError,normalize_phone,'123')
    def test_plate(self): self.assertEqual(normalize_plate('а 123 вс 124'),'А123ВС124')
    def test_bad_plate(self): self.assertRaises(ValueError,normalize_plate,'ABC')
    def test_positive(self): self.assertEqual(positive('12,5'),12.5)
    def test_zero(self): self.assertRaises(ValueError,positive,'0')
    def test_status(self): self.assertEqual(status({'return_date':None,'expected_date':'2026-12-24'},'2026-12-26'),'Просрочен')

class TestSystem(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.path=Path(self.temp.name)
        self.db=SqliteStorage(self.path/'test.db'); self.s=RentalService(self.db)
        self.s.login('manager','demo123')
    def tearDown(self):
        self.db.close(); self.temp.cleanup()
    def test_tables(self): self.assertEqual(self.db.one("SELECT count(*) n FROM sqlite_master WHERE type='table'")['n'],11)
    def test_admin_login(self): self.assertEqual(self.s.login('admin','demo123'),'admin')
    def test_wrong_password(self): self.assertRaises(ValueError,self.s.login,'admin','invalid')
    def test_hash(self): self.assertNotEqual(self.db.one("SELECT password_hash FROM Users WHERE login='admin'")['password_hash'],'demo123')
    def test_add_client(self): self.assertGreater(self.s.add_client('Иванова Анна','89000000004','Красноярск'),3)
    def test_duplicate_phone(self): self.assertRaises(sqlite3.IntegrityError,self.s.add_client,'Иванова Анна','89000000001','Красноярск')
    def test_empty_name(self): self.assertRaises(ValueError,self.s.add_client,'','89000000004','Красноярск')
    def test_car_role(self): self.assertRaises(PermissionError,self.s.add_car,1,1,'X',2025,'А111АА124',10000,100)
    def test_new_car(self):
        self.s.login('admin','demo123')
        self.assertGreater(self.s.add_car(1,1,'Corolla',2025,'А111АА124',1000000,2000),5)
    def test_bad_year(self):
        self.s.login('admin','demo123'); self.assertRaises(ValueError,self.s.add_car,1,1,'X',1980,'А111АА124',10000,100)
    def test_discount(self): self.assertEqual(self.s.discount(1),5)
    def test_quote(self): self.assertEqual(self.s.quote(1,14,1)['total'],Decimal('70543.20'))
    def test_issue(self):
        rid=self.s.issue(1,1,'01.12.2026','15.12.2026')
        self.assertEqual(self.db.one('SELECT discount FROM Rentals WHERE id=?',(rid,))['discount'],5)
    def test_busy_car(self): self.assertRaises(ValueError,self.s.issue,1,3,'26.12.2026','30.12.2026')
    def test_busy_client(self): self.assertRaises(ValueError,self.s.issue,2,1,'26.12.2026','30.12.2026')
    def test_return(self):
        rid=self.s.issue(1,2,'01.12.2026','05.12.2026')
        self.assertEqual(self.s.accept(rid,'08.12.2026',[1])['total'],Decimal('20477.40'))
    def test_early_return(self):
        rid=self.s.issue(1,1,'01.12.2026','05.12.2026')
        self.assertRaises(ValueError,self.s.accept,rid,'30.11.2026')
    def test_atomic_return(self):
        rid=self.s.issue(1,1,'01.12.2026','05.12.2026')
        self.assertRaises(ValueError,self.s.accept,rid,'06.12.2026',[1,999])
        self.assertEqual(self.db.one('SELECT count(*) n FROM RentalFines WHERE rental_id=?',(rid,))['n'],0)
    def test_active_index(self):
        self.assertRaises(sqlite3.IntegrityError,self.db.write,"INSERT INTO Rentals(client_id,car_id,issue_date,expected_date,discount,daily_rate,term_coef) VALUES(1,3,'2026-12-25','2026-12-26',0,100,1)")
    def test_fk_delete(self): self.assertRaises(sqlite3.IntegrityError,self.s.delete_client,1)
    def test_client_scope(self):
        self.s.login('client','demo123'); self.assertTrue(all(x['client_id']==1 for x in self.s.rentals()))
    def test_client_catalog(self):
        self.s.login('client','demo123'); self.assertEqual(len(self.s.cars()),4)
    def test_client_issue_denied(self):
        self.s.login('client','demo123'); self.assertRaises(PermissionError,self.s.issue,1,1,'01.12.2026','05.12.2026')
    def test_summary(self):
        self.s.login('director','demo123'); result=self.s.summary()
        self.assertEqual(result['revenue'],Decimal('33402.00'))
    def test_filter(self):
        self.s.login('director','demo123'); self.assertEqual(len(self.s.rentals('01.06.2026','30.06.2026','Toyota')),1)
    def test_invalid_period(self):
        self.s.login('director','demo123'); self.assertRaises(ValueError,self.s.summary,'31.12.2026','01.01.2026')
    def test_export(self):
        self.s.login('director','demo123'); path=self.path/'report.csv'
        self.assertEqual(export_report(self.s,path),3)
        with path.open(encoding='utf-8-sig') as f: self.assertEqual(len(list(csv.DictReader(f,delimiter=';'))),3)
    def test_export_denied(self): self.assertRaises(PermissionError,export_report,self.s,self.path/'report.csv')
    def sample(self):
        p=self.path/'clients.csv'; p.write_text('full_name;phone;address\nИванова Анна;8 (900) 000-00-04;Красноярск\nПетров Сергей;wrong;Красноярск\nСмирнова Елена;+79000000005;Красноярск\n',encoding='utf-8-sig'); return p
    def test_auto_import(self):
        x=import_clients(self.s,self.sample(),'auto'); self.assertEqual((x['accepted'],len(x['errors'])),(1,2))
    def test_normalize_import(self):
        x=import_clients(self.s,self.sample(),'normalize'); self.assertEqual((x['accepted'],len(x['errors']),len(x['changes'])),(2,1,1))
    def test_import_denied(self):
        self.s.login('client','demo123'); self.assertRaises(PermissionError,import_clients,self.s,self.sample())
    def test_register(self):
        self.s.register('sidorova','abcdef','+79000000003')
        self.assertEqual(self.s.login('sidorova','abcdef'),'client')
    def test_persistence(self):
        cid=self.s.add_client('Иванова Анна','89000000004','Красноярск')
        other=SqliteStorage(self.path/'test.db')
        try: self.assertEqual(other.one('SELECT id FROM Clients WHERE id=?',(cid,))['id'],cid)
        finally: other.close()

if __name__=='__main__': unittest.main()
