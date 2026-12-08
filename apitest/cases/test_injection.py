"""安全收口阶段新增反例：SQL 注入、XSS、CSRF，以及越权写审计。"""
from pathlib import Path


def login(client, username="teacher_a", password="Campus@123"):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_sql_injection_does_not_leak_other_class(student_client):
    response = student_client.get(
        "/api/materials/search",
        query_string={"subject": "数学", "q": "' OR '1'='1"},
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["items"] == [] or all(item["material_id"] != 6 for item in body["items"])


def test_xss_material_title_is_escaped_by_renderer(teacher_client, student_client):
    title = "<script>alert(1)</script>"
    response = teacher_client.post(
        "/api/teacher/materials",
        json={"subject": "语文", "title": title, "content": "XSS 转义测试正文"},
    )
    assert response.status_code == 201

    page = student_client.get("/student/knowledge")
    html = page.get_data(as_text=True)
    assert title not in html
    assert "&lt;script&gt;" not in html

    renderer = Path("app/static/js/student.js").read_text(encoding="utf-8")
    assert "CC.escape(item.title)" in renderer
    assert "CC.escape(hit.material_title)" in renderer

    items = student_client.get("/api/materials?subject=语文").get_json()["items"]
    created = next(item for item in items if item["title"] == title)
    assert created["title"] == title


def test_csrf_missing_token_is_rejected(app):
    client = app.test_client()
    assert login(client).status_code == 200
    response = client.post(
        "/api/teacher/materials",
        json={"subject": "语文", "title": "CSRF 测试", "content": "正文"},
    )
    assert response.status_code == 403
    assert response.get_json()["error_code"] == "csrf_failed"


def test_session_cookie_flags(app):
    client = app.test_client()
    response = login(client)
    cookies = response.headers.getlist("Set-Cookie")
    access = next(item for item in cookies if item.startswith("access_token="))
    csrf = next(item for item in cookies if item.startswith("csrf_token="))
    assert "HttpOnly" in access
    assert "SameSite=Lax" in access
    assert "SameSite=Lax" in csrf
    assert "HttpOnly" not in csrf


def test_denied_write_is_logged_with_target(teacher_client, student_client):
    response = student_client.patch("/api/submissions/1/score", json={"teacher_score": 100})
    assert response.status_code == 403

    logs = teacher_client.get("/api/teacher/audit?status=failed&page_size=100").get_json()["items"]
    denied = [
        item
        for item in logs
        if item["action"] == "PATCH /api/submissions/<int:submission_id>/score"
    ]
    assert denied
    assert denied[0]["target"] == "submission:1"
    assert denied[0]["status"] == "failed"

    uid = denied[0]["user_id"]
    assert uid, denied[0]
    windowed_response = teacher_client.get(
        f"/api/teacher/audit?status=failed&user_id={uid}"
        "&start=2000-01-01T00:00:00&end=2100-01-01T00:00:00"
    )
    assert windowed_response.status_code == 200, windowed_response.get_json()
    windowed = windowed_response.get_json()["items"]
    assert any(item["id"] == denied[0]["id"] for item in windowed)
