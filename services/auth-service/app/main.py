from fastapi import Depends, FastAPI, HTTPException
from common.core import add_cors, current_user, startup_database
from common.database import connect, execute, one, rows
from common.security import create_token, hash_password, verify_password
from common.schemas import RegisterIn, LoginIn

app = FastAPI(title='EduSync Auth Service', version='micro-v1')
add_cors(app)

@app.on_event('startup')
def startup():
    startup_database()

@app.get('/health')
def health():
    return {'status': 'ok', 'service': 'auth-service'}

@app.post('/api/auth/register')
def register(data: RegisterIn):
    if data.role not in {'admin', 'teacher', 'student'}:
        raise HTTPException(status_code=400, detail='Invalid role')
    with connect() as conn:
        try:
            cur = execute(conn, 'INSERT INTO users(email, full_name, password_hash, role) VALUES(?,?,?,?)', [data.email, data.full_name, hash_password(data.password), data.role])
            user_id = cur.lastrowid if hasattr(cur, 'lastrowid') else one(execute(conn, 'SELECT id FROM users WHERE email=?', [data.email]))['id']
        except Exception:
            raise HTTPException(status_code=409, detail='Email already exists')
    return {'id': user_id, 'email': data.email, 'role': data.role}

@app.post('/api/auth/login')
def login(data: LoginIn):
    with connect() as conn:
        user = one(execute(conn, 'SELECT * FROM users WHERE email=?', [data.email]))
    if not user or not verify_password(data.password, user['password_hash']):
        raise HTTPException(status_code=401, detail='Invalid email or password')
    token = create_token({'sub': user['id'], 'role': user['role']})
    return {'access_token': token, 'token_type': 'bearer', 'user': {'id': user['id'], 'email': user['email'], 'full_name': user['full_name'], 'role': user['role']}}

@app.get('/api/auth/me')
def me(user=Depends(current_user)):
    return user

@app.get('/api/users')
def list_users(user=Depends(current_user)):
    with connect() as conn:
        if user['role'] == 'student':
            sql = '''
                SELECT DISTINCT u.id, u.email, u.full_name, u.role, u.is_active, u.created_at
                FROM users u
                LEFT JOIN courses c ON c.teacher_id = u.id
                LEFT JOIN enrollments e ON e.course_id = c.id
                WHERE u.is_active = 1
                  AND u.id != ?
                  AND (u.role = 'admin' OR (u.role = 'teacher' AND e.student_id = ?))
                ORDER BY u.role, u.full_name
            '''
            return rows(execute(conn, sql, [user['id'], user['id']]))
        return rows(execute(conn, '''
            SELECT id, email, full_name, role, is_active, created_at
            FROM users
            WHERE is_active = 1 AND id != ?
            ORDER BY role, full_name
        ''', [user['id']]))
