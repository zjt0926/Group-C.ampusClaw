"""第 10 课交付检查：Bearer 令牌、H5 跨域声明与审计七列。"""


def test_login_returns_bearer_token_that_works_without_csrf(app, student_client):
    response = app.test_client().post(
        "/api/auth/login", json={"username": "student_a1", "password": "Campus@123"}
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["token_type"] == "Bearer"
    assert body["token"]

    client = app.test_client()
    assignment = client.get(
        "/api/assignments?subject=数学", headers={"Authorization": f"Bearer {body['token']}"}
    ).get_json()["items"][0]
    submitted = client.post(
        f"/api/assignments/{assignment['id']}/submit",
        json={"content": "Bearer 客户端提交", "idempotency_key": "bearer-h5-submit"},
        headers={"Authorization": f"Bearer {body['token']}"},
    )
    assert submitted.status_code == 202
    assert submitted.get_json()["submission_id"]


def test_cors_preflight_and_credentials_header(app):
    app.config["CORS_ALLOW_ORIGINS"] = ["http://h5.local"]
    client = app.test_client()
    response = client.options(
        "/api/auth/login",
        headers={
            "Origin": "http://h5.local",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-CSRF-Token",
        },
    )
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == "http://h5.local"
    assert response.headers["Access-Control-Allow-Credentials"] == "true"
    assert "X-CSRF-Token" in response.headers["Access-Control-Allow-Headers"]


def test_cross_class_read_is_audited_with_seven_fields(app, student_client, b_client):
    material_id = student_client.get("/api/materials?subject=数学").get_json()["items"][0]["id"]
    denied = b_client.get(f"/api/materials/{material_id}")
    assert denied.status_code == 404

    with app.app_context():
        from app.models import AuditLog

        row = (
            AuditLog.query.filter_by(
                user_id="u-stu-b1", action="GET /api/materials/<int:material_id>"
            )
            .order_by(AuditLog.id.desc())
            .first()
        )
        assert row is not None
        entry = row.to_dict()
    for key in (
        "class_id",
        "user_id",
        "skill",
        "action",
        "target",
        "params",
        "status",
        "duration_ms",
        "tokens",
    ):
        assert key in entry, key
    assert entry["class_id"] == "cls-b"
    assert entry["user_id"] == "u-stu-b1"
    assert entry["target"] == f"material:{material_id}"
    assert entry["status"] == "failed"
