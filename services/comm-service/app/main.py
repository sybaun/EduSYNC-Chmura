from fastapi import Depends, FastAPI, HTTPException
from common.core import add_cors, current_user, startup_database
from common.database import connect, execute, one, rows
from common.schemas import MessageIn

app = FastAPI(title='EduSync Communication Service', version='micro-v1')
add_cors(app)

@app.on_event('startup')
def startup():
    startup_database()

@app.get('/health')
def health():
    return {'status': 'ok', 'service': 'comm-service'}

@app.get('/api/messages')
def list_messages(user=Depends(current_user)):
    with connect() as conn:
        return rows(execute(conn, '''
            SELECT m.*, us.full_name AS sender_name, ur.full_name AS receiver_name
            FROM messages m
            JOIN users us ON us.id=m.sender_id
            JOIN users ur ON ur.id=m.receiver_id
            WHERE m.receiver_id=? OR m.sender_id=?
            ORDER BY m.created_at DESC
        ''', [user['id'], user['id']]))

@app.post('/api/messages')
def send_message(data: MessageIn, user=Depends(current_user)):
    if data.receiver_id == user['id']:
        raise HTTPException(status_code=400, detail='Cannot send message to yourself')
    if not data.subject.strip():
        raise HTTPException(status_code=400, detail='Subject is required')
    if not data.body.strip():
        raise HTTPException(status_code=400, detail='Body is required')
    with connect() as conn:
        receiver = one(execute(conn, 'SELECT id, role, is_active FROM users WHERE id=?', [data.receiver_id]))
        if not receiver or not receiver['is_active']:
            raise HTTPException(status_code=404, detail='Receiver not found')
        if user['role'] == 'student' and receiver['role'] != 'admin':
            allowed = one(execute(conn, '''
                SELECT 1
                FROM courses c
                JOIN enrollments e ON e.course_id = c.id
                WHERE e.student_id = ? AND c.teacher_id = ?
                LIMIT 1
            ''', [user['id'], data.receiver_id]))
            if not allowed:
                raise HTTPException(status_code=403, detail='You can message only your course teachers')
        if hasattr(conn, 'cursor'):
            cur = execute(conn, '''
                INSERT INTO messages(sender_id, receiver_id, reply_to_id, subject, body)
                VALUES(?, ?, ?, ?, ?)
            ''', [user['id'], data.receiver_id, data.reply_to_id, data.subject.strip(), data.body.strip()])
            mid = cur.lastrowid if hasattr(cur, 'lastrowid') else one(execute(conn, 'SELECT id FROM messages WHERE sender_id=? ORDER BY id DESC', [user['id']]))['id']
        return one(execute(conn, '''
            SELECT m.*, us.full_name AS sender_name, ur.full_name AS receiver_name
            FROM messages m
            JOIN users us ON us.id = m.sender_id
            JOIN users ur ON ur.id = m.receiver_id
            WHERE m.id = ?
        ''', [mid]))

@app.patch('/api/messages/{message_id}/read')
def mark_read(message_id: int, user=Depends(current_user)):
    with connect() as conn:
        execute(conn, 'UPDATE messages SET is_read=1 WHERE id=? AND receiver_id=?', [message_id, user['id']])
    return {'status': 'ok'}

@app.get('/api/notifications')
def notifications(user=Depends(current_user)):
    with connect() as conn:
        return rows(execute(conn, 'SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC', [user['id']]))
