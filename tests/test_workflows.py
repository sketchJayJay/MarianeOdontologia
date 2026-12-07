"""Regressões dos fluxos de clínica, agenda, recebimentos e proteção de acesso.
Executar: python -m unittest discover -s tests -v
"""
import io
import json
import sqlite3
import tempfile
import unittest
import zipfile
from datetime import date,timedelta
from pathlib import Path
from flask import template_rendered
from app import create_app
from app.db import get_db


class ClinicFlows(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='mariane-qa-')
        self.config={'TESTING':True,'DB_PATH':self.temp.name+'/database.sqlite3','UPLOAD_FOLDER':self.temp.name+'/uploads','SECRET_KEY':'qa-key-for-isolated-tests'}
        self.app=create_app(self.config)
        self.client=self.app.test_client()
        self.client.get('/setup')
        response=self.post('/setup',{'username':'mariane_qa','password':'TesteLocal123','password2':'TesteLocal123','finance_password':'FinanceQA123','finance_password2':'FinanceQA123'})
        self.assertEqual(response.status_code,302)
        self.post('/patients/new',{'name':'José de Teste','phone':'32999990000','cpf':'111.111.111-11','birth_date':'1990-01-02'})
        self.post('/patients/new',{'name':'Maria de Teste','phone':'32999990001'})

    def tearDown(self):
        self.temp.cleanup()

    def token(self,client=None):
        client=client or self.client
        with client.session_transaction() as session:
            token=session.get('csrf_token')
        if not token:
            client.get('/',follow_redirects=True)
            with client.session_transaction() as session:
                token=session['csrf_token']
        return token

    def post(self,path,data=None,client=None,**kwargs):
        client=client or self.client
        data=dict(data or {});data['csrf_token']=self.token(client)
        return client.post(path,data=data,**kwargs)

    def query(self,sql,params=()):
        with self.app.app_context():
            return [dict(row) for row in get_db().execute(sql,params).fetchall()]

    def unlock(self):
        self.post('/finance/unlock',{'password':'FinanceQA123'})

    def plan(self,amount='1.000,00'):
        self.post('/patients/1/budgets/add',{'description':'Tratamento de teste','amount':amount})
        bid=self.query('SELECT id FROM budgets ORDER BY id DESC')[0]['id']
        self.post(f'/patients/1/budgets/{bid}/status/aprovado')
        return self.query('SELECT id FROM plan_items ORDER BY id DESC')[0]['id']

    def pending_plan(self,amount='1.000,00',installments='1'):
        self.plan(amount)
        self.post('/patients/1/plan/charge-selected',{'charge_all':'1','status':'pending','amount':amount,'installments_total':installments,'date':date.today().isoformat(),'due_date':'2027-01-31'})

    def test_pages_render_and_private_assets_are_local(self):
        for name in self.app.jinja_env.list_templates():
            self.app.jinja_env.get_template(name)
        for path in ['/','/patients/','/patients/new','/patients/1/edit','/agenda/','/crm/','/birthdays/','/settings']:
            with self.subTest(path=path):
                response=self.client.get(path)
                self.assertEqual(response.status_code,200)
                self.assertNotIn(b'cdn.jsdelivr.net',response.data)
                self.assertEqual(response.headers['Cache-Control'],'no-store')
        for tab in ['resumo','orcamentos','plano_ficha','evolucao','anamnese','agenda','odontograma','fotos','retornos','documentos','timeline']:
            with self.subTest(tab=tab):
                self.assertEqual(self.client.get('/patients/1?tab='+tab).status_code,200)
        self.unlock()
        for path in ['/finance/transactions','/finance/transactions/new','/finance/reports','/finance/caixa','/finance/caixa/historico','/finance/providers','/finance/providers/new','/finance/repasses','/finance/categories']:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code,200)
        for asset in ['logo.png','favicon.svg','app.css','mariane.css','app.js','vendor/bootstrap.min.css','vendor/fullcalendar.min.js','vendor/fullcalendar-pt-br.js','vendor/fonts/bootstrap-icons.woff2']:
            with self.client.get('/static/'+asset) as response:
                self.assertEqual(response.status_code,200)

    def test_budget_approval_preserves_financial_separation(self):
        self.plan()
        self.post('/patients/1/budgets/1/status/aprovado')
        self.assertEqual(len(self.query('SELECT * FROM plan_items')),1)
        self.assertEqual(self.query('SELECT * FROM transactions'),[])
        self.assertEqual(self.client.get('/patients/1/budgets/1/status/aprovado').status_code,405)
        self.assertEqual(self.client.get('/patients/1/budgets/1/print').status_code,200)

    def test_pending_charges_cannot_be_duplicated_and_cents_are_preserved(self):
        self.pending_plan('1.000,01','3')
        original=self.query('SELECT * FROM transactions ORDER BY id')
        self.assertEqual(sum(row['final_amount_cents'] for row in original),100001)
        self.assertEqual([row['due_date'] for row in original],['2027-01-31','2027-02-28','2027-03-31'])
        self.post('/patients/1/plan/charge-selected',{'charge_all':'1','status':'pending'})
        self.assertEqual(len(self.query('SELECT * FROM transactions')),3)
        self.assertEqual(sum(row['amount_cents'] for row in self.query('SELECT * FROM transaction_plan_items')),100001)

    def test_charge_default_is_receivable_instead_of_income(self):
        self.plan()
        self.post('/patients/1/plan/charge-selected',{'charge_all':'1'})
        row=self.query('SELECT * FROM transactions')[0]
        self.assertEqual((row['status'],row['balance_cents']),('pending',100000))
        self.assertEqual(self.query('SELECT * FROM transaction_payments'),[])

    def test_multi_procedure_allocations_preserve_cents_on_each_installment(self):
        self.plan('500,00');self.plan('500,00')
        self.post('/patients/1/plan/charge-selected',{'charge_all':'1','installments_total':'3','status':'pending','due_date':'2027-01-31'})
        for row in self.query('SELECT * FROM transactions'):
            allocated=sum(item['amount_cents'] for item in self.query('SELECT amount_cents FROM transaction_plan_items WHERE transaction_id=?',(row['id'],)))
            self.assertEqual(row['final_amount_cents'],allocated)
        self.unlock();self.post('/finance/transactions/1/payments',{'amount':'0,01'})
        contexts=[]
        def receiver(sender,template,context,**extra):contexts.append(context)
        template_rendered.connect(receiver,self.app)
        try:self.client.get('/patients/1?tab=plano_ficha')
        finally:template_rendered.disconnect(receiver,self.app)
        self.assertEqual(contexts[-1]['plan_summary']['received'],'0,01')

    def test_partial_payment_then_settlement_never_overpays(self):
        self.pending_plan()
        self.unlock()
        self.post('/finance/transactions/1/payments',{'amount':'300,00','payment_method':'pix','date':date.today().isoformat()})
        row=self.query('SELECT * FROM transactions')[0]
        self.assertEqual((row['paid_amount_cents'],row['balance_cents'],row['status']),(30000,70000,'pending'))
        self.post('/finance/transactions/1/payments',{'amount':'800,00'})
        self.assertEqual(len(self.query('SELECT * FROM transaction_payments')),1)
        self.post('/finance/transactions/1/payments',{'amount':'700,00','payment_method':'cash'})
        self.post('/finance/transactions/1/payments',{'amount':'700,00'})
        row=self.query('SELECT * FROM transactions')[0]
        self.assertEqual((row['paid_amount_cents'],row['balance_cents'],row['status']),(100000,0,'paid'))
        self.assertEqual(len(self.query('SELECT * FROM transaction_payments')),2)

    def test_plan_payment_settles_existing_debt_instead_of_creating_another(self):
        self.pending_plan()
        self.unlock()
        self.post('/patients/1/plan/payment',{'amount':'300,00','status':'paid','installments_total':'1'})
        self.post('/patients/1/plan/payment',{'amount':'700,00','status':'paid','installments_total':'1'})
        self.post('/patients/1/plan/payment',{'amount':'1.000,00','status':'paid'})
        rows=self.query('SELECT * FROM transactions')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['balance_cents'],0)
        self.assertEqual(sum(p['amount_cents'] for p in self.query('SELECT * FROM transaction_payments')),100000)

    def test_dashboard_counts_payments_in_month_received(self):
        self.plan()
        self.unlock()
        old=(date.today().replace(day=1)-timedelta(days=2)).isoformat()
        self.post('/finance/transactions/new',{'kind':'income','status':'pending','amount':'1.000,00','date':old,'due_date':old,'patient_id':'1'})
        self.post('/finance/transactions/1/payments',{'amount':'300,00','date':date.today().isoformat(),'payment_method':'pix'})
        captured=[]
        def receiver(sender,template,context,**extra):captured.append(context)
        template_rendered.connect(receiver,self.app)
        try:self.client.get('/')
        finally:template_rendered.disconnect(receiver,self.app)
        self.assertEqual(captured[-1]['stats']['income_month'],'300,00')
        self.assertEqual(captured[-1]['stats']['pending_receivables'],'700,00')

    def test_appointment_overlap_and_different_professionals(self):
        def appt(patient=1,provider=1,start='2027-02-10T09:00',end='2027-02-10T10:00',status='agendada'):
            return self.post('/agenda/event/create',{'patient_id':str(patient),'provider_id':str(provider),'start_at':start,'end_at':end,'status':status})
        appt();appt(patient=2)
        self.assertEqual(len(self.query('SELECT * FROM appointments')),1)
        self.unlock();self.post('/finance/providers/new',{'name':'Profissional de Teste','role':'Dentista','default_repasse_percent':'0'})
        appt(patient=2,provider=2)
        appt(patient=1,provider=2,start='2027-02-10T09:15',end='2027-02-10T09:45')
        self.assertEqual(len(self.query('SELECT * FROM appointments')),2)
        appt(patient=2,provider=1,start='2027-02-10T10:00',end='2027-02-10T10:30')
        self.assertEqual(len(self.query('SELECT * FROM appointments')),3)
        response=self.client.post('/agenda/event/3/update',data={'start_at':'2027-02-10T09:30','end_at':'2027-02-10T10:30'},headers={'X-CSRF-Token':self.token(),'X-Requested-With':'XMLHttpRequest'})
        self.assertEqual(response.status_code,409)
        self.assertEqual(self.query('SELECT start_at FROM appointments WHERE id=3')[0]['start_at'],'2027-02-10 10:00:00')
        events=self.client.get('/agenda/events?start=2027-02-10T09:30&end=2027-02-10T09:45').get_json()
        self.assertEqual(len(events),2)

    def test_appointment_constraints_cover_patient_form_and_cancellations(self):
        data={'patient_id':'1','start_at':'2027-02-10T09:00','end_at':'2027-02-10T10:00'}
        self.post('/agenda/event/create',data)
        self.post('/patients/2/appointments/add',{'start_at':'2027-02-10T09:30','end_at':'2027-02-10T10:30','provider_id':'1'})
        self.assertEqual(len(self.query('SELECT * FROM appointments')),1)
        self.post('/patients/1/appointments/1/status',{'status':'cancelada'})
        self.post('/agenda/event/create',dict(data,patient_id='2'))
        self.assertEqual(len(self.query('SELECT * FROM appointments')),2)
        self.post('/patients/1/appointments/1/status',{'status':'confirmada'})
        self.assertEqual(self.query('SELECT status FROM appointments WHERE id=1')[0]['status'],'cancelada')
        self.post('/agenda/event/create',dict(data,start_at='2027-02-11T11:00',end_at='2027-02-11T10:00'))
        self.assertEqual(len(self.query('SELECT * FROM appointments')),2)
        with self.app.app_context():
            with self.assertRaises(sqlite3.IntegrityError):
                get_db().execute("INSERT INTO appointments(patient_id,provider_id,title,start_at,end_at,status) VALUES(1,1,'Conflito','2027-02-10 09:30:00','2027-02-10 10:30:00','agendada')")
            get_db().rollback()

    def test_csrf_and_staff_permissions(self):
        self.assertEqual(self.client.post('/patients/new',data={'name':'Não deve salvar'}).status_code,400)
        self.assertEqual(len(self.query('SELECT * FROM patients')),2)
        self.post('/settings',{'action':'new_user','username':'recepcao_qa','password':'RecepcaoQA123','role':'recepcao'})
        staff=self.app.test_client();staff.get('/login')
        self.post('/login',{'username':'recepcao_qa','password':'RecepcaoQA123'},client=staff)
        response=staff.get('/settings')
        self.assertEqual(response.status_code,200)
        self.assertNotIn(b'asaas_api_key',response.data)
        self.assertNotIn(b'Equipe do consult',response.data)
        self.assertEqual(staff.get('/finance/transactions').status_code,403)
        self.assertEqual(staff.get('/settings/backup').status_code,302)
        self.assertEqual(self.post('/patients/1/plan/charge-selected',{'charge_all':'1'},client=staff).status_code,403)

    def test_odontogram_clinical_records_and_prints_persist(self):
        self.post('/patients/1/anamnese/save',{'queixa':'Avaliação de teste','alergias':'Registro fictício','diabetes':'1'})
        self.post('/patients/1/evolutions/add',{'title':'Atendimento de teste','note':'Registro fictício','performed_at':'2027-02-10T09:00'})
        for tooth in ['11','48']:
            response=self.client.post('/patients/1/odontograma/save_json',json={'tooth':tooth,'status':'carie','note':'Nota de teste'},headers={'X-CSRF-Token':self.token()})
            self.assertEqual(response.status_code,200)
        response=self.client.post('/patients/1/odontograma/save_json',json={'tooth':'99','status':'carie'},headers={'X-CSRF-Token':self.token()})
        self.assertEqual(response.status_code,400)
        self.assertEqual(len(self.query('SELECT * FROM odontograma')),2)
        for path in ['/patients/1/anamnese/1','/patients/1/anamnese/1/print','/patients/1/evolutions/1','/patients/1/evolutions/1/print']:
            with self.subTest(path=path):self.assertEqual(self.client.get(path).status_code,200)
        self.assertIn(b'Nota de teste',self.client.get('/patients/1?tab=odontograma').data)

    def test_backup_and_restart_keep_all_records(self):
        self.pending_plan()
        folder=Path(self.config['UPLOAD_FOLDER'])/'patients'/'1';folder.mkdir(parents=True)
        (folder/'qa.txt').write_text('Arquivo fictício para validar a cópia')
        response=self.client.get('/settings/backup')
        self.assertEqual(response.status_code,200)
        with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
            self.assertIn('uploads/patients/1/qa.txt',archive.namelist())
            restored=Path(self.temp.name)/'restored.sqlite3';restored.write_bytes(archive.read('database.sqlite3'))
            with sqlite3.connect(restored) as con:
                self.assertEqual(con.execute('SELECT COUNT(*) FROM patients').fetchone()[0],2)
                self.assertEqual(con.execute('SELECT SUM(balance_cents) FROM transactions').fetchone()[0],100000)
        another=create_app(self.config)
        self.assertEqual(another.test_client().get('/setup').status_code,302)
        self.assertEqual(len(self.query('SELECT * FROM providers')),1)
        self.assertEqual(len(self.query('SELECT * FROM users')),1)

    def test_search_accents_pagination_and_exports(self):
        response=self.client.get('/patients/?q=jose')
        self.assertIn('José de Teste'.encode(),response.data)
        self.assertNotIn(b'Maria de Teste',response.data)
        self.unlock()
        self.pending_plan()
        self.post('/finance/transactions/1/payments',{'amount':'100,00','date':date.today().isoformat()})
        for kind,mime in [('csv','text/csv'),('excel','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),('pdf','application/pdf')]:
            response=self.client.get('/finance/export/'+kind+'?period=all')
            self.assertEqual(response.status_code,200)
            self.assertTrue(response.content_type.startswith(mime),response.content_type)
        self.assertEqual(self.client.post('/finance/unlock?next=https://example.org',data={'password':'FinanceQA123','csrf_token':self.token()}).location,'/finance/transactions')


if __name__=='__main__':
    unittest.main()
