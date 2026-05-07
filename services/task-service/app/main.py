from fastapi import Depends, FastAPI, HTTPException, UploadFile, File, Form
from common.core import add_cors, require_roles, save_upload, startup_database
from common.database import connect, execute, is_postgres, one, rows
from common.schemas import GradeIn

app = FastAPI(title='EduSync Task Service', version='micro-v1')
add_cors(app)

@app.on_event('startup')
def startup():
    startup_database()

@app.get('/health')
def health():
    return {'status': 'ok', 'service': 'task-service'}

@app.post('/api/modules/{module_id}/assignments')
def add_assignment(module_id: int, title: str = Form(...), description: str = Form(''), deadline: str = Form(...), file: UploadFile | None = File(None), user=Depends(require_roles('teacher', 'admin'))):
    with connect() as conn:
        module = one(execute(conn, '''SELECT m.*, c.teacher_id FROM modules m JOIN courses c ON c.id = m.course_id WHERE m.id = ?''', [module_id]))
        if not module:
            raise HTTPException(status_code=404, detail='Module not found')
        if user['role'] == 'teacher' and module['teacher_id'] != user['id']:
            raise HTTPException(status_code=403, detail='Not your course')
        file_url, file_name = save_upload(file)
        if is_postgres():
            cur = execute(conn, 'INSERT INTO assignments(module_id, title, description, deadline, file_url, file_name) VALUES(?, ?, ?, ?, ?, ?) RETURNING id', [module_id, title, description, deadline, file_url, file_name])
            aid = cur.fetchone()['id']
        else:
            cur = execute(conn, 'INSERT INTO assignments(module_id, title, description, deadline, file_url, file_name) VALUES(?, ?, ?, ?, ?, ?)', [module_id, title, description, deadline, file_url, file_name])
            aid = cur.lastrowid
        return one(execute(conn, 'SELECT * FROM assignments WHERE id=?', [aid]))

@app.post('/api/assignments/{assignment_id}/submit')
def submit_assignment(assignment_id: int, content: str = Form(''), file: UploadFile | None = File(None), user=Depends(require_roles('student'))):
    with connect() as conn:
        assignment = one(execute(conn, '''
            SELECT a.*, c.id AS course_id
            FROM assignments a
            JOIN modules m ON m.id = a.module_id
            JOIN courses c ON c.id = m.course_id
            JOIN enrollments e ON e.course_id = c.id
            WHERE a.id = ? AND e.student_id = ?
        ''', [assignment_id, user['id']]))
        if not assignment:
            raise HTTPException(status_code=404, detail='Assignment not found')
        file_url, file_name = save_upload(file)
        existing = one(execute(conn, 'SELECT * FROM submissions WHERE assignment_id=? AND student_id=?', [assignment_id, user['id']]))
        if existing:
            existing_grade = one(execute(conn, 'SELECT id FROM grades WHERE submission_id=?', [existing['id']]))
            if existing_grade:
                raise HTTPException(status_code=409, detail='Graded submission cannot be changed')
            final_file_url = file_url or existing['file_url']
            final_file_name = file_name or existing.get('file_name')
            execute(conn, 'UPDATE submissions SET content=?, file_url=?, file_name=?, submitted_at=CURRENT_TIMESTAMP WHERE assignment_id=? AND student_id=?', [content, final_file_url, final_file_name, assignment_id, user['id']])
        else:
            execute(conn, 'INSERT INTO submissions(assignment_id, student_id, content, file_url, file_name) VALUES(?, ?, ?, ?, ?)', [assignment_id, user['id'], content, file_url, file_name])
        return one(execute(conn, 'SELECT * FROM submissions WHERE assignment_id=? AND student_id=?', [assignment_id, user['id']]))

@app.delete('/api/assignments/{assignment_id}/submission/me')
def delete_my_submission(assignment_id: int, user=Depends(require_roles('student'))):
    with connect() as conn:
        submission = one(execute(conn, '''
            SELECT s.*
            FROM submissions s
            JOIN assignments a ON a.id = s.assignment_id
            JOIN modules m ON m.id = a.module_id
            JOIN enrollments e ON e.course_id = m.course_id AND e.student_id = s.student_id
            WHERE s.assignment_id = ? AND s.student_id = ?
        ''', [assignment_id, user['id']]))
        if not submission:
            raise HTTPException(status_code=404, detail='Submission not found')
        existing_grade = one(execute(conn, 'SELECT id FROM grades WHERE submission_id=?', [submission['id']]))
        if existing_grade:
            raise HTTPException(status_code=409, detail='Graded submission cannot be deleted')
        execute(conn, 'DELETE FROM submissions WHERE id=?', [submission['id']])
        return {'status': 'deleted'}

