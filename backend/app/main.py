"""FastAPI application: auth, profiles, listings, matching, workflow, proposals."""
import json
import os
import time
from datetime import date
from pathlib import Path
from typing import List, Literal, Optional

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from starlette.staticfiles import StaticFiles

from . import auth, db, llm, matching, proposals, seed

app = FastAPI(title="ThinkR API")

# Who may move an engagement from one status to the next.
TRANSITIONS = {
    "applicant": {"submitted": ["withdrawn"], "under_review": ["withdrawn"],
                  "shortlisted": ["withdrawn"], "invited": ["accepted", "declined"]},
    "owner": {"submitted": ["under_review", "shortlisted", "rejected"],
              "under_review": ["shortlisted", "rejected"],
              "shortlisted": ["accepted", "rejected"],
              "accepted": ["in_progress"], "in_progress": ["completed"]},
}
CONTACT_VISIBLE = {"accepted", "in_progress", "completed"}


class Register(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["student", "faculty", "company"]
    name: str = Field(min_length=1, max_length=80)


class Login(BaseModel):
    email: str
    password: str


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    organisation: str = Field(default="", max_length=120)
    headline: str = Field(default="", max_length=160)
    bio: str = Field(default="", max_length=2000)
    skills: List[str] = Field(default_factory=list, max_length=40)


class Opportunity(BaseModel):
    kind: Literal["internship", "project", "research", "training"]
    audience: Literal["student", "faculty", "company", "any"] = "any"
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=10, max_length=6000)
    required_skills: List[str] = Field(default_factory=list, max_length=20)
    preferred_skills: List[str] = Field(default_factory=list, max_length=20)
    location: str = Field(default="", max_length=100)
    compensation: str = Field(default="", max_length=100)
    deadline: Optional[date] = None
    allow_sensitive: bool = False


class Apply(BaseModel):
    note: str = Field(default="", max_length=2000)


class Invite(BaseModel):
    user_id: int
    note: str = Field(default="", max_length=2000)


class Update(BaseModel):
    status: Optional[str] = None
    note: str = Field(default="", max_length=2000)


class Problem(BaseModel):
    text: str = Field(min_length=30, max_length=6000)


_recent = {}


def limit(key: str, times: int, seconds: int = 60):
    """Small in-memory rate limit (one server instance)."""
    now = time.time()
    hits = [t for t in _recent.get(key, []) if now - t < seconds]
    if len(hits) >= times:
        raise HTTPException(429, "Too many requests. Please wait a minute.")
    _recent[key] = hits + [now]


def public_profile(user: dict) -> dict:
    return {k: v for k, v in user.items() if k != "email"}


