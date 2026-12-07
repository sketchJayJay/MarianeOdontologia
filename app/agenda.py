# -*- coding: utf-8 -*-
from __future__ import annotations

from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, current_app
from .auth import login_required
from .db import get_db
from .scheduling import normalize_datetime, validate_appointment

bp = Blueprint("agenda", __name__, url_prefix="/agenda")

def _iso_to_sql(value):
    return normalize_datetime(value)


def _sql_to_iso(dt_sql: str | None) -> str | None:
    if not dt_sql:
        return None
    s = str(dt_sql).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace(" ", "T"))
        return dt.strftime("%Y-%m-%dT%H:%M:%S")
    except Exception:
        return None


def _digits_phone(value: str | None) -> str:
    return "".join(ch for ch in (value or "") if ch.isdigit())


def _get_or_create_quick_patient(db, name: str, phone: str = "") -> int | None:
    """Cria cadastro mínimo pela agenda quando o paciente ainda não existe."""
    name = (name or "").strip()
    phone = (phone or "").strip()
    if not name:
        return None

    # Evita duplicar quando já existe o mesmo nome e telefone.
    if phone:
        digits = _digits_phone(phone)
        rows = db.execute(
            "SELECT id, phone FROM patients WHERE lower(trim(name))=lower(trim(?)) ORDER BY id ASC",
            (name,),
        ).fetchall()
        for row in rows:
            if _digits_phone(row["phone"] or "") == digits:
                return int(row["id"])
    else:
        existing = db.execute(
            "SELECT id FROM patients WHERE lower(trim(name))=lower(trim(?)) ORDER BY id ASC LIMIT 1",
            (name,),
        ).fetchone()
        if existing:
            return int(existing["id"])

    db.execute(
        "INSERT INTO patients(name, phone, notes) VALUES(?,?,?)",
        (name, phone or None, "Cadastro rápido criado pela agenda."),
    )
    return int(db.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])

@bp.get("/")
@login_required
def calendar_view():
    db = get_db()
    patients = db.execute("SELECT id, name, phone FROM patients ORDER BY name COLLATE NOCASE").fetchall()
    providers = db.execute("SELECT id, name FROM providers WHERE active=1 ORDER BY name COLLATE NOCASE").fetchall()
    settings={r["key"]:r["value"] or "" for r in db.execute("SELECT key,value FROM app_settings")}
    return render_template("agenda_calendar.html", patients=patients, providers=providers,
        reminder_template=settings.get("whatsapp_reminder_template", "Olá, {paciente}! Sua consulta na {clinica} está marcada para {data} às {hora}. Podemos confirmar?"),
        clinic_name=current_app.config.get("CLINIC_NAME") or settings.get("clinic_name") or "Dra. Mariane Chicarelli")

