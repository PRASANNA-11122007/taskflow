# TaskFlow - Task Management Application (Flask + MySQL)

Features: register/login (hashed passwords), each user sees only their own tasks,
create/edit/delete tasks, status (To do / In progress / Done), priority, due date,
overdue count, search and filters, JSON API at /api/tasks, responsive layout, CSRF protection.

## Run locally (Windows, WAMP)
1. Start WAMP (green icon).
2. Open this folder in VS Code terminal:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   ```
3. Open http://127.0.0.1:5000 and register an account.
   Database `taskmanager_db` and its tables are created automatically.

Set `DB_TYPE=sqlite` in `.env` to run without MySQL (used for free hosting).

## Live updates
Stats and tasks refresh every 5 seconds (polling), so changes from another tab or device appear automatically.

## Database
The app tries MySQL first. If MySQL is not reachable (wrong password, WAMP off), it automatically uses SQLite and prints a message in the terminal.
