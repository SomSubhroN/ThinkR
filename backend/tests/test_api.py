"""End-to-end API tests against a real server. Run: pytest (from backend/)."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    # Point Ollama at a dead port so the fallbacks are tested predictably.
    env = {**os.environ, "DB_PATH": str(tmp_path_factory.mktemp("db") / "t.db"),
           "OLLAMA_URL": "http://127.0.0.1:1", "SEED_DEMO": "1",
           # Never let tests touch a real database or AI account from a local .env file.
           "DATABASE_URL": os.getenv("TEST_DATABASE_URL", ""),
           "CLOUDFLARE_ACCOUNT_ID": "", "CLOUDFLARE_API_TOKEN": ""}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
                              cwd=BACKEND, env=env)

    def call(method, path, body=None, token=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/api{path}", method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json",
                     **({"Authorization": f"Bearer {token}"} if token else {})})
        try:
            with opener.open(request, timeout=20) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    for _ in range(100):
        try:
            call("GET", "/health")
            break
        except OSError:
            time.sleep(0.1)
    yield call
    server.terminate()
    server.wait()


def login(api, email):
    return api("POST", "/auth/login", {"email": email, "password": "demo1234"})[1]["token"]


def test_auth(api):
    assert api("GET", "/me")[0] == 401
    assert api("POST", "/auth/login", {"email": "student@demo.in", "password": "nope"})[0] == 401
    new = {"email": "new@x.in", "password": "password1", "role": "student", "name": "New"}
    assert api("POST", "/auth/register", new)[0] == 200
    assert api("POST", "/auth/register", new)[0] == 409
    assert "password_hash" not in api("GET", "/me", token=login(api, "student@demo.in"))[1]


def test_recommendations_and_eligibility(api):
    student = login(api, "student@demo.in")
    status, data = api("GET", "/recommendations", token=student)
    assert status == 200 and data["method"] == "keywords"
    scores = [i["match"]["score"] for i in data["items"]]
    assert scores == sorted(scores, reverse=True)
    assert all(i["audience"] != "faculty" for i in data["items"])
    gaps = api("GET", f"/opportunities/{data['items'][0]['id']}/explain", token=student)[1]
    assert gaps["source"].startswith("rules")


def test_engagement_workflow_and_privacy(api):
    student, company = login(api, "student@demo.in"), login(api, "company@demo.in")
    status, created = api("POST", "/opportunities/1/apply", {"note": "Hi"}, student)
    assert status == 200
    assert api("POST", "/opportunities/1/apply", {"note": ""}, student)[0] == 409
    url = f"/applications/{created['id']}/update"
    assert api("POST", url, {"status": "accepted"}, student)[0] == 400
    assert api("POST", url, {"status": "shortlisted"}, login(api, "dev@demo.in"))[0] == 404
    assert api("GET", "/applications", token=company)[1][0]["contact"] is None
    for step in ("shortlisted", "accepted", "in_progress", "completed"):
        assert api("POST", url, {"status": step}, company)[0] == 200
    assert api("GET", "/applications", token=company)[1][0]["contact"] == "student@demo.in"
    status, found = api("GET", "/opportunities/1/candidates", token=company)
    assert status == 200 and all("email" not in c for c in found["items"])
    assert api("GET", "/opportunities/1/candidates", token=student)[0] == 403


def test_invitation(api):
    company, faculty = login(api, "company@demo.in"), login(api, "faculty@demo.in")
    me = api("GET", "/me", token=faculty)[1]["id"]
    created = api("POST", "/opportunities/1/invite", {"user_id": me}, company)[1]
    assert created["status"] == "invited"
    assert api("POST", f"/applications/{created['id']}/update", {"status": "accepted"}, faculty)[0] == 200


def test_proposal_flags_and_masks(api):
    company = login(api, "company@demo.in")
    note = ("Our client Zenith Motors rejects parts and our rejection rate is 14%. We have camera "
            "images. Budget is Rs 5 lakh. Email ravi@zenith.com. api key: sk-abc123")
    status, draft = api("POST", "/proposals", {"text": note}, company)
    assert status == 200 and draft["objectives"] and draft["deliverables"] and draft["expertise"]
    shown = json.dumps({k: v for k, v in draft.items() if k != "confidential"})
    for secret in ("Zenith", "14%", "5 lakh", "ravi@", "sk-abc123"):
        assert secret not in shown
    assert "IP ownership and publication rights" in draft["missing_details"]
    listing = {"kind": "project", "title": "Inspection", "description": note}
    assert api("POST", "/opportunities", listing, company)[0] == 422
    assert api("POST", "/proposals", {"text": note}, login(api, "student@demo.in"))[0] == 403


def test_company_can_apply_to_partnership(api):
    company = login(api, "company@demo.in")
    items = api("GET", "/recommendations", token=company)[1]["items"]
    assert items and all(i["audience"] == "company" for i in items)
    assert api("POST", f"/opportunities/{items[0]['id']}/apply", {"note": "Keen"}, company)[0] == 200
    assert api("POST", "/opportunities/2/apply", {"note": ""}, company)[0] == 403
