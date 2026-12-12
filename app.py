import csv
import io
import os
import sqlite3
from functools import wraps
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, session, flash, Response
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-before-deployment")
DATABASE = os.environ.get("DATABASE_PATH", os.path.join(os.path.dirname(__file__), "students.db"))

def db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        );
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT UNIQUE NOT NULL,
            department_id INTEGER,
            FOREIGN KEY(department_id) REFERENCES departments(id) ON DELETE SET NULL
        );
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_no TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            course_id INTEGER,
            semester INTEGER DEFAULT 1,
            department_id INTEGER,
            FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE SET NULL,
            FOREIGN KEY(department_id) REFERENCES departments(id) ON DELETE SET NULL
        );
        CREATE TABLE IF NOT EXISTS marks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            max_marks REAL NOT NULL DEFAULT 100,
            obtained REAL NOT NULL,
            exam_term TEXT DEFAULT 'Semester',
            FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            attendance_date TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('Present','Absent')),
            FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        """)
        if not con.execute("SELECT id FROM admins LIMIT 1").fetchone():
            username = os.environ.get("ADMIN_USERNAME", "admin")
            password = os.environ.get("ADMIN_PASSWORD", "admin123")
            con.execute("INSERT INTO admins(username,password_hash) VALUES (?,?)",
                        (username, generate_password_hash(password)))
        if not con.execute("SELECT id FROM departments LIMIT 1").fetchone():
            con.execute("INSERT INTO departments(name) VALUES ('Computer Applications'),('Commerce'),('Science')")
        if not con.execute("SELECT id FROM courses LIMIT 1").fetchone():
            con.execute("""INSERT INTO courses(name,code,department_id)
                SELECT 'Master of Computer Applications','MCA',id FROM departments WHERE name='Computer Applications'""")
            con.execute("""INSERT INTO courses(name,code,department_id)
                SELECT 'Bachelor of Commerce','BCom',id FROM departments WHERE name='Commerce'""")

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

@app.route("/")
def index():
    return redirect(url_for("dashboard") if session.get("admin_id") else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        with db() as con:
            admin = con.execute("SELECT * FROM admins WHERE username=?", (request.form.get("username","").strip(),)).fetchone()
        if admin and check_password_hash(admin["password_hash"], request.form.get("password","")):
            session.clear()
            session["admin_id"] = admin["id"]
            session["username"] = admin["username"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")

@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")
        with db() as con:
            admin = con.execute("SELECT * FROM admins WHERE id=?", (session["admin_id"],)).fetchone()
            if not admin or not check_password_hash(admin["password_hash"], current_password):
                flash("Current password is incorrect.", "error")
            elif len(new_password) < 8:
                flash("New password must be at least 8 characters long.", "error")
            elif new_password != confirm_password:
                flash("New password and confirmation do not match.", "error")
            elif check_password_hash(admin["password_hash"], new_password):
                flash("Choose a password different from your current password.", "error")
            else:
                con.execute("UPDATE admins SET password_hash=? WHERE id=?",
                            (generate_password_hash(new_password), session["admin_id"]))
                flash("Password changed successfully. Use your new password next time you log in.", "success")
                return redirect(url_for("dashboard"))
    return render_template("change_password.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as con:
        stats = {
            "students": con.execute("SELECT COUNT(*) FROM students").fetchone()[0],
            "courses": con.execute("SELECT COUNT(*) FROM courses").fetchone()[0],
            "departments": con.execute("SELECT COUNT(*) FROM departments").fetchone()[0],
            "attendance": con.execute("""SELECT ROUND(100.0*SUM(status='Present')/NULLIF(COUNT(*),0),1)
                                         FROM attendance""").fetchone()[0] or 0,
        }
        recent = con.execute("""SELECT s.roll_no,s.name,COALESCE(c.name,'—') course
                                FROM students s LEFT JOIN courses c ON c.id=s.course_id
                                ORDER BY s.id DESC LIMIT 6""").fetchall()
        performance = con.execute("""SELECT s.id,s.roll_no,s.name,
          ROUND(100.0*SUM(m.obtained)/NULLIF(SUM(m.max_marks),0),1) percentage
          FROM students s LEFT JOIN marks m ON m.student_id=s.id
          GROUP BY s.id ORDER BY percentage DESC LIMIT 5""").fetchall()
    return render_template("dashboard.html", stats=stats, recent=recent, performance=performance)

@app.route("/students")
@login_required
def students():
    q = request.args.get("q","").strip()
    with db() as con:
        rows = con.execute("""SELECT s.*,c.name course,d.name department
            FROM students s LEFT JOIN courses c ON c.id=s.course_id
            LEFT JOIN departments d ON d.id=s.department_id
            WHERE s.name LIKE ? OR s.roll_no LIKE ? ORDER BY s.id DESC""",
            (f"%{q}%",f"%{q}%")).fetchall()
    return render_template("students.html", students=rows, q=q)

@app.route("/students/add", methods=["GET","POST"])
@app.route("/students/<int:sid>/edit", methods=["GET","POST"])
@login_required
def student_form(sid=None):
    with db() as con:
        student = con.execute("SELECT * FROM students WHERE id=?", (sid,)).fetchone() if sid else None
        courses = con.execute("SELECT * FROM courses ORDER BY name").fetchall()
        departments = con.execute("SELECT * FROM departments ORDER BY name").fetchall()
        if request.method == "POST":
            data = (request.form.get("roll_no","").strip(), request.form.get("name","").strip(),
                    request.form.get("email","").strip(), request.form.get("phone","").strip(),
                    request.form.get("course_id") or None, request.form.get("semester") or 1,
                    request.form.get("department_id") or None)
            try:
                if sid:
                    con.execute("""UPDATE students SET roll_no=?,name=?,email=?,phone=?,course_id=?,semester=?,department_id=? WHERE id=?""", data+(sid,))
                else:
                    con.execute("""INSERT INTO students(roll_no,name,email,phone,course_id,semester,department_id)
                                   VALUES (?,?,?,?,?,?,?)""", data)
                flash("Student record saved.", "success")
                return redirect(url_for("students"))
            except sqlite3.IntegrityError:
                flash("Roll number already exists. Please use a unique roll number.", "error")
    return render_template("student_form.html", student=student, courses=courses, departments=departments)

@app.route("/students/<int:sid>/delete", methods=["POST"])
@login_required
def student_delete(sid):
    with db() as con:
        con.execute("DELETE FROM students WHERE id=?", (sid,))
    flash("Student deleted.", "success")
    return redirect(url_for("students"))

@app.route("/courses", methods=["GET","POST"])
@login_required
def courses():
    with db() as con:
        if request.method == "POST":
            try:
                con.execute("INSERT INTO courses(name,code,department_id) VALUES (?,?,?)",
                            (request.form["name"].strip(),request.form["code"].strip().upper(),request.form.get("department_id") or None))
                flash("Course added.", "success")
            except sqlite3.IntegrityError:
                flash("Course code must be unique.", "error")
            return redirect(url_for("courses"))
        rows = con.execute("""SELECT c.*,d.name department FROM courses c
                              LEFT JOIN departments d ON d.id=c.department_id ORDER BY c.name""").fetchall()
        departments = con.execute("SELECT * FROM departments ORDER BY name").fetchall()
    return render_template("courses.html", courses=rows, departments=departments)

@app.route("/departments", methods=["GET","POST"])
@login_required
def departments():
    with db() as con:
        if request.method == "POST":
            try:
                con.execute("INSERT INTO departments(name) VALUES (?)",(request.form["name"].strip(),))
                flash("Department added.", "success")
            except sqlite3.IntegrityError:
                flash("Department already exists.", "error")
            return redirect(url_for("departments"))
        rows = con.execute("SELECT * FROM departments ORDER BY name").fetchall()
    return render_template("departments.html", departments=rows)

@app.route("/marks", methods=["GET","POST"])
@login_required
def marks():
    with db() as con:
        if request.method == "POST":
            con.execute("""INSERT INTO marks(student_id,subject,max_marks,obtained,exam_term)
                VALUES (?,?,?,?,?)""",(request.form["student_id"],request.form["subject"].strip(),
                request.form.get("max_marks") or 100,request.form["obtained"],request.form.get("exam_term","Semester")))
            flash("Marks saved.", "success")
            return redirect(url_for("marks"))
        rows = con.execute("""SELECT m.*,s.name student,s.roll_no FROM marks m
                              JOIN students s ON s.id=m.student_id ORDER BY m.id DESC""").fetchall()
        students_list = con.execute("SELECT id,name,roll_no FROM students ORDER BY name").fetchall()
    return render_template("marks.html", marks=rows, students=students_list)

@app.route("/attendance", methods=["GET","POST"])
@login_required
def attendance():
    with db() as con:
        if request.method == "POST":
            con.execute("""INSERT INTO attendance(student_id,attendance_date,status) VALUES (?,?,?)""",
                (request.form["student_id"],request.form.get("attendance_date") or date.today().isoformat(),request.form["status"]))
            flash("Attendance recorded.", "success")
            return redirect(url_for("attendance"))
        rows = con.execute("""SELECT a.*,s.name student,s.roll_no FROM attendance a
                              JOIN students s ON s.id=a.student_id ORDER BY a.attendance_date DESC,a.id DESC LIMIT 100""").fetchall()
        students_list = con.execute("SELECT id,name,roll_no FROM students ORDER BY name").fetchall()
    return render_template("attendance.html", records=rows, students=students_list)

@app.route("/analytics")
@login_required
def analytics():
    with db() as con:
        ranking = con.execute("""SELECT s.roll_no,s.name,COALESCE(c.name,'—') course,
          ROUND(100.0*SUM(m.obtained)/NULLIF(SUM(m.max_marks),0),2) percentage
          FROM students s LEFT JOIN marks m ON m.student_id=s.id
          LEFT JOIN courses c ON c.id=s.course_id GROUP BY s.id
          HAVING SUM(m.max_marks)>0 ORDER BY percentage DESC""").fetchall()
        attendance_summary = con.execute("""SELECT s.roll_no,s.name,
          SUM(a.status='Present') present,COUNT(a.id) total,
          ROUND(100.0*SUM(a.status='Present')/NULLIF(COUNT(a.id),0),1) percentage
          FROM students s LEFT JOIN attendance a ON a.student_id=s.id
          GROUP BY s.id ORDER BY s.name""").fetchall()
    return render_template("analytics.html", ranking=ranking, attendance=attendance_summary)

@app.route("/export/students.csv")
@login_required
def export_csv():
    with db() as con:
        rows = con.execute("""SELECT s.roll_no,s.name,s.email,s.phone,s.semester,
            COALESCE(c.name,''),COALESCE(d.name,'') FROM students s
            LEFT JOIN courses c ON c.id=s.course_id LEFT JOIN departments d ON d.id=s.department_id
            ORDER BY s.roll_no""").fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Roll No","Student Name","Email","Phone","Semester","Course","Department"])
    writer.writerows([tuple(r) for r in rows])
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition":"attachment; filename=student-report.csv"})

@app.route("/report")
@login_required
def report():
    with db() as con:
        students_count = con.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        marks_count = con.execute("SELECT COUNT(*) FROM marks").fetchone()[0]
        attendance_count = con.execute("SELECT COUNT(*) FROM attendance").fetchone()[0]
        top = con.execute("""SELECT s.name,s.roll_no,
          ROUND(100.0*SUM(m.obtained)/NULLIF(SUM(m.max_marks),0),2) percentage
          FROM students s JOIN marks m ON m.student_id=s.id GROUP BY s.id
          ORDER BY percentage DESC LIMIT 1""").fetchone()
    return render_template("report.html", students_count=students_count, marks_count=marks_count,
                           attendance_count=attendance_count, top=top)

@app.context_processor
def inject_globals():
    return {"current_year": date.today().year}

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
