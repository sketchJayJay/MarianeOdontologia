"""Validação comum à agenda e à ficha; gatilhos impedem conflitos simultâneos."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from .db import get_db
STATUSES={'agendada','confirmada','compareceu','faltou','cancelada'}


def normalize_datetime(value):
    if not value:
        return None
    try:
        dt=datetime.fromisoformat(str(value).strip().replace('Z','+00:00'))
        if dt.tzinfo:
            dt=dt.astimezone(ZoneInfo('America/Sao_Paulo')).replace(tzinfo=None)
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except (ValueError,TypeError):
        return None


def validate_appointment(patient_id,provider_id,start_at,end_at,status='agendada',exclude_id=0):
    db=get_db()
    start=normalize_datetime(start_at)
    end=normalize_datetime(end_at)
    if not start or (end_at and not end):
        raise ValueError('Informe uma data e um horário válidos.')
    if not end:
        end=(datetime.fromisoformat(start)+timedelta(minutes=30)).strftime('%Y-%m-%d %H:%M:%S')
    if end<=start:
        raise ValueError('O horário de término precisa ser depois do início.')
    if not db.execute('SELECT 1 FROM patients WHERE id=?',(patient_id,)).fetchone():
        raise ValueError('Selecione um paciente válido.')
    if not provider_id:
        row=db.execute('SELECT id FROM providers WHERE active=1 ORDER BY id LIMIT 1').fetchone()
        provider_id=row['id'] if row else None
    if provider_id and not db.execute('SELECT 1 FROM providers WHERE id=? AND active=1',(provider_id,)).fetchone():
        raise ValueError('Selecione um profissional ativo.')
    status=status if status in STATUSES else 'agendada'
    if status!='cancelada':
        conflict=db.execute('''SELECT id FROM appointments a WHERE a.id<>? AND a.status<>'cancelada'
            AND a.start_at<? AND COALESCE(a.end_at,datetime(a.start_at,'+30 minutes'))>?
            AND (COALESCE(a.provider_id,0)=COALESCE(?,0) OR a.patient_id=?) LIMIT 1''',
            (exclude_id,end,start,provider_id,patient_id)).fetchone()
        if conflict:
            raise ValueError('Esse horário já está ocupado para o profissional ou para o paciente.')
    return provider_id,start,end,status


def init_schedule_constraints():
    db=get_db()
    for kind,suffix in (('INSERT','insert'),('UPDATE OF start_at,end_at,provider_id,patient_id,status','update')):
        db.executescript(f'''CREATE TRIGGER IF NOT EXISTS agenda_no_overlap_{suffix}
            BEFORE {kind} ON appointments
            WHEN NEW.status<>'cancelada' AND EXISTS (
                SELECT 1 FROM appointments a WHERE a.id<>COALESCE(NEW.id,-1) AND a.status<>'cancelada'
                AND a.start_at<COALESCE(NEW.end_at,datetime(NEW.start_at,'+30 minutes'))
                AND COALESCE(a.end_at,datetime(a.start_at,'+30 minutes'))>NEW.start_at
                AND (COALESCE(a.provider_id,0)=COALESCE(NEW.provider_id,0) OR a.patient_id=NEW.patient_id))
            BEGIN SELECT RAISE(ABORT,'agenda_conflict'); END;''')
    db.execute('CREATE INDEX IF NOT EXISTS idx_appointments_schedule ON appointments(provider_id,start_at,end_at)')
    db.commit()
