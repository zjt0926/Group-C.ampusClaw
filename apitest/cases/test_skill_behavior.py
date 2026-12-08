"""交付验证阶段：四个必做技能各一条行为检查，外加模型等待的测试替身。

这些用例直接从数据库与适配层取证，不依赖真实模型网关，单条在秒级完成。
"""


def _first_wrong_id(app):
    from app.models import WrongQuestion

    with app.app_context():
        wrong = WrongQuestion.query.filter_by(student_id="u-stu-a1").first()
        return wrong.id if wrong else None


def _assignment(client, subject="数学"):
    response = client.get(f"/api/assignments?subject={subject}")
    assert response.status_code == 200
    return response.get_json()["items"][0]


def test_tutor_hint_does_not_give_final_answer(app):
    """解题引导：开启时只给思路提示，不直接贴出两个根。"""
    from app.adapters import ai_gateway
    from app.retrieval import search_chunks

    with app.app_context():
        hits = search_chunks("cls-a", "数学", "求根公式")
        assert hits
        text, tokens, mode = ai_gateway.tutor_reply("用求根公式解 x²-5x+6=0", hits, True)

    assert mode == "local-demo"
    assert tokens > 0
    assert "不直接给最终答案" in text
    for answer in ("x₁=3", "x₂=2", "x=3", "x=2"):
        assert answer not in text


def test_wrong_explain_does_not_paste_standard_answer(app):
    """错题讲解：三段式齐全，建议引导重做而不是贴标准答案。"""
    from app.adapters import ai_gateway
    from app.retrieval import search_chunks

    wrong_id = _first_wrong_id(app)
    assert wrong_id is not None
    with app.app_context():
        from app.extensions import db
        from app.models import WrongQuestion

        wrong = db.session.get(WrongQuestion, wrong_id)
        hits = search_chunks(wrong.class_id, wrong.subject, wrong.question_text)
        result = ai_gateway.explain_wrong_question(wrong, hits)

    assert result["error_analysis"]
    assert result["advice"]
    assert result["knowledge_points"]
    assert result["no_hit"] is False
    assert "不直接给出最终答案" in result["advice"]
    for answer in ("x₁=3", "x₂=2", "x=3", "x=2"):
        assert answer not in result["advice"]


def test_teacher_override_has_priority_over_ai(teacher_client):
    """教师改分优先：终评覆盖展示分，但 AI 原始分与评语保持不变。"""
    response = teacher_client.get("/api/teacher/submissions?subject=数学")
    assert response.status_code == 200
    submission = next(
        item for item in response.get_json()["items"] if item["student_id"] == "u-stu-a2"
    )
    original_ai = submission["ai_score"]
    assert original_ai is not None

    response = teacher_client.patch(
        f"/api/submissions/{submission['id']}/score",
        json={"teacher_score": 61, "teacher_comment": "教师终评优先"},
    )
    assert response.status_code == 200
    updated = response.get_json()["submission"]
    assert updated["final_score"] == 61
    assert updated["ai_score"] == original_ai
    assert updated["teacher_score"] == 61


def test_cross_class_knowledge_is_empty(student_client, b_client):
    """知识库跨班为空：外班检索 0 条，读本班讲义 404。"""
    material_id = student_client.get("/api/materials?subject=数学").get_json()["items"][0]["id"]

    search = b_client.get("/api/materials/search", query_string={"subject": "数学", "q": "求根公式"})
    assert search.status_code == 200
    body = search.get_json()
    assert body["matched"] is False
    assert body["total"] == 0
    assert body["items"] == []

    detail = b_client.get(f"/api/materials/{material_id}")
    assert detail.status_code == 404
    assert detail.get_json()["error_code"] == "not_found"


def test_chat_stream_has_trace_sources_and_skill(student_client):
    """助手对话：技能横条、执行过程、流式片段与真实来源齐全。"""
    response = student_client.post(
        "/api/chat", json={"subject": "数学", "message": "如何用求根公式解方程"}
    )
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    for event in ("event: trace", "event: sources", "event: delta", "event: done"):
        assert event in text
    assert "解题引导" in text
    assert "一元二次方程与求根公式" in text


def test_grading_uses_test_double_instead_of_waiting_for_model(app, student_client, monkeypatch):
    """模型等待用例用测试替身：批改立即返回，不访问真实网关。"""
    from app.adapters import ai_gateway

    calls = []

    def fake_grade(assignment, content, hits):
        calls.append(assignment.id)
        return {
            "score": 77,
            "comment": "测试替身评分，依据本班讲义。",
            "evidence": hits[:1],
            "is_wrong": False,
            "tokens": 12,
            "mode": "test-double",
        }

    monkeypatch.setattr(ai_gateway, "grade_submission", fake_grade)
    assignment = _assignment(student_client)
    response = student_client.post(
        f"/api/assignments/{assignment['id']}/submit",
        json={"content": "测试替身作答内容", "idempotency_key": "test-double-grading"},
    )
    assert response.status_code == 202
    submission_id = response.get_json()["submission_id"]

    detail = student_client.get(f"/api/submissions/{submission_id}").get_json()["submission"]
    assert detail["status"] == "graded"
    assert detail["ai_score"] == 77
    assert calls == [assignment["id"]]