@bp.get("/events")
@login_required
def events():
    db = get_db()
    start = request.args.get("start")  # ISO
    end = request.args.get("end")
    provider_id = request.args.get("provider_id", type=int)

    start_sql = _iso_to_sql(start) or "1970-01-01 00:00:00"
    end_sql = _iso_to_sql(end) or "2999-12-31 23:59:59"

    where_extra = ""
    params = [end_sql, start_sql]
    if provider_id:
        where_extra = " AND a.provider_id = ? "
        params.append(provider_id)

    rows = db.execute(
        f"""
        SELECT a.id, a.title, a.start_at, a.end_at, a.note, a.status,
               a.patient_id, p.name AS patient_name, p.phone AS patient_phone,
               a.provider_id, pr.name AS provider_name
          FROM appointments a
          JOIN patients p ON p.id = a.patient_id
          LEFT JOIN providers pr ON pr.id = a.provider_id
         WHERE a.start_at < ? AND COALESCE(a.end_at,datetime(a.start_at,'+30 minutes')) > ? {where_extra}
         ORDER BY a.start_at ASC
        """,
        tuple(params),
    ).fetchall()

    out = []
    for r in rows:
        start_iso = _sql_to_iso(r["start_at"])
        end_iso = _sql_to_iso(r["end_at"]) if r["end_at"] else None
        if not end_iso and start_iso:
            # padrão: 30 minutos
            try:
                dt = datetime.fromisoformat(start_iso)
                end_iso = (dt + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S")
            except Exception:
                end_iso = None

        status = r["status"] if "status" in r.keys() and r["status"] else "agendada"
        status_colors = {
            "agendada": "#547d6f",
            "confirmada": "#6c9163",
            "compareceu": "#5f8a95",
            "faltou": "#b78370",
            "cancelada": "#6c757d",
        }
        out.append({
            "id": r["id"],
            "title": f"{r['patient_name']} • {r['title']}",
            "start": start_iso,
            "end": end_iso,
            "backgroundColor": status_colors.get(status, "#547d6f"),
            "borderColor": status_colors.get(status, "#547d6f"),
            "extendedProps": {
                "patient_id": r["patient_id"],
                "patient_name": r["patient_name"],
                "patient_phone": r["patient_phone"] or "",
                "provider_id": r["provider_id"],
                "provider_name": r["provider_name"] or "",
                "note": r["note"] or "",
                "raw_title": r["title"] or "Consulta",
                "status": status,
            }
        })
    return jsonify(out)

@bp.post("/event/create")
@login_required
def create_event():
    db = get_db()
    patient_id = request.form.get("patient_id", type=int)
    provider_id = request.form.get("provider_id", type=int)
    if not patient_id:
        patient_id = _get_or_create_quick_patient(db, request.form.get("new_patient_name", ""), request.form.get("new_patient_phone", ""))
    try:
        provider_id, start_at, end_at, status = validate_appointment(patient_id, provider_id,
            request.form.get("start_at"), request.form.get("end_at"), request.form.get("status", "agendada"))
    except ValueError as error:
        db.rollback()
        flash(str(error), "warning")
        return redirect(url_for("agenda.calendar_view"))
    db.execute("INSERT INTO appointments(patient_id,provider_id,title,start_at,end_at,note,status) VALUES(?,?,?,?,?,?,?)",
        (patient_id, provider_id, (request.form.get("title") or "Consulta").strip()[:150], start_at, end_at, request.form.get("note", ""), status))
    db.commit()
    flash("Agendamento criado. A mensagem de confirmação está disponível ao abrir a consulta.", "success")
    return redirect(url_for("agenda.calendar_view"))


@bp.post("/event/<int:aid>/update")
@login_required
def update_event(aid: int):
    db = get_db()
    appt = db.execute("SELECT * FROM appointments WHERE id=?", (aid,)).fetchone()
    if not appt:
        return jsonify(ok=False, error="Consulta não encontrada."), 404
    patient_id = request.form.get("patient_id", type=int) or appt["patient_id"]
    provider_id = request.form.get("provider_id", type=int) if "provider_id" in request.form else appt["provider_id"]
    try:
        provider_id, start_at, end_at, status = validate_appointment(patient_id, provider_id,
            request.form.get("start_at") or appt["start_at"],
            request.form.get("end_at") if "end_at" in request.form else appt["end_at"],
            request.form.get("status") or appt["status"], aid)
    except ValueError as error:
        return jsonify(ok=False, error=str(error)), 409
    title = (request.form.get("title") if "title" in request.form else appt["title"]) or "Consulta"
    note = request.form.get("note") if "note" in request.form else appt["note"]
    db.execute("UPDATE appointments SET patient_id=?,provider_id=?,title=?,start_at=?,end_at=?,note=?,status=? WHERE id=?",
        (patient_id, provider_id, title.strip()[:150], start_at, end_at, note, status, aid))
    db.commit()
    return jsonify(ok=True)


@bp.post("/event/<int:aid>/delete")
@login_required
def delete_event(aid: int):
    db = get_db()
    db.execute("DELETE FROM appointments WHERE id=?", (aid,))
    db.commit()
    flash("Agendamento excluído.", "success")
    return redirect(url_for("agenda.calendar_view"))
