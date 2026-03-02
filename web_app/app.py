# app.py
from flask import Flask, request, redirect, url_for, render_template, flash
import sqlite3
import heapq
from datetime import datetime, date
import json

app = Flask(__name__)
app.secret_key = "dev-secret"
DB_PATH = "tasks.db"


# -------------------------
# DB helpers
# -------------------------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()

    # Tasks
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            urgency INTEGER NOT NULL CHECK(urgency BETWEEN 1 AND 5),
            deadline TEXT NOT NULL,          -- YYYY-MM-DD
            created_at TEXT NOT NULL,        -- ISO datetime
            completed INTEGER NOT NULL DEFAULT 0
        )
    """)

    # Events (for calendar)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            date TEXT NOT NULL,              -- YYYY-MM-DD
            time TEXT,                       -- HH:MM optional
            notes TEXT NOT NULL DEFAULT "",
            created_at TEXT NOT NULL
        )
    """)

    # Notes (single-row store)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            content TEXT NOT NULL
        )
    """)
    # Ensure row exists
    cur.execute("INSERT OR IGNORE INTO notes (id, content) VALUES (1, '')")

    conn.commit()
    conn.close()


# -------------------------
# Priority queue ranking
# -------------------------
def parse_iso_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def compute_priority_score(task_row):
    """
    Higher score = higher priority.
    urgency dominates; closer deadline increases score.
    """
    urgency = int(task_row["urgency"])
    deadline = parse_iso_date(task_row["deadline"])

    today = date.today()
    days_left = (deadline - today).days

    deadline_bonus = clamp(14 - days_left, 0, 14)  # overdue/today => 14, far => 0
    score = urgency * 100 + deadline_bonus * 10
    return score

def task_priority_key(task_row):
    score = compute_priority_score(task_row)
    deadline = parse_iso_date(task_row["deadline"])
    created_at = datetime.fromisoformat(task_row["created_at"])
    return (-score, deadline.toordinal(), created_at.timestamp(), int(task_row["id"]))

def rank_tasks_with_priority_queue(task_rows):
    heap = []
    for t in task_rows:
        heapq.heappush(heap, (task_priority_key(t), t))
    ranked = []
    while heap:
        ranked.append(heapq.heappop(heap)[1])
    return ranked


# -------------------------
# Routes
# -------------------------
@app.route("/", methods=["GET"])
def index():
    conn = get_db()
    cur = conn.cursor()

    # Tasks
    cur.execute("""
        SELECT id, title, urgency, deadline, created_at, completed
        FROM tasks
        WHERE completed = 0
    """)
    task_rows = cur.fetchall()
    ranked_rows = rank_tasks_with_priority_queue(task_rows)

    tasks = []
    today = date.today()
    overdue = 0
    due_soon = 0

    for r in ranked_rows:
        d = parse_iso_date(r["deadline"])
        if d < today:
            overdue += 1
        elif (d - today).days <= 3:
            due_soon += 1

        tasks.append({
            "id": r["id"],
            "title": r["title"],
            "urgency": r["urgency"],
            "deadline": r["deadline"],
            "created_at": r["created_at"],
            "score": compute_priority_score(r)
        })

    # Events for calendar
    cur.execute("""
        SELECT id, title, date, time, notes
        FROM events
        ORDER BY date ASC, COALESCE(time,'') ASC, id ASC
    """)
    events = [dict(row) for row in cur.fetchall()]

    # Notes
    cur.execute("SELECT content FROM notes WHERE id = 1")
    notes_content = cur.fetchone()["content"]

    conn.close()

    # Pass events as JSON for JS calendar rendering
    events_json = json.dumps(events)

        # Build a compact task payload for calendar (include incomplete tasks only)
    cal_tasks = []
    for t in tasks:
        cal_tasks.append({
            "id": t["id"],
            "title": t["title"],
            "deadline": t["deadline"],
            "urgency": t["urgency"],
            "score": t["score"]
        })

    tasks_json = json.dumps(cal_tasks)


    return render_template(
        "index.html",
        tasks=tasks,
        total=len(tasks),
        overdue=overdue,
        due_soon=due_soon,
        events_json=events_json,
        tasks_json=tasks_json,       
        notes_content=notes_content
    )


@app.route("/add", methods=["POST"])
def add_task():
    title = (request.form.get("title") or "").strip()
    urgency = request.form.get("urgency")
    deadline = request.form.get("deadline")

    if not title:
        flash("Task title is required.")
        return redirect(url_for("index"))

    try:
        urgency_i = int(urgency)
        if urgency_i < 1 or urgency_i > 5:
            raise ValueError
    except:
        flash("Urgency must be 1–5.")
        return redirect(url_for("index"))

    try:
        _ = parse_iso_date(deadline)
    except:
        flash("Deadline must be YYYY-MM-DD.")
        return redirect(url_for("index"))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO tasks (title, urgency, deadline, created_at, completed)
        VALUES (?, ?, ?, ?, 0)
    """, (title, urgency_i, deadline, datetime.now().isoformat(timespec="seconds")))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

@app.route("/complete/<int:task_id>", methods=["POST"])
def complete_task(task_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE tasks SET completed = 1 WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

@app.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

@app.route("/add_event", methods=["POST"])
def add_event():
    title = (request.form.get("event_title") or "").strip()
    d = request.form.get("event_date")
    t = (request.form.get("event_time") or "").strip()
    notes = (request.form.get("event_notes") or "").strip()

    if not title:
        flash("Event title is required.")
        return redirect(url_for("index"))

    try:
        _ = parse_iso_date(d)
    except:
        flash("Event date must be YYYY-MM-DD.")
        return redirect(url_for("index"))

    # time optional; if provided, validate HH:MM basic
    if t:
        try:
            datetime.strptime(t, "%H:%M")
        except:
            flash("Event time must be HH:MM (24h) or blank.")
            return redirect(url_for("index"))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO events (title, date, time, notes, created_at)
        VALUES (?, ?, NULLIF(?, ''), ?, ?)
    """, (title, d, t, notes, datetime.now().isoformat(timespec="seconds")))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

@app.route("/delete_event/<int:event_id>", methods=["POST"])
def delete_event(event_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM events WHERE id = ?", (event_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

@app.route("/save_notes", methods=["POST"])
def save_notes():
    content = request.form.get("notes_content") or ""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE notes SET content = ? WHERE id = 1", (content,))
    conn.commit()
    conn.close()
    flash("Notes saved.")
    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
