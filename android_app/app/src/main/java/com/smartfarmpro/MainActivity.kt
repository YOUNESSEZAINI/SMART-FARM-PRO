package com.smartfarmpro

import android.app.Activity
import android.os.Bundle
import android.content.ContentValues
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import android.view.ViewGroup
import android.widget.*

class LocalFarmDb(a: Activity) : SQLiteOpenHelper(a, "smart_farm_pro.db", null, 2) {
    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("CREATE TABLE workers(id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT, name TEXT NOT NULL, phone TEXT, job TEXT, daily_rate REAL DEFAULT 0)")
        db.execSQL("CREATE TABLE attendance(id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, check_in TEXT, check_out TEXT DEFAULT '', break_minutes INTEGER DEFAULT 0)")
        db.execSQL("CREATE TABLE field_notes(id INTEGER PRIMARY KEY AUTOINCREMENT, field_name TEXT, crop TEXT, note TEXT, created_at TEXT)")
        db.execSQL("CREATE TABLE field_tasks(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, assigned_to TEXT, task_date TEXT, status TEXT)")
    }
    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {}
    fun addWorker(n:String,p:String,j:String) {
        val v=ContentValues().apply { put("name",n); put("phone",p); put("job",j); put("code","SF-"+System.currentTimeMillis().toString().takeLast(7)) }
        writableDatabase.insert("workers",null,v)
    }
    fun workerList():List<String> {
        val l=mutableListOf<String>()
        readableDatabase.rawQuery("SELECT id,name FROM workers ORDER BY id",null).use { c -> while(c.moveToNext()) l.add("${c.getInt(0)} - ${c.getString(1)}") }
        return l
    }
    fun attendance(worker:Int, entering:Boolean, time:String):String {
        val d=writableDatabase
        if(entering) {
            d.rawQuery("SELECT id FROM attendance WHERE worker_id=? AND check_out=''", arrayOf(worker.toString())).use {
                if(it.moveToFirst()) return "هناك دخول مفتوح بالفعل"
            }
            val v=ContentValues().apply { put("worker_id",worker); put("check_in",time); put("check_out","") }
            d.insert("attendance",null,v); return "تم تسجيل الدخول"
        }
        d.rawQuery("SELECT id FROM attendance WHERE worker_id=? AND check_out='' ORDER BY id DESC LIMIT 1",arrayOf(worker.toString())).use {
            if(!it.moveToFirst()) return "لا يوجد دخول مفتوح"
            val v=ContentValues().apply { put("check_out",time) }
            d.update("attendance",v,"id=?",arrayOf(it.getInt(0).toString()))
        }
        return "تم تسجيل الخروج"
    }
}

class MainActivity : Activity() {
    private lateinit var db:LocalFarmDb
    private lateinit var workers:Spinner
    private lateinit var workerName:EditText
    private lateinit var phone:EditText
    private lateinit var job:EditText
    private lateinit var body:LinearLayout
    override fun onCreate(savedInstanceState:Bundle?) {
        super.onCreate(savedInstanceState)
        db=LocalFarmDb(this)
        val scroll=ScrollView(this)
        body=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(22,22,22,22) }
        scroll.addView(body); setContentView(scroll)
        text("SMART FARM PRO",26)
        text("إدارة الضيعة والعمال | Gestion agricole",15)
        text("إضافة عامل | Ajouter un ouvrier",18)
        workerName=edit("الاسم الكامل")
        phone=edit("الهاتف")
        job=edit("المهمة")
        button("إضافة العامل") {
            val n=workerName.text.toString().trim()
            if(n.isBlank()) toast("اكتب اسم العامل") else {
                db.addWorker(n,phone.text.toString(),job.text.toString())
                workerName.text.clear(); phone.text.clear(); job.text.clear(); refresh()
                toast("تمت إضافة العامل")
            }
        }
        text("الحضور والانصراف | Présence",18)
        workers=Spinner(this); body.addView(workers)
        button("تحديث قائمة العمال") { refresh() }
        button("تسجيل الدخول | Entrée") { record(true) }
        button("تسجيل الخروج | Sortie") { record(false) }
        text("البيانات محفوظة على الهاتف دون إنترنت.",13)
        refresh()
    }
    private fun text(s:String,size:Int) { body.addView(TextView(this).apply { text=s; textSize=size.toFloat(); setPadding(0,12,0,8) }) }
    private fun edit(h:String):EditText { val e=EditText(this).apply { hint=h; singleLine=true }; body.addView(e); return e }
    private fun button(s:String,action:()->Unit) { body.addView(Button(this).apply { text=s; setOnClickListener { action() } }) }
    private fun refresh() { workers.adapter=ArrayAdapter(this,android.R.layout.simple_spinner_dropdown_item,db.workerList()) }
    private fun record(enter:Boolean) {
        val selected=workers.selectedItem?.toString() ?: return toast("أضف عاملاً أولاً")
        val id=selected.substringBefore(" - ").toIntOrNull() ?: return
        val now=java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss",java.util.Locale.getDefault()).format(java.util.Date())
        toast(db.attendance(id,enter,now))
    }
    private fun toast(s:String) { Toast.makeText(this,s,Toast.LENGTH_LONG).show() }
}
