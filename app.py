import re
import secrets
from datetime import date, datetime
from functools import wraps

from flask import (Flask, abort, flash, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
import db as database
from db import init_db, run

app = Flask(__name__)
app.config.from_object(Config)

PRIORITIES = ["low", "medium", "high"]
STATUSES = ["todo", "in_progress", "done"]
STATUS_LABELS = {"todo": "To do", "in_progress": "In progress", "done": "Done"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------- helpers ----------
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.context_processor
def inject():
    return dict(csrf_token=csrf_token, user_name=session.get("user_name"), labels=STATUS_LABELS, db_type=database.DB_TYPE)


@app.before_request
def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        if not sent or not secrets.compare_digest(sent, session.get("csrf", "")):
            abort(400, "Invalid form token. Refresh the page and try again.")


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapper


def clean_task_form(form):
    title = form.get("title", "").strip()
    desc = form.get("description", "").strip()
    priority = form.get("priority", "medium")
    due = form.get("due_date", "").strip()
    error = None
    if not 1 <= len(title) <= 150:
        error = "Title is required (up to 150 characters)."
    elif len(desc) > 1000:
        error = "Description can be up to 1000 characters."
    elif priority not in PRIORITIES:
        error = "Choose a valid priority."
    elif due:
        try:
            datetime.strptime(due, "%Y-%m-%d")
        except ValueError:
            error = "Enter a valid due date."
    return dict(title=title, description=desc, priority=priority, due_date=due or None), error


def get_own_task(task_id):
    """Authorization: a task is only returned if it belongs to the logged-in user."""
    task = run("SELECT * FROM tasks WHERE id=%s AND user_id=%s", (task_id, session["user_id"]), fetch="one")
    if not task:
        abort(404)
    return task


# ---------- auth ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not 2 <= len(name) <= 100:
            flash("Enter your name (2-100 characters).", "error")
        elif not EMAIL_RE.match(email) or len(email) > 150:
            flash("Enter a valid email address.", "error")
        elif len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
        elif run("SELECT id FROM users WHERE email=%s", (email,), fetch="one"):
            flash("This email is already registered. Log in instead.", "error")
        else:
            run("INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
                (name, email, generate_password_hash(password)), commit=True)
            flash("Account created. Log in to start.", "ok")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = run("SELECT * FROM users WHERE email=%s", (email,), fetch="one")
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"], session["user_name"] = user["id"], user["name"]
            return redirect(url_for("dashboard"))
        flash("Wrong email or password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- tasks ----------
def build_view():
    uid = session["user_id"]
    status = request.args.get("status", "")
    priority = request.args.get("priority", "")
    q = request.args.get("q", "").strip()

    sql, params = "SELECT * FROM tasks WHERE user_id=%s", [uid]
    if status in STATUSES:
        sql += " AND status=%s"; params.append(status)
    if priority in PRIORITIES:
        sql += " AND priority=%s"; params.append(priority)
    if q:
        sql += " AND title LIKE %s"; params.append("%" + q + "%")
    sql += " ORDER BY (status='done'), id DESC"
    tasks = run(sql, params, fetch="all")

    counts = {s: 0 for s in STATUSES}
    for row in run("SELECT status, COUNT(*) AS c FROM tasks WHERE user_id=%s GROUP BY status", (uid,), fetch="all"):
        counts[row["status"]] = row["c"]
    today = date.today().isoformat()
    overdue = run("SELECT COUNT(*) AS c FROM tasks WHERE user_id=%s AND status<>'done' AND due_date<%s",
                  (uid, today), fetch="one")["c"]
    return dict(tasks=tasks, counts=counts, overdue=overdue, today=today,
                f=dict(status=status, priority=priority, q=q))


@app.route("/")
@login_required
def dashboard():
    return render_template("dashboard.html", **build_view())


@app.route("/live")
@login_required
def live():
    """Used by the browser to refresh stats and tasks every few seconds."""
    view = build_view()
    return jsonify(stats=render_template("_stats.html", **view), tasks=render_template("_list.html", **view))


@app.route("/tasks/add", methods=["POST"])
@login_required
def add_task():
    data, error = clean_task_form(request.form)
    if error:
        flash(error, "error")
    else:
        run("INSERT INTO tasks (user_id, title, description, priority, due_date) VALUES (%s,%s,%s,%s,%s)",
            (session["user_id"], data["title"], data["description"], data["priority"], data["due_date"]), commit=True)
        flash("Task added.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id):
    task = get_own_task(task_id)
    if request.method == "POST":
        data, error = clean_task_form(request.form)
        status = request.form.get("status", task["status"])
        if error or status not in STATUSES:
            flash(error or "Choose a valid status.", "error")
        else:
            run("UPDATE tasks SET title=%s, description=%s, priority=%s, due_date=%s, status=%s WHERE id=%s AND user_id=%s",
                (data["title"], data["description"], data["priority"], data["due_date"], status, task_id, session["user_id"]),
                commit=True)
            flash("Task updated.", "ok")
            return redirect(url_for("dashboard"))
    return render_template("edit.html", task=task, statuses=STATUSES, priorities=PRIORITIES)


@app.route("/tasks/<int:task_id>/status", methods=["POST"])
@login_required
def set_status(task_id):
    get_own_task(task_id)
    status = request.form.get("status")
    if status in STATUSES:
        run("UPDATE tasks SET status=%s WHERE id=%s AND user_id=%s", (status, task_id, session["user_id"]), commit=True)
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    get_own_task(task_id)
    run("DELETE FROM tasks WHERE id=%s AND user_id=%s", (task_id, session["user_id"]), commit=True)
    flash("Task deleted.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/api/tasks")
@login_required
def api_tasks():
    rows = run("SELECT id, title, description, priority, status, due_date FROM tasks WHERE user_id=%s ORDER BY id DESC",
               (session["user_id"],), fetch="all")
    return jsonify(rows)


try:
    init_db()
except Exception as exc:
    print("WARNING: could not initialise database:", exc)

if __name__ == "__main__":
    app.run(debug=True)
