from pathlib import Path
import shutil
import uuid
from fastapi import Depends, Header, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from .database import connect, execute, init_db, one, rows, is_postgres
from .security import decode_token, hash_password

UPLOAD_DIR = Path('uploads')
UPLOAD_DIR.mkdir(exist_ok=True)


def add_cors(app):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=['*'],
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )


def ensure_schema_upgrades():
    with connect() as conn:
        if is_postgres():
            execute(conn, 'ALTER TABLE assignments ADD COLUMN IF NOT EXISTS file_url TEXT')
            execute(conn, 'ALTER TABLE assignments ADD COLUMN IF NOT EXISTS file_name TEXT')
            execute(conn, 'ALTER TABLE submissions ADD COLUMN IF NOT EXISTS file_name TEXT')
        else:
            for stmt in [
                'ALTER TABLE assignments ADD COLUMN file_url TEXT',
                'ALTER TABLE assignments ADD COLUMN file_name TEXT',
                'ALTER TABLE submissions ADD COLUMN file_name TEXT',
            ]:
                try:
                    execute(conn, stmt)
                except Exception:
                    pass


def seed_demo_data():
    with connect() as conn:
        demo_users = [
            ('admin@edusync.edu', 'Admin EduSync', 'admin'),
            ('teacher@edusync.edu', 'Anna Nowak', 'teacher'),
            ('student@edusync.edu', 'Jan Kowalski', 'student'),
        ]
        for email, name, role in demo_users:
            if is_postgres():
                execute(
                    conn,
                    'INSERT INTO users(email, full_name, password_hash, role) VALUES(?,?,?,?) ON CONFLICT(email) DO NOTHING',
                    [email, name, hash_password('password123'), role],
                )
            else:
                execute(
                    conn,
                    'INSERT OR IGNORE INTO users(email, full_name, password_hash, role) VALUES(?,?,?,?)',
                    [email, name, hash_password('password123'), role],
                )

def startup_database():
    init_db()
    ensure_schema_upgrades()
    seed_demo_data()


def current_user(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Missing bearer token')
    payload = decode_token(authorization.split(' ', 1)[1])
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid token')
    with connect() as conn:
        user = one(execute(conn, 'SELECT id,email,full_name,role,is_active,created_at FROM users WHERE id=?', [payload['sub']]))
    if not user or not user['is_active']:
        raise HTTPException(status_code=401, detail='Inactive user')
    return user


def require_roles(*roles: str):
    def dep(user=Depends(current_user)):
        if user['role'] not in roles:
            raise HTTPException(status_code=403, detail='Insufficient permissions')
        return user
    return dep


def save_upload(file: UploadFile | None):
    if not file or not file.filename:
        return None, None
    safe_name = file.filename.replace('/', '_').replace('\\', '_')
    saved_name = f'{uuid.uuid4().hex}_{safe_name}'
    file_path = UPLOAD_DIR / saved_name
    with file_path.open('wb') as buffer:
        shutil.copyfileobj(file.file, buffer)
    return f'/uploads/{saved_name}', file.filename
