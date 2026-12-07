"""Uso: python scripts/backup.py --destination /data/backups --keep 8"""
import argparse
import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
from app.backups import backup_archive
parser=argparse.ArgumentParser()
parser.add_argument('--destination',default='/data/backups')
parser.add_argument('--keep',type=int,default=8)
args=parser.parse_args()
if args.keep<1:
    parser.error('--keep precisa ser pelo menos 1')
app=create_app()
with app.app_context():
    folder=Path(args.destination);folder.mkdir(parents=True,exist_ok=True)
    target=folder/('backup_mariane_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.zip')
    temporary=target.with_suffix('.partial')
    with temporary.open('xb') as file:
        file.write(backup_archive().getbuffer())
    temporary.replace(target)
    for expired in sorted(folder.glob('backup_mariane_*.zip'),key=lambda p:p.stat().st_mtime,reverse=True)[args.keep:]:
        expired.unlink()
    print('Backup criado:',target.name)
