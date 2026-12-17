import json
import unittest
from typing import Any, Optional
from urllib.parse import urlencode

from main import app, store


def _run_coro_sync(coro: Any) -> Any:
    """Step an async coroutine without creating an asyncio event loop socketpair."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def request(
    method: str,
    path: str,
    *,
    json_body: Any = None,
    params: Optional[dict[str, Any]] = None,
) -> tuple[int, Any]:
    raw_body = b""
    headers = []
    if json_body is not None:
        raw_body = json.dumps(json_body).encode("utf-8")
        headers.append((b"content-type", b"application/json"))

    query_string = urlencode(params).encode("utf-8") if params else b""
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": query_string,
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    body_sent = False

    async def receive() -> dict[str, Any]:
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {"type": "http.request", "body": raw_body, "more_body": False}
        return {"type": "http.disconnect"}

    status_code = 500
    response_chunks: list[bytes] = []

    async def send(message: dict[str, Any]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
        elif message["type"] == "http.response.body":
            response_chunks.append(message.get("body", b""))

    _run_coro_sync(app(scope, receive, send))
    raw_response = b"".join(response_chunks)
    parsed = json.loads(raw_response.decode("utf-8")) if raw_response else None
    return status_code, parsed


class TaskTrackerAPITest(unittest.TestCase):
    def setUp(self) -> None:
        store.clear()

    def test_health(self) -> None:
        code, body = request("GET", "/health")
        self.assertEqual(code, 200)
        self.assertEqual(body, {"status": "ok"})

    def test_create_and_get_task(self) -> None:
        payload = {
            "title": "Build API",
            "description": "Fast in-memory task tracker",
            "priority": "high",
            "tags": ["backend", "mvp"],
        }
        code, created = request("POST", "/tasks", json_body=payload)
        self.assertEqual(code, 201)
        self.assertEqual(created["id"], 1)
        self.assertEqual(created["title"], "Build API")
        self.assertEqual(created["status"], "todo")
        self.assertEqual(created["priority"], "high")

        get_code, fetched = request("GET", "/tasks/1")
        self.assertEqual(get_code, 200)
        self.assertEqual(fetched["title"], "Build API")

    def test_list_filters_and_pagination(self) -> None:
        request("POST", "/tasks", json_body={"title": "Write docs", "status": "todo", "priority": "low", "tags": ["docs"]})
        request("POST", "/tasks", json_body={"title": "Fix bug", "status": "in_progress", "priority": "high", "tags": ["bug"]})
        request("POST", "/tasks", json_body={"title": "Deploy app", "status": "done", "priority": "high", "tags": ["ops"]})

        self.assertEqual(len(request("GET", "/tasks")[1]), 3)
        self.assertEqual(len(request("GET", "/tasks", params={"status": "done"})[1]), 1)
        self.assertEqual(len(request("GET", "/tasks", params={"priority": "high"})[1]), 2)
        self.assertEqual(len(request("GET", "/tasks", params={"tag": "BUG"})[1]), 1)
        self.assertEqual(len(request("GET", "/tasks", params={"q": "deploy"})[1]), 1)

        code, page = request("GET", "/tasks", params={"offset": 1, "limit": 1})
        self.assertEqual(code, 200)
        self.assertEqual(len(page), 1)
        self.assertEqual(page[0]["title"], "Fix bug")

    def test_patch_and_put_task(self) -> None:
        request("POST", "/tasks", json_body={"title": "Initial", "description": "Details"})

        patch_code, patched = request(
            "PATCH",
            "/tasks/1",
            json_body={"status": "done", "description": None},
        )
        self.assertEqual(patch_code, 200)
        self.assertEqual(patched["status"], "done")
        self.assertIsNone(patched["description"])

        bad_code, _ = request("PATCH", "/tasks/1", json_body={"title": None})
        self.assertEqual(bad_code, 422)

        put_code, replaced = request(
            "PUT",
            "/tasks/1",
            json_body={"title": "Replaced", "status": "in_progress", "priority": "low"},
        )
        self.assertEqual(put_code, 200)
        self.assertEqual(replaced["title"], "Replaced")
        self.assertEqual(replaced["status"], "in_progress")

    def test_stats_and_delete(self) -> None:
        request("POST", "/tasks", json_body={"title": "A", "status": "todo", "priority": "low"})
        request("POST", "/tasks", json_body={"title": "B", "status": "done", "priority": "high"})

        stats_code, stats = request("GET", "/tasks/stats")
        self.assertEqual(stats_code, 200)
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["by_status"], {"todo": 1, "in_progress": 0, "done": 1})
        self.assertEqual(stats["by_priority"], {"low": 1, "medium": 0, "high": 1})

        del_code, _ = request("DELETE", "/tasks/1")
        self.assertEqual(del_code, 204)
        self.assertEqual(request("GET", "/tasks/1")[0], 404)

        clear_code, _ = request("DELETE", "/tasks")
        self.assertEqual(clear_code, 204)
        self.assertEqual(request("GET", "/tasks")[1], [])


if __name__ == "__main__":
    unittest.main()
