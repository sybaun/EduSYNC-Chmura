from fastapi import Depends, FastAPI, HTTPException, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from common.core import UPLOAD_DIR, add_cors, current_user, require_roles, save_upload, startup_database
from common.database import connect, execute, is_postgres, one, rows
from common.schemas import CourseIn, ModuleIn

app = FastAPI(title='EduSync Course Service', version='micro-v1')
app.mount('/uploads', StaticFiles(directory=str(UPLOAD_DIR)), name='uploads')
add_cors(app)

@app.on_event('startup')
def startup():
    startup_database()

@app.get('/health')
def health():
    return {'status': 'ok', 'service': 'course-service'}

@app.get('/api/courses')
def list_courses(user=Depends(current_user)):
    with connect() as conn:
        if user['role'] == 'student':
            return rows(execute(conn, 'SELECT c.* FROM courses c JOIN enrollments e ON e.course_id=c.id WHERE e.student_id=? ORDER BY c.id', [user['id']]))
        if user['role'] == 'teacher':
            return rows(execute(conn, 'SELECT * FROM courses WHERE teacher_id=? ORDER BY id', [user['id']]))
        return rows(execute(conn, 'SELECT * FROM courses ORDER BY id'))

@app.post('/api/courses')
def create_course(data: CourseIn, user=Depends(require_roles('teacher', 'admin'))):
    teacher_id = user['id']
    with connect() as conn:
        if is_postgres():
            cur = execute(conn, 'INSERT INTO courses(title, description, teacher_id) VALUES(?,?,?) RETURNING id', [data.title, data.description, teacher_id])
            course_id = cur.fetchone()['id']
        else:
            cur = execute(conn, 'INSERT INTO courses(title, description, teacher_id) VALUES(?,?,?)', [data.title, data.description, teacher_id])
            course_id = cur.lastrowid
        execute(conn, 'INSERT INTO modules(course_id, title, position) VALUES(?,?,?)', [course_id, 'Moduł główny', 1])
        students = rows(execute(conn, "SELECT id FROM users WHERE role='student' AND is_active=1"))
        for student in students:
            if is_postgres():
                execute(conn, 'INSERT INTO enrollments(student_id, course_id) VALUES(?, ?) ON CONFLICT(student_id, course_id) DO NOTHING', [student['id'], course_id])
            else:
                execute(conn, 'INSERT OR IGNORE INTO enrollments(student_id, course_id) VALUES(?, ?)', [student['id'], course_id])
        return one(execute(conn, 'SELECT * FROM courses WHERE id=?', [course_id]))

@app.get('/api/courses/{course_id}')
def course_details(course_id: int, user=Depends(current_user)):
    with connect() as conn:
        course = one(execute(conn, 'SELECT * FROM courses WHERE id=?', [course_id]))
        if not course:
            raise HTTPException(status_code=404, detail='Course not found')
        if user['role'] == 'student':
            enrolled = one(execute(conn, 'SELECT 1 FROM enrollments WHERE course_id=? AND student_id=?', [course_id, user['id']]))
            if not enrolled:
                raise HTTPException(status_code=403, detail='Not enrolled')
        elif user['role'] == 'teacher' and course['teacher_id'] != user['id']:
            raise HTTPException(status_code=403, detail='Not your course')
        course['modules'] = rows(execute(conn, 'SELECT * FROM modules WHERE course_id=? ORDER BY position,id', [course_id]))
        for m in course['modules']:
            m['materials'] = rows(execute(conn, 'SELECT * FROM materials WHERE module_id=?', [m['id']]))
            if user['role'] == 'student':
                m['assignments'] = rows(execute(conn, '''
                    SELECT a.*, s.id AS submission_id, s.content AS submission_content,
                           s.file_url AS submission_file_url, s.file_name AS submission_file_name,
                           s.submitted_at AS submitted_at, g.id AS submission_grade_id,
                           g.value AS submission_grade_value, g.comment AS submission_grade_comment
                    FROM assignments a
                    LEFT JOIN submissions s ON s.assignment_id = a.id AND s.student_id = ?
                    LEFT JOIN grades g ON g.submission_id = s.id
                    WHERE a.module_id = ?
                    ORDER BY a.id
                ''', [user['id'], m['id']]))
            else:
                m['assignments'] = rows(execute(conn, '''
                    SELECT a.*,
                           COALESCE((SELECT COUNT(*) FROM submissions s WHERE s.assignment_id=a.id), 0) AS submissions_count,
                           COALESCE((SELECT COUNT(*) FROM submissions s LEFT JOIN grades g ON g.submission_id=s.id WHERE s.assignment_id=a.id AND g.id IS NULL), 0) AS ungraded_count
                    FROM assignments a
                    WHERE a.module_id=?
                    ORDER BY a.id
                ''', [m['id']]))
        return course

