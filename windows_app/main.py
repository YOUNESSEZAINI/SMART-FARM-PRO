
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3, csv, json, shutil
from pathlib import Path
from datetime import datetime, date

APP = Path(__file__).resolve().parent
DB = APP / "smart_farm_pro.db"
GREEN = "#145c38"

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS workers(
 id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE, name TEXT NOT NULL,
 phone TEXT DEFAULT '', job TEXT DEFAULT '', daily_rate REAL DEFAULT 0,
 active INTEGER DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS attendance(
 id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER NOT NULL,
 check_in TEXT NOT NULL, check_out TEXT DEFAULT '', break_minutes INTEGER DEFAULT 0,
 note TEXT DEFAULT '', device TEXT DEFAULT 'Windows',
 FOREIGN KEY(worker_id) REFERENCES workers(id));
CREATE TABLE IF NOT EXISTS fields(
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, crop TEXT DEFAULT '',
 area REAL DEFAULT 0, location TEXT DEFAULT '', notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS tasks(
 id INTEGER PRIMARY KEY AUTOINCREMENT, field_id INTEGER, title TEXT NOT NULL,
 assigned_to TEXT DEFAULT '', task_date TEXT DEFAULT '', status TEXT DEFAULT 'جديدة',
 notes TEXT DEFAULT '', FOREIGN KEY(field_id) REFERENCES fields(id));
CREATE TABLE IF NOT EXISTS stock(
 id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT NOT NULL, category TEXT DEFAULT '',
 unit TEXT DEFAULT 'kg', quantity REAL DEFAULT 0, min_quantity REAL DEFAULT 0,
 unit_cost REAL DEFAULT 0, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS stock_moves(
 id INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER NOT NULL, move_type TEXT NOT NULL,
 quantity REAL NOT NULL, move_date TEXT NOT NULL, reason TEXT DEFAULT '',
 FOREIGN KEY(item_id) REFERENCES stock(id));
CREATE TABLE IF NOT EXISTS irrigation(
 id INTEGER PRIMARY KEY AUTOINCREMENT, field_id INTEGER, irrigation_date TEXT NOT NULL,
 duration_minutes INTEGER DEFAULT 0, water_m3 REAL DEFAULT 0, ec REAL DEFAULT 0,
 ph REAL DEFAULT 0, notes TEXT DEFAULT '', FOREIGN KEY(field_id) REFERENCES fields(id));
CREATE TABLE IF NOT EXISTS treatments(
 id INTEGER PRIMARY KEY AUTOINCREMENT, field_id INTEGER, treatment_date TEXT NOT NULL,
 product TEXT NOT NULL, dose TEXT DEFAULT '', target TEXT DEFAULT '',
 operator TEXT DEFAULT '', notes TEXT DEFAULT '', FOREIGN KEY(field_id) REFERENCES fields(id));
CREATE TABLE IF NOT EXISTS harvest(
 id INTEGER PRIMARY KEY AUTOINCREMENT, field_id INTEGER, harvest_date TEXT NOT NULL,
 product TEXT NOT NULL, quantity REAL DEFAULT 0, unit TEXT DEFAULT 'kg',
 quality TEXT DEFAULT '', destination TEXT DEFAULT '', notes TEXT DEFAULT '',
 FOREIGN KEY(field_id) REFERENCES fields(id));
CREATE TABLE IF NOT EXISTS expenses(
 id INTEGER PRIMARY KEY AUTOINCREMENT, expense_date TEXT NOT NULL,
 category TEXT NOT NULL, description TEXT DEFAULT '', amount REAL NOT NULL,
 payment_method TEXT DEFAULT '', notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS absences(
 id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER NOT NULL,
 absence_date TEXT NOT NULL, absence_type TEXT DEFAULT 'غياب',
 justified INTEGER DEFAULT 0, notes TEXT DEFAULT '',
 FOREIGN KEY(worker_id) REFERENCES workers(id));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS sync_log(id INTEGER PRIMARY KEY AUTOINCREMENT,
 sync_date TEXT, direction TEXT, details TEXT);
"""

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con

def stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

class SmartFarm(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SMART FARM PRO | Plateforme de gestion agricole")
        self.geometry("1250x780")
        self.minsize(980, 650)
        self.configure(bg="#f2f6f3")
        self.lang = "ar"
        self.style = ttk.Style(self)
        try: self.style.theme_use("clam")
        except tk.TclError: pass
        self.style.configure("Treeview", rowheight=27, font=("Segoe UI", 9))
        self.style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        self.build()
        self.refresh_all()

    def build(self):
        head = tk.Frame(self, bg=GREEN, height=82); head.pack(fill="x")
        tk.Label(head, text="SMART FARM PRO", bg=GREEN, fg="white",
                 font=("Segoe UI", 23, "bold")).pack(anchor="w", padx=20, pady=(9,0))
        tk.Label(head, text="AGRICULTURAL MANAGEMENT • إدارة الضيعات الفلاحية",
                 bg=GREEN, fg="#d9f4e2", font=("Segoe UI", 10)).pack(anchor="w", padx=23)
        bar = ttk.Frame(self); bar.pack(fill="x", padx=12, pady=(9,0))
        ttk.Button(bar, text="العربية / Français", command=self.toggle_lang).pack(side="left")
        ttk.Button(bar, text="نسخ احتياطي / Backup", command=self.backup).pack(side="left", padx=5)
        ttk.Button(bar, text="تصدير البيانات / Export JSON", command=self.export_json).pack(side="left")
        ttk.Button(bar, text="استيراد البيانات / Import JSON", command=self.import_json).pack(side="left", padx=5)
        self.tabs = ttk.Notebook(self); self.tabs.pack(fill="both", expand=True, padx=12, pady=12)
        self.pages = {}
        for key, title in [
            ("dashboard","الرئيسية / Tableau de bord"),("workers","العمال / Ouvriers"),
            ("attendance","الحضور / Présence"),("fields","الضيعات والبيوت / Parcelles"),
            ("tasks","المهام / Travaux"),("stock","المخزون / Stock"),
            ("irrigation","السقي / Irrigation"),("treatments","المعالجات / Traitements"),
            ("harvest","الجني والإنتاج / Récolte"),("expenses","المصاريف / Dépenses"),
            ("absences","الغياب / Absences"),("reports","التقارير / Rapports")]:
            frame = ttk.Frame(self.tabs, padding=10); self.tabs.add(frame, text=title); self.pages[key]=frame
        self.dashboard_ui(); self.workers_ui(); self.attendance_ui(); self.fields_ui()
        self.tasks_ui(); self.stock_ui(); self.irrigation_ui(); self.treatments_ui()
        self.harvest_ui(); self.expenses_ui(); self.absences_ui(); self.reports_ui()

    def toggle_lang(self):
        self.lang = "fr" if self.lang == "ar" else "ar"
        messagebox.showinfo("SMART FARM PRO", "تم تغيير وضع اللغة. بعض العناوين ثنائية اللغة في هذه النسخة.")

    def form_table(self, parent, title, fields, table, columns, insert_map=None):
        box = ttk.LabelFrame(parent, text=title, padding=8); box.pack(fill="x", pady=(0,8))
        vars_ = {}
        for i, (key, label) in enumerate(fields):
            r, c = divmod(i, 4)
            ttk.Label(box, text=label).grid(row=r*2, column=c, sticky="w", padx=4)
            v=tk.StringVar(); vars_[key]=v
            ttk.Entry(box, textvariable=v, width=24).grid(row=r*2+1,column=c,sticky="ew",padx=4,pady=3)
        for c in range(4): box.columnconfigure(c, weight=1)
        tree=ttk.Treeview(parent, columns=columns, show="headings")
        for col in columns:
            tree.heading(col,text=col); tree.column(col,width=135,anchor="center")
        tree.pack(fill="both",expand=True)
        def add():
            data={k:v.get().strip() for k,v in vars_.items()}
            required = next(iter(vars_))
            if not data.get(required):
                messagebox.showwarning("تنبيه","يرجى ملء الحقل الأساسي."); return
            try:
                keys=list(data.keys())
                vals=list(data.values())
                with connect() as con:
                    con.execute(f"INSERT INTO {table} ({','.join(keys)}) VALUES ({','.join(['?']*len(keys))})",vals)
                for v in vars_.values(): v.set("")
                self.load_table(tree, table, columns)
                self.refresh_dashboard()
            except Exception as e: messagebox.showerror("خطأ",str(e))
        ttk.Button(box,text="إضافة / Ajouter",command=add).grid(row=((len(fields)+3)//4)*2,column=0,sticky="w",pady=5)
        return tree

    def load_table(self, tree, table, columns, order="id DESC"):
        for x in tree.get_children(): tree.delete(x)
        with connect() as con:
            rows=con.execute(f"SELECT {','.join(columns)} FROM {table} ORDER BY {order} LIMIT 1000").fetchall()
        for row in rows: tree.insert("","end",values=tuple(row))

    def dashboard_ui(self):
        f=self.pages["dashboard"]
        self.stats=tk.Frame(f,bg="#f2f6f3"); self.stats.pack(fill="x")
        self.stat_labels={}
        for key,label in [("workers","العمال النشطون"),("today","حضور اليوم"),("fields","الحقول"),("stock","مواد المخزون")]:
            card=tk.Frame(self.stats,bg="white",highlightbackground="#d7e5db",highlightthickness=1)
            card.pack(side="left",fill="both",expand=True,padx=5,pady=8)
            tk.Label(card,text=label,bg="white",fg="#476052",font=("Segoe UI",11)).pack(pady=(12,2))
            val=tk.Label(card,text="0",bg="white",fg=GREEN,font=("Segoe UI",24,"bold")); val.pack(pady=(0,12))
            self.stat_labels[key]=val
        ttk.Label(f,text="مركز متابعة الضيعة | Suivi global de l'exploitation",font=("Segoe UI",13,"bold")).pack(anchor="w",pady=15)
        self.dashboard_text=tk.Text(f,height=13,wrap="word",font=("Segoe UI",11),bg="white")
        self.dashboard_text.pack(fill="both",expand=True)

    def refresh_dashboard(self):
        with connect() as con:
            vals={
                "workers":con.execute("SELECT COUNT(*) FROM workers WHERE active=1").fetchone()[0],
                "today":con.execute("SELECT COUNT(*) FROM attendance WHERE substr(check_in,1,10)=?",(date.today().isoformat(),)).fetchone()[0],
                "fields":con.execute("SELECT COUNT(*) FROM fields").fetchone()[0],
                "stock":con.execute("SELECT COUNT(*) FROM stock").fetchone()[0]}
            low=con.execute("SELECT item,quantity,min_quantity FROM stock WHERE quantity<=min_quantity").fetchall()
            open_att=con.execute("SELECT COUNT(*) FROM attendance WHERE check_out=''").fetchone()[0]
        for k,v in vals.items(): self.stat_labels[k].config(text=str(v))
        self.dashboard_text.delete("1.0","end")
        self.dashboard_text.insert("end",f"التاريخ: {date.today().isoformat()}\\nالدخول المفتوح حالياً: {open_att}\\n")
        self.dashboard_text.insert("end","تنبيهات المخزون:\\n")
        self.dashboard_text.insert("end","\\n".join([f"• {r['item']}: {r['quantity']} (الحد الأدنى {r['min_quantity']})" for r in low]) or "لا توجد مواد تحت الحد الأدنى.")
    def dashboard_refresh_dummy(self): pass

    def dashboard_ui_end(self): pass
    def workers_ui(self):
        p=self.pages["workers"]
        self.worker_tree=self.form_table(p,"إضافة عامل / Ajouter un ouvrier",
            [("code","رمز العامل"),("name","الاسم الكامل *"),("phone","الهاتف"),("job","المهمة"),("daily_rate","الأجرة اليومية")],
            "workers",["id","code","name","phone","job","daily_rate","active"])
        ttk.Button(p,text="إنشاء QR للعامل المحدد / QR",command=self.make_qr).pack(anchor="e",pady=5)
    def make_qr(self):
        sel=self.worker_tree.selection()
        if not sel: return messagebox.showinfo("QR","اختر عاملاً من القائمة.")
        vals=self.worker_tree.item(sel[0],"values")
        payload=f"SMARTFARM|WORKER|{vals[0]}|{vals[2]}"
        try:
            import qrcode
            img=qrcode.make(payload)
            path=APP/f"QR_WORKER_{vals[0]}.png"; img.save(path)
            messagebox.showinfo("QR",f"تم إنشاء الرمز: {path}")
        except ImportError:
            messagebox.showwarning("QR","ثبت المكتبة بالأمر: py -m pip install qrcode[pil]")
    def attendance_ui(self):
        p=self.pages["attendance"]
        box=ttk.LabelFrame(p,text="تسجيل الحضور والانصراف",padding=8); box.pack(fill="x")
        self.att_worker=tk.StringVar(); self.att_combo=ttk.Combobox(box,textvariable=self.att_worker,state="readonly",width=42)
        self.att_combo.pack(side="left",padx=5)
        ttk.Button(box,text="دخول / Entrée",command=lambda:self.mark(True)).pack(side="left",padx=4)
        ttk.Button(box,text="خروج / Sortie",command=lambda:self.mark(False)).pack(side="left",padx=4)
        ttk.Label(box,text="استراحة بالدقائق:").pack(side="left",padx=(15,3))
        self.break_var=tk.StringVar(value="0"); ttk.Entry(box,textvariable=self.break_var,width=7).pack(side="left")
        self.att_tree=ttk.Treeview(p,columns=["id","worker_id","check_in","check_out","break_minutes","device"],show="headings")
        for c in ["id","worker_id","check_in","check_out","break_minutes","device"]:
            self.att_tree.heading(c,text=c); self.att_tree.column(c,width=155,anchor="center")
        self.att_tree.pack(fill="both",expand=True,pady=8)
    def mark(self, entering):
        try:
            wid=int(self.att_worker.get().split(" - ")[0])
        except: return messagebox.showwarning("تنبيه","اختر عاملاً.")
        with connect() as con:
            if entering:
                if con.execute("SELECT 1 FROM attendance WHERE worker_id=? AND check_out=''",(wid,)).fetchone():
                    return messagebox.showwarning("تنبيه","للعامل دخول مفتوح بالفعل.")
                con.execute("INSERT INTO attendance(worker_id,check_in,device) VALUES(?,?,?)",(wid,stamp(),"Windows"))
            else:
                row=con.execute("SELECT id FROM attendance WHERE worker_id=? AND check_out='' ORDER BY id DESC LIMIT 1",(wid,)).fetchone()
                if not row: return messagebox.showwarning("تنبيه","لا يوجد دخول مفتوح.")
                mins=max(0,int(self.break_var.get() or 0))
                con.execute("UPDATE attendance SET check_out=?,break_minutes=? WHERE id=?",(stamp(),mins,row["id"]))
        self.refresh_attendance()
    def refresh_attendance(self):
        if not hasattr(self,"att_tree"): return
        self.load_table(self.att_tree,"attendance",["id","worker_id","check_in","check_out","break_minutes","device"])
    def fields_ui(self):
        self.field_tree=self.form_table(self.pages["fields"],"إضافة حقل أو بيت بلاستيكي",
            [("name","اسم الحقل *"),("crop","المحصول"),("area","المساحة هكتار"),("location","الموقع"),("notes","ملاحظات")],
            "fields",["id","name","crop","area","location","notes"])
    def tasks_ui(self):
        self.task_tree=self.form_table(self.pages["tasks"],"تسجيل مهمة فلاحية",
            [("title","المهمة *"),("field_id","رقم الحقل"),("assigned_to","المكلف"),("task_date","التاريخ"),("status","الحالة"),("notes","ملاحظات")],
            "tasks",["id","field_id","title","assigned_to","task_date","status","notes"])
    def stock_ui(self):
        self.stock_tree=self.form_table(self.pages["stock"],"إضافة مادة للمخزون",
            [("item","اسم المادة *"),("category","الصنف"),("unit","الوحدة"),("quantity","الكمية"),("min_quantity","حد التنبيه"),("unit_cost","ثمن الوحدة")],
            "stock",["id","item","category","unit","quantity","min_quantity","unit_cost","updated_at"])
    def irrigation_ui(self):
        self.irrigation_tree=self.form_table(self.pages["irrigation"],"تسجيل عملية سقي",
            [("field_id","رقم الحقل"),("irrigation_date","التاريخ"),("duration_minutes","المدة بالدقائق"),("water_m3","الماء m³"),("ec","EC"),("ph","pH"),("notes","ملاحظات")],
            "irrigation",["id","field_id","irrigation_date","duration_minutes","water_m3","ec","ph","notes"])
    def treatments_ui(self):
        self.treat_tree=self.form_table(self.pages["treatments"],"تسجيل معالجة زراعية",
            [("field_id","رقم الحقل"),("treatment_date","التاريخ"),("product","المنتج *"),("dose","الجرعة"),("target","الهدف/الآفة"),("operator","المكلف"),("notes","ملاحظات")],
            "treatments",["id","field_id","treatment_date","product","dose","target","operator","notes"])
    def harvest_ui(self):
        self.harvest_tree=self.form_table(self.pages["harvest"],"تسجيل الجني والإنتاج",
            [("field_id","رقم الحقل"),("harvest_date","التاريخ"),("product","المنتج *"),("quantity","الكمية"),("unit","الوحدة"),("quality","الجودة"),("destination","الوجهة"),("notes","ملاحظات")],
            "harvest",["id","field_id","harvest_date","product","quantity","unit","quality","destination","notes"])
    def expenses_ui(self):
        self.exp_tree=self.form_table(self.pages["expenses"],"تسجيل مصروف",
            [("expense_date","التاريخ"),("category","الصنف *"),("description","الوصف"),("amount","المبلغ"),("payment_method","طريقة الأداء"),("notes","ملاحظات")],
            "expenses",["id","expense_date","category","description","amount","payment_method","notes"])
    def absences_ui(self):
        self.abs_tree=self.form_table(self.pages["absences"],"تسجيل غياب",
            [("worker_id","رقم العامل"),("absence_date","التاريخ"),("absence_type","نوع الغياب"),("justified","مبرر 1/0"),("notes","ملاحظات")],
            "absences",["id","worker_id","absence_date","absence_type","justified","notes"])
    def reports_ui(self):
        p=self.pages["reports"]
        ttk.Label(p,text="تقارير قابلة للتصدير إلى CSV وفتحها ببرنامج Excel",font=("Segoe UI",13,"bold")).pack(anchor="w",pady=8)
        for title, table, cols in [
            ("العمال","workers",["id","code","name","phone","job","daily_rate","active"]),
            ("الحضور","attendance",["id","worker_id","check_in","check_out","break_minutes","device"]),
            ("الحقول","fields",["id","name","crop","area","location","notes"]),
            ("المخزون","stock",["id","item","category","unit","quantity","min_quantity","unit_cost","updated_at"]),
            ("الإنتاج","harvest",["id","field_id","harvest_date","product","quantity","unit","quality","destination","notes"]),
            ("المصاريف","expenses",["id","expense_date","category","description","amount","payment_method","notes"])]:
            ttk.Button(p,text=f"تصدير {title} / Export {table}",command=lambda t=table,c=cols:self.export_table(t,c)).pack(anchor="w",pady=4)
    def export_table(self, table, cols):
        path=filedialog.asksaveasfilename(defaultextension=".csv",initialfile=f"{table}.csv",filetypes=[("CSV","*.csv")])
        if not path:return
        with connect() as con: rows=con.execute(f"SELECT {','.join(cols)} FROM {table}").fetchall()
        with open(path,"w",newline="",encoding="utf-8-sig") as f:
            w=csv.writer(f); w.writerow(cols); w.writerows([tuple(r) for r in rows])
        messagebox.showinfo("تم","تم تصدير التقرير.")
    def backup(self):
        path=filedialog.asksaveasfilename(defaultextension=".db",initialfile="SMART_FARM_BACKUP.db",filetypes=[("SQLite","*.db")])
        if path: shutil.copy2(DB,path); messagebox.showinfo("Backup","تم إنشاء النسخة الاحتياطية.")
    def export_json(self):
        path=filedialog.asksaveasfilename(defaultextension=".json",initialfile="smart_farm_export.json",filetypes=[("JSON","*.json")])
        if not path:return
        data={}
        with connect() as con:
            for t in ["workers","attendance","fields","tasks","stock","stock_moves","irrigation","treatments","harvest","expenses","absences"]:
                data[t]=[dict(r) for r in con.execute(f"SELECT * FROM {t}")]
        Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
        messagebox.showinfo("Export","تم تصدير البيانات. احتفظ بالملف في مكان آمن.")
    def import_json(self):
        path=filedialog.askopenfilename(filetypes=[("JSON","*.json")])
        if not path:return
        if not messagebox.askyesno("تأكيد","سيتم دمج السجلات مع البيانات الحالية. هل تريد المتابعة؟"):return
        try:
            data=json.loads(Path(path).read_text(encoding="utf-8"))
            with connect() as con:
                for table, rows in data.items():
                    if table not in {"workers","attendance","fields","tasks","stock","stock_moves","irrigation","treatments","harvest","expenses","absences"}: continue
                    for row in rows:
                        cols=list(row.keys()); vals=[row[c] for c in cols]
                        con.execute(f"INSERT OR IGNORE INTO {table} ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",vals)
            self.refresh_all(); messagebox.showinfo("Import","اكتمل الاستيراد.")
        except Exception as e: messagebox.showerror("Import",str(e))
    def refresh_all(self):
        self.refresh_dashboard()
        if hasattr(self,"worker_tree"):
            self.load_table(self.worker_tree,"workers",["id","code","name","phone","job","daily_rate","active"])
            with connect() as con: rows=con.execute("SELECT id,name FROM workers WHERE active=1 ORDER BY id").fetchall()
            self.att_combo["values"]=[f"{r['id']} - {r['name']}" for r in rows]
            if rows and not self.att_worker.get(): self.att_combo.current(0)
        self.refresh_attendance()
        for attr,table,cols in [
            ("field_tree","fields",["id","name","crop","area","location","notes"]),
            ("task_tree","tasks",["id","field_id","title","assigned_to","task_date","status","notes"]),
            ("stock_tree","stock",["id","item","category","unit","quantity","min_quantity","unit_cost","updated_at"]),
            ("irrigation_tree","irrigation",["id","field_id","irrigation_date","duration_minutes","water_m3","ec","ph","notes"]),
            ("treat_tree","treatments",["id","field_id","treatment_date","product","dose","target","operator","notes"]),
            ("harvest_tree","harvest",["id","field_id","harvest_date","product","quantity","unit","quality","destination","notes"]),
            ("exp_tree","expenses",["id","expense_date","category","description","amount","payment_method","notes"]),
            ("abs_tree","absences",["id","worker_id","absence_date","absence_type","justified","notes"])]:
            if hasattr(self,attr): self.load_table(getattr(self,attr),table,cols)

if __name__ == "__main__":
    SmartFarm().mainloop()
