"""End-to-end FastAPI endpoint tests."""


def _register_and_headers(client, email: str, role: str) -> dict[str, str]:
    res = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": "Test User",
            "password": "password123",
            "role": role,
            "batch_year": 2025,
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_auth_guard(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/experiences/draft", json={"consent_given": True, "answers": []}).status_code == 401


def test_full_contribution_explore_and_plan_flow(client):
    senior_headers = _register_and_headers(client, "senior@tmsl.edu", "senior")
    junior_headers = _register_and_headers(client, "junior@tmsl.edu", "junior")

    # 1. Transcribe audio
    tr = client.post(
        "/experiences/transcribe",
        headers=senior_headers,
        data={"consent_given": "true"},
        files={"audio": ("clip.webm", b"fake-audio-bytes", "audio/webm")},
    )
    assert tr.status_code == 200
    assert "TCS" in tr.json()["transcript"]

    # 2. Draft via Graph A
    draft_res = client.post(
        "/experiences/draft",
        headers=senior_headers,
        json={
            "consent_given": True,
            "answers": [
                {"question_id": "q1_company_role", "text": "TCS SDE on-campus 2025-2026"},
                {"question_id": "q2_rounds", "text": "1 technical round on DSA and SQL"},
            ],
        },
    )
    assert draft_res.status_code == 200
    draft_data = draft_res.json()
    assert draft_data["status"] == "ready_for_review"

    # 3. Publish (and verify idempotency)
    pub_payload = {
        "idempotency_key": "pub-12345",
        "consent_given": True,
        "draft": draft_data["draft"],
    }
    pub1 = client.post("/experiences/publish", headers=senior_headers, json=pub_payload)
    pub2 = client.post("/experiences/publish", headers=senior_headers, json=pub_payload)
    assert pub1.status_code == 201
    assert pub1.json()["id"] == pub2.json()["id"]
    exp_id = pub1.json()["id"]

    # 4. Explore companies
    companies = client.get("/companies").json()
    assert len(companies) == 1
    company_id = companies[0]["id"]
    intel = client.get(f"/companies/{company_id}/intelligence").json()
    assert intel["sample_size"] == 1

    # 5. Junior creates a plan & toggles task progress
    plan_res = client.post(
        "/plans",
        headers=junior_headers,
        json={
            "company_id": company_id,
            "target_role": "SDE",
            "interview_date": "2026-02-15",
            "daily_hours": 2.0,
            "weak_topics": ["SQL"],
        },
    )
    assert plan_res.status_code == 201
    plan = plan_res.json()
    assert len(plan["tasks"]) == 1
    task_id = plan["tasks"][0]["id"]

    toggle_res = client.patch(
        f"/plans/{plan['id']}/tasks/{task_id}",
        headers=junior_headers,
        json={"completed": True},
    )
    assert toggle_res.status_code == 200
    assert toggle_res.json()["tasks"][0]["completed"] is True

    # 6. Senior withdraws experience -> plan gets flagged for refresh
    del_res = client.delete(f"/experiences/{exp_id}", headers=senior_headers)
    assert del_res.status_code == 200
    plan_after = client.get(f"/plans/{plan['id']}", headers=junior_headers).json()
    assert plan_after["needs_refresh"] is True


def test_junior_contributor_rbac_and_unlock(client):
    junior_headers = _register_and_headers(client, "j_rbac@tmsl.edu", "junior")

    # Junior cannot contribute until unlocking contributor access
    blocked = client.post(
        "/experiences/draft",
        headers=junior_headers,
        json={"consent_given": True, "answers": [{"question_id": "q1_company_role", "text": "TCS"}]},
    )
    assert blocked.status_code == 403

    # Unlock after attending an interview
    unlock = client.post("/auth/unlock-contributor", headers=junior_headers)
    assert unlock.status_code == 200
    assert unlock.json()["can_contribute"] is True

    # Now draft, publish, and list in /experiences/mine
    draft_res = client.post(
        "/experiences/draft",
        headers=junior_headers,
        json={"consent_given": True, "answers": [{"question_id": "q1_company_role", "text": "TCS SDE"}]},
    )
    assert draft_res.status_code == 200
    pub = client.post(
        "/experiences/publish",
        headers=junior_headers,
        json={"idempotency_key": "j-pub-1", "consent_given": True, "draft": draft_res.json()["draft"]},
    )
    assert pub.status_code == 201

    mine = client.get("/experiences/mine", headers=junior_headers)
    assert mine.status_code == 200
    assert len(mine.json()) == 1


def test_oauth_callback_and_me(client, monkeypatch):
    import oauth

    monkeypatch.setattr(
        oauth,
        "exchange_oauth_code",
        lambda provider, code: {"email": "oauth@tmsl.edu", "name": "OAuth User", "sub": "sub-123"},
    )
    res = client.get("/auth/oauth/google/callback?code=fake-code", follow_redirects=False)
    assert res.status_code == 307
    location = res.headers["location"]
    assert "token=" in location

    token = location.split("token=")[1]
    me_res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "oauth@tmsl.edu"
