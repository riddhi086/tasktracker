# TaskTracker API (No Database)

A fast, zero-database Task Tracker REST API built with FastAPI and an O(1) in-memory store.

## Run

```powershell
uvicorn main:app --reload
```

Interactive Swagger docs: `http://127.0.0.1:8000/docs`

## Endpoints

- `GET /health` — Health check
- `POST /tasks` — Create a task
- `GET /tasks` — List tasks (filters: `status`, `priority`, `tag`, `q`, `offset`, `limit`)
- `GET /tasks/stats` — Counts by status and priority
- `GET /tasks/{task_id}` — Get a task by ID
- `PATCH /tasks/{task_id}` — Partially update a task
- `PUT /tasks/{task_id}` — Replace a task
- `DELETE /tasks/{task_id}` — Delete a task
- `DELETE /tasks` — Clear all tasks

## Test

```powershell
python -m unittest test_main.py -v
```
