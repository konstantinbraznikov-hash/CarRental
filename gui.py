"""Tkinter presentation layer; service methods enforce access rights."""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date
from .db import SqliteStorage
from .service import RentalService
from .rules import date_gui
from .exchange import export_report, import_clients

ROLES={'admin':'Администратор автопарка','manager':'Менеджер проката','client':'Клиент','director':'Директор'}
class App:
    def __init__(self,root,path):
        self.root=root; self.db=SqliteStorage(path); self.service=RentalService(self.db)
        root.title('Прокат автомобилей'); root.geometry('1100x680'); root.minsize(850,500)
        ttk.Style(root).theme_use('clam')
        root.protocol('WM_DELETE_WINDOW',self.close)
        self.login_screen()
    def close(self):
        self.db.close(); self.root.destroy()
    def clear(self):
        for widget in self.root.winfo_children(): widget.destroy()
    def guarded(self,fn):
        try: return fn()
        except Exception as e: messagebox.showerror('Ошибка',str(e),parent=self.root)
    def form(self,title,fields,callback):
        win=tk.Toplevel(self.root); win.title(title); win.transient(self.root); win.grab_set()
        entries={}
        for i,(name,default) in enumerate(fields):
            ttk.Label(win,text=name).grid(row=i,column=0,padx=10,pady=6,sticky='w')
            e=ttk.Entry(win,width=40,show='*' if 'Пароль' in name else '')
            e.insert(0,str(default)); e.grid(row=i,column=1,padx=10,pady=6); entries[name]=e
        def submit():
            try:
                result=callback(*[e.get() for e in entries.values()])
                if result is not None: messagebox.showinfo(title,str(result),parent=win)
                win.destroy()
                if self.service.user: self.refresh()
            except Exception as e: messagebox.showerror('Ошибка',str(e),parent=win)
        ttk.Button(win,text='Сохранить',command=submit).grid(row=len(fields),column=0,columnspan=2,pady=12)
    def login_screen(self):
        self.clear(); self.service.user=None
        frame=ttk.Frame(self.root,padding=45); frame.place(relx=.5,rely=.5,anchor='center')
        ttk.Label(frame,text='ПРОКАТ АВТОМОБИЛЕЙ',font=('Arial',20,'bold')).pack(pady=18)
        ttk.Label(frame,text='Логин').pack(anchor='w'); login=ttk.Entry(frame,width=35); login.pack(pady=5)
        ttk.Label(frame,text='Пароль').pack(anchor='w'); password=ttk.Entry(frame,width=35,show='*'); password.pack(pady=5)
        def enter():
            self.service.login(login.get(),password.get()); self.refresh()
        ttk.Button(frame,text='Войти',command=lambda:self.guarded(enter)).pack(fill='x',pady=12)
        ttk.Button(frame,text='Регистрация клиента',command=lambda:self.form('Регистрация',[('Логин',''),('Пароль',''),('Телефон','')],self.service.register)).pack(fill='x')
    def toolbar(self,parent,buttons):
        bar=ttk.Frame(parent); bar.pack(fill='x',pady=6)
        for label,action in buttons: ttk.Button(bar,text=label,command=lambda a=action:self.guarded(a)).pack(side='left',padx=3)
    def table(self,parent,rows,columns,labels):
        grid=ttk.Frame(parent); grid.pack(fill='both',expand=True)
        tree=ttk.Treeview(grid,columns=columns,show='headings',selectmode='browse')
        for col,label in zip(columns,labels):
            tree.heading(col,text=label); tree.column(col,width=120,minwidth=60,anchor='w')
        for row in rows: tree.insert('','end',values=[row.get(c,'') if row.get(c) is not None else '' for c in columns])
        vs=ttk.Scrollbar(grid,orient='vertical',command=tree.yview); hs=ttk.Scrollbar(grid,orient='horizontal',command=tree.xview)
        tree.configure(yscrollcommand=vs.set,xscrollcommand=hs.set); tree.grid(row=0,column=0,sticky='nsew'); vs.grid(row=0,column=1,sticky='ns'); hs.grid(row=1,column=0,sticky='ew')
        grid.rowconfigure(0,weight=1); grid.columnconfigure(0,weight=1); return tree
    def selected(self,tree):
        if not tree.selection(): raise ValueError('Выберите строку')
        return int(tree.item(tree.selection()[0],'values')[0])
    def tab(self,name,rows,cols,labels,buttons=None):
        pane=ttk.Frame(self.tabs,padding=10); self.tabs.add(pane,text=name)
        tree=self.table(pane,rows,cols,labels)
        if buttons: self.toolbar(pane,[(title,lambda fn=fn:fn(tree)) for title,fn in buttons])
        return pane,tree
    def refresh(self):
        self.clear()
        role=self.service.user['role']; s=self.service
        header=ttk.Frame(self.root,padding=10); header.pack(fill='x')
        ttk.Label(header,text=ROLES[role],font=('Arial',16,'bold')).pack(side='left')
        ttk.Button(header,text='Выйти',command=self.login_screen).pack(side='right')
        self.tabs=ttk.Notebook(self.root); self.tabs.pack(fill='both',expand=True,padx=10,pady=10)
        if role=='admin':
            self.tab('Автомобили',s.cars(),['id','brand','model','car_type','year','plate','base_rate','daily','status'],['ID','Марка','Модель','Тип','Год','Госномер','База','Сутки','Статус'],[
              ('Добавить',lambda t:self.form('Автомобиль',[('ID марки',1),('ID типа',1),('Модель',''),('Год',2025),('Госномер',''),('Стоимость',1000000),('Ставка',3000)],s.add_car)),
              ('Удалить',lambda t:(s.delete_car(self.selected(t)),self.refresh()))])
            for table,tab in [('Brands','Марки'),('CarTypes','Типы кузова'),('FineTypes','Штрафы')]:
                fine=table=='FineTypes'; cols=['id','name']+(['amount'] if fine else [])
                self.tab(tab,s.lookup(table),cols,['ID','Название']+(['Сумма'] if fine else []),[('Добавить',lambda t,table=table,fine=fine:self.form('Новая запись',[('Название','')]+([('Сумма',1500)] if fine else []),lambda *args:s.add_named(table,*args)))])
            for table,tab,key,val in [('TermRates','Срок','min_days','coef'),('AgeRates','Возраст','min_age','coef'),('DiscountLevels','Скидки','min_rentals','discount')]:
                self.tab(tab,s.lookup(table),['id',key,val],['ID','Порог','Значение'],[('Установить',lambda t,table=table:self.form('Шкала',[('Порог',1),('Значение',1)],lambda a,b:s.set_scale(table,a,b)))])
            self.tab('Пользователи',s.lookup('Users'),['id','login','role','client_id'],['ID','Логин','Роль','Клиент'])
        if role=='manager':
            self.tab('Клиенты',s.lookup('Clients'),['id','full_name','phone','address','reg_date'],['ID','ФИО','Телефон','Адрес','Регистрация'],[
             ('Добавить',lambda t:self.form('Регистрация клиента',[('ФИО',''),('Телефон',''),('Адрес','')],s.add_client)),
             ('Удалить',lambda t:(s.delete_client(self.selected(t)),self.refresh())),
             ('Импорт CSV',lambda t:self.do_import('auto')),('Импорт с нормализацией',lambda t:self.do_import('normalize'))])
            self.tab('Свободные автомобили',s.cars(True),['id','brand','model','plate','daily'],['ID','Марка','Модель','Госномер','Ставка'])
            self.tab('Прокаты',s.rentals(),['id','full_name','vehicle','issue_date','expected_date','return_date','status','total'],['ID','Клиент','Автомобиль','Выдача','План','Возврат','Статус','Итого'],[
             ('Оформить',lambda t:self.form('Прокат',[('ID клиента',1),('ID авто',1),('Выдача','26.12.2026'),('План возврата','30.12.2026')],lambda a,b,c,d:s.issue(int(a),int(b),c,d))),
             ('Принять',lambda t:self.form('Приём автомобиля',[('Дата возврата','30.12.2026'),('ID штрафов через запятую','')],lambda d,f:s.accept(self.selected(t),d,[int(x.strip()) for x in f.split(',') if x.strip()]))),
             ('Калькулятор',lambda t:self.form('Расчёт',[('ID авто',1),('Суток',14),('ID клиента',1)],lambda a,b,c:s.quote(int(a),int(b),int(c))))])
        if role=='client':
            self.tab('Каталог',s.cars(True),['id','brand','model','car_type','year','daily'],['ID','Марка','Модель','Тип','Год','Цена за сутки'])
            self.tab('Мои прокаты',s.rentals(),['id','vehicle','issue_date','expected_date','return_date','status','total'],['ID','Автомобиль','Выдача','План','Возврат','Статус','Итого'])
            pane=ttk.Frame(self.tabs,padding=25); self.tabs.add(pane,text='Моя скидка')
            ttk.Label(pane,text=f'Текущая скидка: {s.discount(s.user["client_id"]):g} %',font=('Arial',20)).pack()
        if role=='director':
            pane=ttk.Frame(self.tabs,padding=10); self.tabs.add(pane,text='Аналитика')
            bar=ttk.Frame(pane); bar.pack(fill='x')
            inputs=[]
            for label in ('С даты','По дату','Поиск'):
                ttk.Label(bar,text=label).pack(side='left'); e=ttk.Entry(bar,width=17); e.pack(side='left',padx=4); inputs.append(e)
            body=ttk.Frame(pane); body.pack(fill='both',expand=True)
            def criteria(): return tuple(e.get().strip() or None for e in inputs[:2])+(inputs[2].get(),)
            def report():
                args=criteria(); summary=s.summary(*args); rows=s.rentals(*args)
                for w in body.winfo_children(): w.destroy()
                ttk.Label(body,text=f'Сделки: {summary["deals"]}   Завершено: {summary["completed"]}   Выручка: {summary["revenue"]} руб.   Средний чек: {summary["average"]} руб.',font=('Arial',13)).pack(pady=10)
                notebook=ttk.Notebook(body); notebook.pack(fill='both',expand=True)
                def view(name,data,cols,labels):
                    f=ttk.Frame(notebook); notebook.add(f,text=name); self.table(f,data,cols,labels)
                view('Сделки',rows,['id','full_name','vehicle','status','rent','overdue','fines','total'],['ID','Клиент','Авто','Статус','Аренда','Просрочка','Штрафы','Итого'])
                for label,key in [('Выручка по авто','vehicle'),('Постоянные клиенты','full_name'),('Динамика','month')]:
                    groups={}
                    for row in rows:
                        if not row['return_date']: continue
                        k=row['issue_date'][:7] if key=='month' else row[key]
                        entry=groups.setdefault(k,{'name':k,'count':0,'revenue':0,'penalty':0})
                        entry['count']+=1; entry['revenue']+=row['total']; entry['penalty']+=row['fines']+row['overdue']
                    view(label,list(groups.values()),['name','count','revenue','penalty'],['Группа','Сделок','Выручка','Штрафы и просрочка'])
                fleet=s.cars()
                view('Загрузка',fleet,['id','brand','model','status'],['ID','Марка','Модель','Текущий статус'])
            def export():
                file=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')])
                if file: messagebox.showinfo('Экспорт',f'Строк: {export_report(s,file,*criteria())}')
            ttk.Button(bar,text='Применить',command=lambda:self.guarded(report)).pack(side='left')
            ttk.Button(bar,text='Экспорт CSV',command=lambda:self.guarded(export)).pack(side='left',padx=5); report()
    def do_import(self,mode):
        path=filedialog.askopenfilename(filetypes=[('CSV','*.csv')])
        if path:
            result=import_clients(self.service,path,mode)
            messagebox.showinfo('Импорт',f'Принято: {result["accepted"]}\n'+'\n'.join(result['errors']+result['changes']))
            self.refresh()
def main(path='rental.db'):
    root=tk.Tk(); App(root,path); root.mainloop()