@app.post('/api/courses/{course_id}/enroll/{student_id}')
def enroll(course_id: int, student_id: int, user=Depends(require_roles('teacher', 'admin'))):
    with connect() as conn:
        if is_postgres():
            execute(conn, 'INSERT INTO enrollments(student_id, course_id) VALUES(?,?) ON CONFLICT(student_id, course_id) DO NOTHING', [student_id, course_id])
        else:
            execute(conn, 'INSERT OR IGNORE INTO enrollments(student_id, course_id) VALUES(?,?)', [student_id, course_id])
    return {'status': 'enrolled'}

@app.post('/api/courses/{course_id}/modules')
def add_module(course_id: int, data: ModuleIn, user=Depends(require_roles('teacher', 'admin'))):
    with connect() as conn:
        course = one(execute(conn, 'SELECT * FROM courses WHERE id=?', [course_id]))
        if not course:
            raise HTTPException(status_code=404, detail='Course not found')
        if user['role'] == 'teacher' and course['teacher_id'] != user['id']:
            raise HTTPException(status_code=403, detail='Not your course')
        if is_postgres():
            cur = execute(conn, 'INSERT INTO modules(course_id,title,position) VALUES(?,?,?) RETURNING id', [course_id, data.title, data.position])
            mid = cur.fetchone()['id']
        else:
            cur = execute(conn, 'INSERT INTO modules(course_id,title,position) VALUES(?,?,?)', [course_id, data.title, data.position])
            mid = cur.lastrowid
        return one(execute(conn, 'SELECT * FROM modules WHERE id=?', [mid]))

@app.post('/api/modules/{module_id}/materials')
def add_material(module_id: int, title: str = Form(...), material_type: str = Form('link'), url: str = Form(''), file: UploadFile | None = File(None), user=Depends(require_roles('teacher', 'admin'))):
    with connect() as conn:
        module = one(execute(conn, '''SELECT m.*, c.teacher_id FROM modules m JOIN courses c ON c.id = m.course_id WHERE m.id = ?''', [module_id]))
        if not module:
            raise HTTPException(status_code=404, detail='Module not found')
        if user['role'] == 'teacher' and module['teacher_id'] != user['id']:
            raise HTTPException(status_code=403, detail='Not your course')
        file_url, file_name = save_upload(file)
        final_url = file_url or url.strip()
        final_type = 'file' if file_url else (material_type or 'link')
        if not final_url:
            raise HTTPException(status_code=400, detail='Material file or URL is required')
        final_title = title.strip() or (file_name or 'Materiał')
        if is_postgres():
            cur = execute(conn, 'INSERT INTO materials(module_id, title, material_type, url) VALUES(?, ?, ?, ?) RETURNING id', [module_id, final_title, final_type, final_url])
            mid = cur.fetchone()['id']
        else:
            cur = execute(conn, 'INSERT INTO materials(module_id,title,material_type,url) VALUES(?,?,?,?)', [module_id, final_title, final_type, final_url])
            mid = cur.lastrowid
        return one(execute(conn, 'SELECT * FROM materials WHERE id=?', [mid]))
