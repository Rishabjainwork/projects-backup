from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sqlite3

app = FastAPI()

# This is crucial: It allows your HTML file to request data from this Python server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, you'd lock this down
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Database
def get_db():
    conn = sqlite3.connect('gpa_web.db')
    conn.row_factory = sqlite3.Row
    return conn

def setup_db():
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            semester INTEGER,
            name TEXT,
            credits INTEGER,
            grade_index INTEGER
        )
    ''')
    conn.commit()
    conn.close()

setup_db()

# Pydantic Models for Data Validation
class CourseCreate(BaseModel):
    name: str
    credits: int
    semester: int

class GradeUpdate(BaseModel):
    grade_index: int

# --- API Endpoints ---

@app.get("/courses")
def get_all_courses():
    conn = get_db()
    courses = conn.execute("SELECT * FROM courses").fetchall()
    conn.close()
    return [dict(course) for course in courses]

@app.post("/courses")
def add_course(course: CourseCreate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO courses (semester, name, credits, grade_index) VALUES (?, ?, ?, ?)",
        (course.semester, course.name, course.credits, 6) # Default grade index 6 is 'S'
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return {"id": new_id, "message": "Course added"}

@app.put("/courses/{course_id}")
def update_grade(course_id: int, update: GradeUpdate):
    conn = get_db()
    conn.execute("UPDATE courses SET grade_index = ? WHERE id = ?", (update.grade_index, course_id))
    conn.commit()
    conn.close()
    return {"message": "Grade updated"}

@app.delete("/courses/{course_id}")
def delete_course(course_id: int):
    conn = get_db()
    conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))
    conn.commit()
    conn.close()
    return {"message": "Course deleted"}