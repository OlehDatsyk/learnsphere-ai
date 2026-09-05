"""
API-level integration tests. Runs with NO AI keys configured (see
conftest.py) to prove the application starts and the deterministic core
works fully without AI - section 106 (No-AI test).
"""


def test_health_endpoint(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "healthy"
    assert body["application"] == "LearnSphere AI"


def test_root_serves_html(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "LearnSphere AI" in r.text


def test_demo_course_seeded(client):
    r = client.get("/api/courses")
    assert r.status_code == 200
    courses = r.json()
    assert len(courses) >= 1
    demo = [c for c in courses if c["is_demo"]]
    assert demo, "Demo course should be seeded on first startup"
    assert demo[0]["name"] == "Introduction to Python"


def test_course_crud(client):
    r = client.post("/api/courses", json={"name": "Test Course", "difficulty": "Beginner"})
    assert r.status_code == 201
    course = r.json()
    course_id = course["id"]

    r = client.get(f"/api/courses/{course_id}")
    assert r.status_code == 200

    r = client.put(f"/api/courses/{course_id}", json={"status": "In Progress"})
    assert r.status_code == 200
    assert r.json()["status"] == "In Progress"

    r = client.delete(f"/api/courses/{course_id}")
    assert r.status_code == 204

    r = client.get(f"/api/courses/{course_id}")
    assert r.status_code == 404


def test_topic_crud(client):
    course = client.post("/api/courses", json={"name": "Topic Test Course"}).json()
    r = client.post(f"/api/courses/{course['id']}/topics", json={"name": "Topic A", "order": 0})
    assert r.status_code == 201
    topic = r.json()
    assert topic["mastery_score"] == 0.0

    r = client.put(f"/api/topics/{topic['id']}", json={"name": "Topic A Renamed"})
    assert r.status_code == 200
    assert r.json()["name"] == "Topic A Renamed"

    r = client.delete(f"/api/topics/{topic['id']}")
    assert r.status_code == 204


def test_invalid_course_returns_404(client):
    r = client.get("/api/courses/999999")
    assert r.status_code == 404


def test_manual_question_validation_rejects_bad_mcq(client):
    course = client.post("/api/courses", json={"name": "Validation Course"}).json()
    topic = client.post(f"/api/courses/{course['id']}/topics", json={"name": "T1", "order": 0}).json()
    r = client.post(f"/api/topics/{topic['id']}/questions", json={
        "type": "mcq", "text": "Bad Q",
        "options": [{"key": "A", "text": "Same"}, {"key": "B", "text": "Same"}],
        "correct_option": "A", "marks_available": 1,
    })
    assert r.status_code == 422


def test_full_deterministic_assessment_flow(client):
    """End-to-end: create course/topic/questions/assessment, take it, verify
    deterministic marking, real score calculation and mastery update - all
    without any AI provider configured."""
    course = client.post("/api/courses", json={"name": "Flow Course"}).json()
    topic = client.post(f"/api/courses/{course['id']}/topics", json={"name": "Flow Topic", "order": 0}).json()

    q1 = client.post(f"/api/topics/{topic['id']}/questions", json={
        "type": "mcq", "text": "2+2?",
        "options": [{"key": "A", "text": "3"}, {"key": "B", "text": "4"}],
        "correct_option": "B", "marks_available": 1, "learning_objective": "arithmetic",
    }).json()
    q2 = client.post(f"/api/topics/{topic['id']}/questions", json={
        "type": "true_false", "text": "Python is a language.",
        "correct_answer": True, "marks_available": 1, "learning_objective": "basics",
    }).json()

    assessment = client.post(f"/api/courses/{course['id']}/assessments", json={
        "title": "Flow Quiz", "topic_id": topic["id"], "question_ids": [q1["id"], q2["id"]],
    }).json()
    assert assessment["question_count"] == 2

    attempt = client.post(f"/api/assessments/{assessment['id']}/start").json()

    # Assessment creation randomises MCQ option order (anti-cheating), so
    # look up the displayed key for the correct answer text rather than
    # assuming it stayed "B" - exactly what the real frontend does.
    detail = client.get(f"/api/assessments/{assessment['id']}").json()
    mcq_public = next(q for q in detail["questions"] if q["id"] == q1["id"])
    correct_display_key = next(o["key"] for o in mcq_public["options"] if o["text"] == "4")

    submit = client.post(f"/api/attempts/{attempt['id']}/submit", json={
        "answers": [{"question_id": q1["id"], "answer": correct_display_key}, {"question_id": q2["id"], "answer": "true"}],
        "provider": "auto",
    }).json()

    assert submit["marks_earned"] == 2.0
    assert submit["marks_available"] == 2.0
    assert submit["percentage"] == 100.0
    assert submit["passed"] is True
    for a in submit["answers"]:
        assert a["marking_method"] == "deterministic"
        assert a["is_correct"] is True

    # mastery should have been updated deterministically for the topic
    mastery = client.get(f"/api/topics/{topic['id']}/mastery").json()
    assert mastery["current_score"] > 0

    # cannot resubmit
    r = client.post(f"/api/attempts/{attempt['id']}/submit", json={"answers": [], "provider": "auto"})
    assert r.status_code == 400


def test_open_response_without_ai_does_not_fabricate_score(client):
    """When no AI provider is configured, open-response questions must be
    marked 0 and flagged for manual review - never given an invented score."""
    course = client.post("/api/courses", json={"name": "Open Course"}).json()
    topic = client.post(f"/api/courses/{course['id']}/topics", json={"name": "Open Topic", "order": 0}).json()
    q = client.post(f"/api/topics/{topic['id']}/questions", json={
        "type": "open_response", "text": "Explain gravity.",
        "rubric": [{"criterion": "mentions mass", "marks": 2}, {"criterion": "mentions attraction", "marks": 2}],
        "expected_concepts": ["mass", "attraction"],
    }).json()
    assessment = client.post(f"/api/courses/{course['id']}/assessments", json={
        "title": "Open Quiz", "topic_id": topic["id"], "question_ids": [q["id"]],
    }).json()
    attempt = client.post(f"/api/assessments/{assessment['id']}/start").json()
    submit = client.post(f"/api/attempts/{attempt['id']}/submit", json={
        "answers": [{"question_id": q["id"], "answer": "Gravity pulls things together because of mass."}],
        "provider": "auto",
    }).json()
    ans = submit["answers"][0]
    assert ans["marks_awarded"] == 0.0
    assert ans["marking_method"] == "manual"
    assert ans["review_status"] == "needs_review"


def test_dashboard_reflects_real_data_not_random(client):
    r1 = client.get("/api/dashboard").json()
    course = client.post("/api/courses", json={"name": "Dashboard Course"}).json()
    r2 = client.get("/api/dashboard").json()
    assert r2["active_courses"] == r1["active_courses"] + 1


def test_ai_providers_endpoint_no_keys(client):
    r = client.get("/api/ai/providers")
    assert r.status_code == 200
    for p in r.json():
        assert p["configured"] is False


def test_lesson_generation_without_ai_returns_controlled_error(client):
    course = client.post("/api/courses", json={"name": "NoAI Course"}).json()
    topic = client.post(f"/api/courses/{course['id']}/topics", json={"name": "T", "order": 0}).json()
    r = client.post(f"/api/topics/{topic['id']}/lessons/generate", json={"estimated_duration": 15})
    assert r.status_code == 502
    assert "AI" in r.json()["detail"]["message"]


def test_tutor_without_ai_returns_controlled_error(client):
    r = client.post("/api/tutor/chat", json={"message": "help me understand loops"})
    assert r.status_code == 502
