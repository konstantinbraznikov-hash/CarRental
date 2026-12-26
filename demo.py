"""Reproducible command-line demonstration, independent of graphical display."""
from pathlib import Path
from tempfile import TemporaryDirectory
from rental.db import SqliteStorage
from rental.service import RentalService
from rental.exchange import import_clients,export_report
def main():
    with TemporaryDirectory() as d:
        path=Path(d); db=SqliteStorage(path/'demo.db'); s=RentalService(db)
        print('Диагностика системы «Прокат автомобилей», вариант 19')
        print('Таблиц SQLite:',db.one("SELECT count(*) n FROM sqlite_master WHERE type='table'")['n'])
        print('Роль:',s.login('manager','demo123'))
        q=s.quote(1,14,1)
        print('Toyota Camry, 14 суток, скидка 5 %:')
        print('Ставка:',q['daily'],'Коэффициент:',q['coef'],'Аренда:',q['total'])
        rid=s.issue(1,2,'01.12.2026','05.12.2026')
        print('Выдан Renault Duster; ID сделки:',rid)
        try: s.issue(3,2,'01.12.2026','05.12.2026')
        except ValueError as exc: print('Повторная выдача отклонена:',exc)
        print('Возврат с просрочкой 3 суток и штрафом:',s.accept(rid,'08.12.2026',[1]))
        p=path/'clients.csv'; p.write_text('full_name;phone;address\nИванова Анна;8 (900) 000-00-04;Красноярск\nПетров Сергей;wrong;Красноярск\nСмирнова Елена;+79000000005;Красноярск\n',encoding='utf-8-sig')
        print('Импорт с нормализацией:',import_clients(s,p,'normalize'))
        s.login('director','demo123'); print('Сводка:',s.summary())
        print('Экспортировано строк:',export_report(s,path/'report.csv'))
        print('Нарушения FK:',db.all('PRAGMA foreign_key_check'))
        s.login('client','demo123'); print('Собственных сделок клиента:',len(s.rentals()))
        try: s.issue(1,1,'10.12.2026','11.12.2026')
        except PermissionError as exc: print('Защита роли:',exc)
        db.close()
if __name__=='__main__': main()
