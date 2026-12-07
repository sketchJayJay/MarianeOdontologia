"""Cópias consistentes do SQLite, incluindo dados que estejam no WAL."""
import io
import json
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from flask import current_app
from .db import get_db


def backup_archive():
    output=io.BytesIO()
    with tempfile.TemporaryDirectory(prefix='mariane-backup-') as folder:
        snapshot=Path(folder)/'database.sqlite3'
        with sqlite3.connect(snapshot) as destination:
            get_db().backup(destination)
        with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(snapshot,'database.sqlite3')
            uploads=Path(current_app.config['UPLOAD_FOLDER'])
            for file in uploads.rglob('*'):
                if file.is_file() and not file.is_symlink():
                    archive.write(file,str(Path('uploads')/file.relative_to(uploads)))
            archive.writestr('manifest.json',json.dumps({'app':'Mariane Chicarelli','version':current_app.config['APP_VERSION'],'created_at':datetime.now().isoformat()},ensure_ascii=False))
            archive.writestr('LEIA-ME.txt','Backup da clínica Mariane Chicarelli. Contém banco e fotos. Para restaurar, pare o aplicativo, preserve uma cópia dos dados atuais, substitua o banco no caminho DB_PATH e a pasta de fotos no caminho UPLOAD_FOLDER e reinicie. Os arquivos -wal e -shm antigos só devem ser removidos com o aplicativo parado e após preservar a cópia atual. Não envie este backup ao GitHub.\n')
    output.seek(0)
    return output
