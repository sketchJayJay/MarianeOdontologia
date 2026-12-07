"""Proteções de sessão, formulários e senha do financeiro."""
from __future__ import annotations
import hmac
import secrets
import time
from datetime import timedelta
from pathlib import Path
from flask import abort, current_app, g, jsonify, request, session
from werkzeug.security import check_password_hash


def persistent_secret(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('x', encoding='utf-8') as file:
            file.write(secrets.token_hex(32))
        path.chmod(0o600)
    except FileExistsError:
        pass
    value = path.read_text(encoding='utf-8').strip()
    if len(value) < 32:
        raise RuntimeError('A chave de sessão está incompleta. Verifique o volume de dados.')
    return value


def csrf_token() -> str:
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_urlsafe(32)
    return session['csrf_token']


def can_finance() -> bool:
    user = getattr(g, 'user', None)
    return bool(user and user['role'] in {'admin', 'financeiro'})


def verify_finance_password(password: str) -> bool:
    from .db import get_db
    override = current_app.config.get('FINANCE_PASSWORD') or ''
    if override:
        return hmac.compare_digest(password.encode(), override.encode())
    row = get_db().execute("SELECT value FROM app_settings WHERE key='finance_password'").fetchone()
    stored = row['value'] if row else ''
    return bool(stored and stored.startswith(('scrypt:', 'pbkdf2:')) and check_password_hash(stored, password))


def local_next(value: str | None, fallback: str) -> str:
    if value and value.startswith('/') and not value.startswith('//') and '\\' not in value and not any(ord(c) < 32 for c in value):
        return value
    return fallback


def init_security(app):
    app.config.update(SESSION_COOKIE_NAME='mariane_session', SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax', PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=20*1024*1024, MAX_FORM_MEMORY_SIZE=4*1024*1024)
    app.context_processor(lambda: {'csrf_token': csrf_token, 'can_finance': can_finance()})

    @app.before_request
    def protect_request():
        if session.get('finance_unlocked') and time.time()-session.get('finance_unlocked_at', 0)>1800:
            session.pop('finance_unlocked', None)
        if request.method in {'POST', 'PUT', 'PATCH', 'DELETE'}:
            expected = session.get('csrf_token', '')
            supplied = request.headers.get('X-CSRF-Token') or request.form.get('csrf_token', '')
            if not expected or not hmac.compare_digest(str(expected), str(supplied)):
                if request.is_json or request.headers.get('X-Requested-With')=='XMLHttpRequest':
                    return jsonify(ok=False,error='Sua sessão expirou. Atualize a página e tente novamente.'),400
                abort(400,description='Sua sessão expirou. Atualize a página antes de salvar.')
        if request.blueprint=='finance' and getattr(g,'user',None) and not can_finance():
            abort(403,description='O financeiro está disponível para administradores e usuários do financeiro.')
        actions={'patients.plan_charge_selected','patients.plan_payment','patients.patient_quick_payment','patients.patient_transaction_delete'}
        if request.endpoint in actions and getattr(g,'user',None) and not can_finance():
            abort(403,description='Seu perfil não permite alterar pagamentos e cobranças.')

    @app.after_request
    def security_headers(response):
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='SAMEORIGIN'
        response.headers['Referrer-Policy']='same-origin'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; frame-ancestors 'self'; base-uri 'self'; form-action 'self'"
        if request.endpoint not in {'static'}:
            response.headers['Cache-Control']='no-store'
        return response