def get_opportunity(conn, opp_id: int) -> dict:
    row = conn.execute(
        "SELECT o.*, COALESCE(NULLIF(u.organisation,''), u.name) AS posted_by "
        "FROM opportunities o JOIN users u ON u.id = o.owner_id WHERE o.id = ?",
        (opp_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Opportunity not found")
    return db.row_dict(row)


def require_owner(opp: dict, user: dict):
    if opp["owner_id"] != user["id"]:
        raise HTTPException(403, "Only the person who posted this can do that")


def is_open(opp: dict) -> bool:
    return opp["status"] == "open" and not (opp["deadline"] and opp["deadline"] < date.today().isoformat())


def open_opportunities(conn) -> list:
    rows = conn.execute(
        "SELECT o.*, COALESCE(NULLIF(u.organisation,''), u.name) AS posted_by "
        "FROM opportunities o JOIN users u ON u.id = o.owner_id ORDER BY o.id DESC").fetchall()
    return [o for o in map(db.row_dict, rows) if is_open(o)]


@app.get("/api/health")
def health(deep: int = 0):
    """deep=1 makes one real embedding and chat call, to check a deployment."""
    result = {"status": "ok", "llm": llm.status()}
    if deep:
        limit("deep-health", 2)
        result["check"] = llm.check()
    return result


@app.post("/api/auth/register")
def register(body: Register):
    limit("register", 20)
    try:
        with db.connect(write=True) as conn:
            cursor = conn.execute(
                "INSERT INTO users (email,password_hash,role,name) VALUES (?,?,?,?) RETURNING id",
                (body.email.lower(), auth.hash_password(body.password), body.role, body.name))
            token = auth.create_session(conn, cursor.fetchone()["id"])
    except db.IntegrityError:
        raise HTTPException(409, "That email is already registered")
    return {"token": token}


@app.post("/api/auth/login")
def login(body: Login):
    limit(f"login:{body.email.lower()}", 20)
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (body.email.lower(),)).fetchone()
        if not row or not auth.verify_password(body.password, row["password_hash"]):
            raise HTTPException(401, "Wrong email or password")
        return {"token": auth.create_session(conn, row["id"])}


@app.get("/api/me")
def me(user: dict = Depends(auth.current_user)):
    return user


@app.put("/api/me")
def update_me(body: Profile, user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        conn.execute(
            "UPDATE users SET name=?, organisation=?, headline=?, bio=?, skills=? WHERE id=?",
            (body.name, body.organisation, body.headline, body.bio,
             json.dumps(matching.clean_skills(body.skills)), user["id"]))
        return db.row_dict(conn.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone())


@app.get("/api/opportunities")
def list_opportunities(q: str = "", kind: str = "", user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        items = open_opportunities(conn)
    needle = q.lower().strip()
    return [o for o in items if (not kind or o["kind"] == kind)
            and (not needle or needle in matching.opportunity_text(o).lower()
                 or needle in o["posted_by"].lower())]


@app.get("/api/my/opportunities")
def my_opportunities(user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM opportunities WHERE owner_id=? ORDER BY id DESC",
                            (user["id"],)).fetchall()
    return [db.row_dict(r) for r in rows]


@app.post("/api/opportunities")
def create_opportunity(body: Opportunity, user: dict = Depends(auth.current_user)):
    if user["role"] == "student":
        raise HTTPException(403, "Only companies and faculty can post opportunities")
    flagged = proposals.find_confidential(f"{body.title}\n{body.description}")
    if flagged and not body.allow_sensitive:
        raise HTTPException(422, "Possibly confidential text: "
                            + "; ".join(f"{f['quote']} ({f['reason']})" for f in flagged))
    with db.connect() as conn:
        cursor = conn.execute(
            "INSERT INTO opportunities (owner_id,kind,audience,title,description,required_skills,"
            "preferred_skills,location,compensation,deadline) VALUES (?,?,?,?,?,?,?,?,?,?) RETURNING id",
            (user["id"], body.kind, body.audience, body.title, body.description,
             json.dumps(matching.clean_skills(body.required_skills)),
             json.dumps(matching.clean_skills(body.preferred_skills)),
             body.location, body.compensation,
             body.deadline.isoformat() if body.deadline else None))
        return get_opportunity(conn, cursor.fetchone()["id"])


@app.post("/api/opportunities/{opp_id}/close")
def close_opportunity(opp_id: int, user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        require_owner(get_opportunity(conn, opp_id), user)
        conn.execute("UPDATE opportunities SET status='closed' WHERE id=?", (opp_id,))
    return {"ok": True}


@app.get("/api/recommendations")
def recommendations(user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        items = open_opportunities(conn)
    ranked, method = matching.rank_opportunities(user, items)
    return {"method": method, "items": ranked}


@app.get("/api/opportunities/{opp_id}/candidates")
def candidates(opp_id: int, user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        opp = get_opportunity(conn, opp_id)
        require_owner(opp, user)
        rows = conn.execute("SELECT * FROM users WHERE id != ? AND (skills != '[]' "
                            "OR role = 'company')", (user["id"],)).fetchall()
    ranked, method = matching.rank_candidates(opp, [db.row_dict(r) for r in rows])
    return {"method": method, "items": [public_profile(u) for u in ranked[:10]]}


@app.get("/api/opportunities/{opp_id}/explain")
def explain(opp_id: int, user_id: Optional[int] = None, user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        opp = get_opportunity(conn, opp_id)
        target = user
        if user_id is not None and user_id != user["id"]:
            require_owner(opp, user)
            row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
            if not row:
                raise HTTPException(404, "User not found")
            target = db.row_dict(row)
    if not matching.eligible(target, opp):
        raise HTTPException(400, "This profile is not eligible for the opportunity")
    limit(f"explain:{user['id']}", 8)
    return matching.explain(target, opp)


def add_event(conn, app_id: int, actor: int, status: str, note: str):
    conn.execute("INSERT INTO events (application_id,actor_id,status,note) VALUES (?,?,?,?)",
                 (app_id, actor, status, note))


def start_engagement(opp: dict, applicant_id: int, origin: str, actor: int, note: str):
    status = "submitted" if origin == "application" else "invited"
    try:
        with db.connect(write=True) as conn:
            cursor = conn.execute(
                "INSERT INTO applications (opportunity_id,applicant_id,origin,status) VALUES (?,?,?,?) RETURNING id",
                (opp["id"], applicant_id, origin, status))
            app_id = cursor.fetchone()["id"]
            add_event(conn, app_id, actor, status, note)
    except db.IntegrityError:
        raise HTTPException(409, "There is already an application or invitation for this")
    return {"id": app_id, "status": status}


@app.post("/api/opportunities/{opp_id}/apply")
def apply(opp_id: int, body: Apply, user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        opp = get_opportunity(conn, opp_id)
    if opp["owner_id"] == user["id"] or not matching.eligible(user, opp):
        raise HTTPException(403, "You are not eligible to apply")
    if not is_open(opp):
        raise HTTPException(400, "This opportunity is closed")
    return start_engagement(opp, user["id"], "application", user["id"], body.note)


@app.post("/api/opportunities/{opp_id}/invite")
def invite(opp_id: int, body: Invite, user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        opp = get_opportunity(conn, opp_id)
        require_owner(opp, user)
        row = conn.execute("SELECT * FROM users WHERE id=?", (body.user_id,)).fetchone()
    if not row or body.user_id == user["id"] or not matching.eligible(db.row_dict(row), opp):
        raise HTTPException(400, "That person cannot be invited to this opportunity")
    if not is_open(opp):
        raise HTTPException(400, "This opportunity is closed")
    return start_engagement(opp, body.user_id, "invitation", user["id"], body.note)


@app.get("/api/applications")
def applications(user: dict = Depends(auth.current_user)):
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT a.*, o.title, o.owner_id, p.name AS applicant_name, p.email AS applicant_email, "
            "w.name AS owner_name, w.email AS owner_email "
            "FROM applications a JOIN opportunities o ON o.id=a.opportunity_id "
            "JOIN users p ON p.id=a.applicant_id JOIN users w ON w.id=o.owner_id "
            "WHERE a.applicant_id=? OR o.owner_id=? ORDER BY a.id DESC",
            (user["id"], user["id"])).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            side = "owner" if item["owner_id"] == user["id"] else "applicant"
            other = "applicant" if side == "owner" else "owner"
            item["side"] = side
            item["counterpart"] = item[f"{other}_name"]
            item["contact"] = item[f"{other}_email"] if item["status"] in CONTACT_VISIBLE else None
            del item["applicant_email"], item["owner_email"]
            item["next"] = TRANSITIONS[side].get(item["status"], [])
            item["events"] = [dict(e) for e in conn.execute(
                "SELECT e.status, e.note, e.created_at, u.name AS actor FROM events e "
                "JOIN users u ON u.id=e.actor_id WHERE application_id=? ORDER BY e.id", (item["id"],))]
            result.append(item)
    return result


@app.post("/api/applications/{app_id}/update")
def update_application(app_id: int, body: Update, user: dict = Depends(auth.current_user)):
    """Change status, or just post a message when no status is given."""
    with db.connect(write=True) as conn:
        row = conn.execute(
            "SELECT a.*, o.owner_id FROM applications a JOIN opportunities o "
            "ON o.id=a.opportunity_id WHERE a.id=?", (app_id,)).fetchone()
        if not row or user["id"] not in (row["applicant_id"], row["owner_id"]):
            raise HTTPException(404, "Application not found")
        side = "owner" if row["owner_id"] == user["id"] else "applicant"
        status = body.status or row["status"]
        if body.status:
            if body.status not in TRANSITIONS[side].get(row["status"], []):
                raise HTTPException(400, f"Cannot move from {row['status']} to {body.status}")
            conn.execute("UPDATE applications SET status=? WHERE id=?", (status, app_id))
        elif not body.note.strip():
            raise HTTPException(400, "Write a message first")
        add_event(conn, app_id, user["id"], status, body.note)
    return {"status": status}


@app.post("/api/proposals")
def draft_proposal(body: Problem, user: dict = Depends(auth.current_user)):
    if user["role"] != "company":
        raise HTTPException(403, "Proposal drafting is for company accounts")
    limit(f"proposal:{user['id']}", 4)
    draft = proposals.generate(body.text)
    with db.connect() as conn:
        conn.execute("INSERT INTO proposals (owner_id,source_text,draft) VALUES (?,?,?)",
                     (user["id"], body.text, json.dumps(draft)))
    return draft


db.init()
if os.getenv("SEED_DEMO", "1") == "1":
    seed.run()
    seed.add_company_listing()

# The built React app, served by the same service (registered after the API routes).
DIST = Path(os.getenv("STATIC_DIR", Path(__file__).resolve().parents[2] / "frontend" / "dist"))
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
