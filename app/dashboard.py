from datetime import date,datetime,timedelta
from urllib.parse import quote
from flask import Blueprint,current_app,render_template,session
from .auth import login_required
from .db import get_db
from .utils import cents_to_brl
from .security import can_finance
bp=Blueprint('dashboard',__name__)


@bp.get('/')
@login_required
def index():
    db=get_db()
    today=date.today()
    today_s=today.isoformat()
    week_end=(today+timedelta(days=6)).isoformat()
    def count(sql,params=()):
        return int(db.execute(sql,params).fetchone()[0] or 0)
    ops={
        'patients_total':count('SELECT COUNT(*) FROM patients'),
        'agenda_today_count':count("SELECT COUNT(*) FROM appointments WHERE substr(start_at,1,10)=? AND status<>'cancelada'",(today_s,)),
        'confirmed_today_count':count("SELECT COUNT(*) FROM appointments WHERE substr(start_at,1,10)=? AND status='confirmada'",(today_s,)),
        'open_budgets_count':count("SELECT COUNT(*) FROM budgets WHERE status='aberto'"),
        'tasks_due_count':count("SELECT COUNT(*) FROM patient_tasks WHERE status='aberta' AND (due_date IS NULL OR due_date<=?)",(today_s,)),
        'week_appointments':count("SELECT COUNT(*) FROM appointments WHERE substr(start_at,1,10) BETWEEN ? AND ? AND status<>'cancelada'",(today_s,week_end))}
    agenda_today=db.execute('''SELECT a.*,p.name AS patient_name,p.phone AS patient_phone,pr.name AS provider_name
        FROM appointments a JOIN patients p ON p.id=a.patient_id LEFT JOIN providers pr ON pr.id=a.provider_id
        WHERE substr(a.start_at,1,10)=? AND a.status<>'cancelada' ORDER BY a.start_at LIMIT 8''',(today_s,)).fetchall()
    tasks_due=db.execute('''SELECT t.*,p.name AS patient_name FROM patient_tasks t LEFT JOIN patients p ON p.id=t.patient_id
        WHERE t.status='aberta' AND (t.due_date IS NULL OR t.due_date<=?)
        ORDER BY CASE t.priority WHEN 'urgente' THEN 0 WHEN 'alta' THEN 1 ELSE 2 END,COALESCE(t.due_date,'9999-12-31'),t.id LIMIT 5''',(today_s,)).fetchall()
    open_budgets=db.execute("SELECT b.*,p.name AS patient_name FROM budgets b JOIN patients p ON p.id=b.patient_id WHERE b.status='aberto' ORDER BY b.id DESC LIMIT 5").fetchall()
    weekly=[]
    names=['Seg','Ter','Qua','Qui','Sex','Sáb','Dom']
    for offset in range(7):
        day=today+timedelta(days=offset)
        qty=count("SELECT COUNT(*) FROM appointments WHERE substr(start_at,1,10)=? AND status<>'cancelada'",(day.isoformat(),))
        weekly.append({'day':names[day.weekday()],'date':day.strftime('%d/%m'),'count':qty})
    maximum=max([d['count'] for d in weekly]+[1])
    for item in weekly:
        item['height']=max(3,round(62*item['count']/maximum))
    settings={r['key']:r['value'] or '' for r in db.execute('SELECT key,value FROM app_settings')}
    clinic=current_app.config.get('CLINIC_NAME') or settings.get('clinic_name') or 'Dra. Mariane Chicarelli'
    birthdays=[]
    for patient in db.execute("SELECT id,name,phone FROM patients WHERE substr(birth_date,6,5)=? ORDER BY name",(today.strftime('%m-%d'),)):
        phone=''.join(c for c in (patient['phone'] or '') if c.isdigit())
        if len(phone) in (10,11):
            phone='55'+phone
        message=(settings.get('birthday_template') or 'Parabéns, {nome}! A {clinica} deseja um ótimo dia!').replace('{nome}',patient['name']).replace('{clinica}',clinic)
        birthdays.append({'id':patient['id'],'name':patient['name'],'wa_link':f'https://wa.me/{phone}?text={quote(message)}' if phone else ''})
    stats=None
    if can_finance() and session.get('finance_unlocked'):
        start=today.replace(day=1).isoformat()
        income=count("SELECT SUM(p.amount_cents) FROM transaction_payments p JOIN transactions t ON t.id=p.transaction_id WHERE t.kind='income' AND p.date BETWEEN ? AND ?",(start,today_s))
        expense=count("SELECT SUM(p.amount_cents) FROM transaction_payments p JOIN transactions t ON t.id=p.transaction_id WHERE t.kind='expense' AND p.date BETWEEN ? AND ?",(start,today_s))
        pending=count("SELECT SUM(balance_cents) FROM transactions WHERE kind='income' AND status='pending'")
        overdue=count("SELECT SUM(balance_cents) FROM transactions WHERE kind='income' AND status='pending' AND COALESCE(due_date,date)<?",(today_s,))
        stats={k:cents_to_brl(v) for k,v in {'income_month':income,'expense_month':expense,'pending_receivables':pending,'overdue':overdue}.items()}
    hour=datetime.now().hour
    greeting='Bom dia' if hour<12 else 'Boa tarde' if hour<18 else 'Boa noite'
    return render_template('dashboard.html',ops=ops,agenda_today=agenda_today,tasks_due=tasks_due,
        open_budgets=open_budgets,weekly=weekly,todays_birthdays=birthdays,stats=stats,greeting=greeting,cents_to_brl=cents_to_brl)