@app.delete('/api/submissions/{submission_id}')
def delete_submission(submission_id: int, user=Depends(require_roles('teacher', 'admin'))):
    with connect() as conn:
        submission = one(execute(conn, '''
            SELECT s.*, c.teacher_id
            FROM submissions s
            JOIN assignments a ON a.id = s.assignment_id
            JOIN modules m ON m.id = a.module_id
            JOIN courses c ON c.id = m.course_id
            WHERE s.id = ?
        ''', [submission_id]))
        if not submission:
            raise HTTPException(status_code=404, detail='Submission not found')
        if user['role'] == 'teacher' and submission['teacher_id'] != user['id']:
            raise HTTPException(status_code=403, detail='Not your submission')
        existing_grade = one(execute(conn, 'SELECT id FROM grades WHERE submission_id=?', [submission_id]))
        if existing_grade:
            raise HTTPException(status_code=409, detail='Graded submission cannot be deleted')
        execute(conn, 'DELETE FROM submissions WHERE id=?', [submission_id])
        return {'status': 'deleted'}

@app.delete('/api/assignments/{assignment_id}')
def delete_assignment(assignment_id: int, user=Depends(require_roles('teacher', 'admin'))):
    with connect() as conn:
        assignment = one(execute(conn, '''
            SELECT a.*, c.teacher_id
            FROM assignments a
            JOIN modules m ON m.id = a.module_id
            JOIN courses c ON c.id = m.course_id
            WHERE a.id = ?
        ''', [assignment_id]))
        if not assignment:
            raise HTTPException(status_code=404, detail='Assignment not found')
        if user['role'] == 'teacher' and assignment['teacher_id'] != user['id']:
            raise HTTPException(status_code=403, detail='Not your assignment')
        execute(conn, 'DELETE FROM grades WHERE submission_id IN (SELECT id FROM submissions WHERE assignment_id=?)', [assignment_id])
        execute(conn, 'DELETE FROM submissions WHERE assignment_id=?', [assignment_id])
        execute(conn, 'DELETE FROM assignments WHERE id=?', [assignment_id])
        return {'status': 'deleted'}

@app.get('/api/assignments/{assignment_id}/submissions')
def submissions(assignment_id: int, user=Depends(require_roles('teacher', 'admin'))):
    with connect() as conn:
        assignment = one(execute(conn, '''
            SELECT a.*, c.teacher_id
            FROM assignments a
            JOIN modules m ON m.id = a.module_id
            JOIN courses c ON c.id = m.course_id
            WHERE a.id = ?
        ''', [assignment_id]))
        if not assignment:
            raise HTTPException(status_code=404, detail='Assignment not found')
        if user['role'] == 'teacher' and assignment['teacher_id'] != user['id']:
            raise HTTPException(status_code=403, detail='Not your assignment')
        return rows(execute(conn, '''
            SELECT s.*, u.full_name, u.email, g.id AS grade_id, g.value AS grade_value, g.comment AS grade_comment, g.created_at AS graded_at
            FROM submissions s
            JOIN users u ON u.id = s.student_id
            LEFT JOIN grades g ON g.submission_id = s.id
            WHERE s.assignment_id = ?
            ORDER BY CASE WHEN g.id IS NULL THEN 0 ELSE 1 END, s.submitted_at DESC
        ''', [assignment_id]))

@app.post('/api/submissions/{submission_id}/grade')
def grade_submission(submission_id: int, data: GradeIn, user=Depends(require_roles('teacher', 'admin'))):
    with connect() as conn:
        sub = one(execute(conn, '''
            SELECT s.*, m.course_id, c.teacher_id
            FROM submissions s
            JOIN assignments a ON a.id = s.assignment_id
            JOIN modules m ON m.id = a.module_id
            JOIN courses c ON c.id = m.course_id
            WHERE s.id=?
        ''', [submission_id]))
        if not sub:
            raise HTTPException(status_code=404, detail='Submission not found')
        if user['role'] == 'teacher' and sub['teacher_id'] != user['id']:
            raise HTTPException(status_code=403, detail='Not your submission')
        existing_grade = one(execute(conn, 'SELECT id FROM grades WHERE submission_id=?', [submission_id]))
        if existing_grade:
            raise HTTPException(status_code=409, detail='This submission is already graded')
        execute(conn, 'INSERT INTO grades(submission_id, student_id, course_id, value, comment) VALUES(?, ?, ?, ?, ?)', [submission_id, sub['student_id'], sub['course_id'], data.value, data.comment])
        return one(execute(conn, 'SELECT * FROM grades WHERE submission_id=?', [submission_id]))

@app.get('/api/grades/me')
def my_grades(user=Depends(require_roles('student'))):
    with connect() as conn:
        return rows(execute(conn, 'SELECT g.*, c.title AS course_title FROM grades g JOIN courses c ON c.id=g.course_id WHERE g.student_id=? ORDER BY g.created_at DESC', [user['id']]))

@app.get('/api/assignments/me')
def my_assignments(user=Depends(require_roles('student'))):
    with connect() as conn:
        return rows(execute(conn, '''
            SELECT a.*, c.id AS course_id, c.title AS course_title, m.title AS module_title,
                   s.id AS submission_id, s.content AS submission_content, s.file_url AS submission_file_url,
                   s.file_name AS submission_file_name, s.submitted_at
            FROM assignments a
            JOIN modules m ON m.id = a.module_id
            JOIN courses c ON c.id = m.course_id
            JOIN enrollments e ON e.course_id = c.id
            LEFT JOIN submissions s ON s.assignment_id = a.id AND s.student_id = ?
            WHERE e.student_id = ?
            ORDER BY a.deadline ASC
        ''', [user['id'], user['id']]))
