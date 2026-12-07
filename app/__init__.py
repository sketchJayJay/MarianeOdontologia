from __future__ import annotations
import os
import sqlite3
import time
from datetime import date, datetime
from pathlib import Path
from flask import Flask, g, jsonify, flash, redirect, render_template, request, session, url_for
from .db import close_db, get_db, init_db, ensure_seed_data
from .auth import bp as auth_bp
from .dashboard import bp as dashboard_bp
from .patients import bp as patients_bp
from .finance import bp as finance_bp
from .agenda import bp as agenda_bp
from .birthdays import bp as birthdays_bp
from .crm import bp as crm_bp
from .security import init_security, local_next, persistent_secret


def create_app(test_config=None) -> Flask:
    os.environ.setdefault('TZ','America/Sao_Paulo')
    if hasattr(time,'tzset'):
        time.tzset()
    app=Flask(__name__,instance_relative_config=True)
    app.config.update(
        DB_PATH=os.environ.get('DB_PATH',str(Path(app.instance_path)/'mariane_chicarelli.sqlite3')),
        APP_VERSION='1.0.0',
        UPLOAD_FOLDER=os.environ.get('UPLOAD_FOLDER',str(Path(app.instance_path)/'uploads')),
        ASAAS_API_KEY=os.environ.get('ASAAS_API_KEY',''),
        ASAAS_ENV=os.environ.get('ASAAS_ENV',''),
        FINANCE_PASSWORD=os.environ.get('FINANCE_PASSWORD',''),
        SECRET_KEY=os.environ.get('SECRET_KEY',''),
        SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE','0')=='1')
    for key in ('CLINIC_NAME','CLINIC_PHONE','CLINIC_ADDRESS','CLINIC_EMAIL','CLINIC_RESPONSIBLE','CLINIC_CNPJ'):
        app.config[key]=os.environ.get(key,'')
    if test_config:
        app.config.update(test_config)
    if not app.config['SECRET_KEY']:
        app.config['SECRET_KEY']=persistent_secret(Path(app.config['DB_PATH']).parent/'.session-key')
    Path(app.config['UPLOAD_FOLDER']).mkdir(parents=True,exist_ok=True)
    for bp in (auth_bp,dashboard_bp,patients_bp,finance_bp,agenda_bp,birthdays_bp,crm_bp):
        app.register_blueprint(bp)
    init_security(app)
    app.teardown_appcontext(close_db)

    @app.context_processor
    def clinic_context():
        settings={r['key']:r['value'] or '' for r in get_db().execute('SELECT key,value FROM app_settings')}
        result={key:app.config.get(key) or settings.get(key.lower()) or '' for key in (
            'CLINIC_NAME','CLINIC_PHONE','CLINIC_ADDRESS','CLINIC_EMAIL','CLINIC_RESPONSIBLE','CLINIC_CNPJ')}
        result['CLINIC_NAME']=result['CLINIC_NAME'] or 'Dra. Mariane Chicarelli • Odontologia'
        today=date.today()
        days=['segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado','domingo']
        months=['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro']
        result.update(finance_unlocked=bool(session.get('finance_unlocked')),
            current_role=g.user['role'] if getattr(g,'user',None) else '',
            role_names={'admin':'Administradora','recepcao':'Recepção','profissional':'Profissional','financeiro':'Financeiro'},
            APP_VERSION=app.config['APP_VERSION'],
            ASAAS_ENV=app.config.get('ASAAS_ENV') or settings.get('asaas_env','sandbox'),
            date_label=f'{days[today.weekday()].capitalize()}, {today.day:02d} de {months[today.month-1]}',
            today_iso=today.isoformat(),year=today.year)
        return result

    @app.template_filter('brdate')
    def brdate(value):
        try:
            return datetime.fromisoformat(str(value).replace('Z','+00:00')).strftime('%d/%m/%Y')
        except (ValueError,TypeError):
            return value or '—'

    @app.get('/health')
    def health():
        get_db().execute('SELECT 1').fetchone()
        return jsonify(status='ok',version=app.config['APP_VERSION'])

    @app.get('/sw.js')
    def service_worker():
        return app.send_static_file('sw.js')

    @app.errorhandler(sqlite3.IntegrityError)
    def integrity_error(error):
        get_db().rollback()
        if 'agenda_' not in str(error):
            app.logger.exception('Falha de integridade ao salvar')
            return render_template('error.html',code=409,message='Esse registro está em uso ou já existe. Confira os dados antes de salvar.'),409
        message='Esse horário está ocupado para o profissional ou para o paciente. Escolha outro horário.'
        if request.headers.get('X-Requested-With')=='XMLHttpRequest':
            return jsonify(ok=False,error=message),409
        flash(message,'warning')
        source=request.referrer.removeprefix(request.host_url.rstrip('/')) if request.referrer else ''
        return redirect(local_next(source,url_for('agenda.calendar_view')))

    for code in (400,403,404,413):
        app.register_error_handler(code,lambda error:(render_template('error.html',code=error.code,message=error.description),error.code))

    @app.errorhandler(500)
    def server_error(error):
        return render_template('error.html',code=500,message='Não foi possível concluir esta operação. Volte à página anterior e confira os dados.'),500

    with app.app_context():
        init_db()
        ensure_seed_data()
        from .scheduling import init_schedule_constraints
        init_schedule_constraints()
        db=get_db()
        if not db.execute("SELECT 1 FROM app_settings WHERE key='mariane_initialized'").fetchone():
            db.execute("INSERT INTO providers(name,role,default_repasse_percent,active) VALUES(?,'Dentista',0,1)",('Dra. Mariane Chicarelli',))
            db.execute("INSERT INTO app_settings(key,value) VALUES('mariane_initialized','1')")
            db.commit()
    return app
