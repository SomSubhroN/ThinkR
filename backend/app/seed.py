"""Fictional demo data, inserted only into an empty database."""
import json

from . import auth, db

PASSWORD = "demo1234"

USERS = [
    ("company@demo.in", "company", "Meera Nair", "Northwind Textiles (fictional)", "Operations lead", "We make fabric and want smarter quality control.", []),
    ("energy@demo.in", "company", "Arjun Rao", "SunGrid Labs (fictional)", "CTO", "Rooftop solar monitoring startup.", []),
    ("faculty@demo.in", "faculty", "Dr. Kavya Iyer", "Demo Institute of Technology", "Professor, computer vision", "Researches visual inspection of manufactured surfaces.", ["Computer Vision", "Deep Learning", "Python", "Image Processing"]),
    ("iot@demo.in", "faculty", "Dr. Sameer Khan", "Demo Institute of Technology", "Associate professor, embedded systems", "Works on low-power sensor networks and forecasting.", ["Internet of Things", "Embedded C", "Time Series", "Machine Learning"]),
    ("student@demo.in", "student", "Riya Sharma", "Demo Institute of Technology", "Third year CSE student", "Built an image classifier for leaf disease and a small web app.", ["Python", "Machine Learning", "OpenCV", "React"]),
    ("dev@demo.in", "student", "Aman Verma", "Demo Institute of Technology", "Final year IT student", "Full stack developer who enjoys dashboards and APIs.", ["React", "FastAPI", "SQL", "JavaScript"]),
    ("ece@demo.in", "student", "Neha Das", "Demo Institute of Technology", "Third year ECE student", "Makes sensor boards and firmware.", ["Embedded C", "Internet of Things", "Arduino", "Python"]),
]

OPPORTUNITIES = [
    ("company@demo.in", "project", "any", "Automated fabric defect detection", "Detect holes, stains and weave faults from camera images on the inspection line.", ["Computer Vision", "Python"], ["Deep Learning", "OpenCV"], "Hybrid, Surat", "Sponsored"),
    ("company@demo.in", "internship", "student", "Production dashboard intern", "Build a web dashboard that shows loom output and downtime to supervisors.", ["React", "SQL"], ["FastAPI"], "Surat", "Paid internship"),
    ("energy@demo.in", "research", "faculty", "Solar output forecasting research", "Joint research on short-term forecasting of rooftop solar generation from sensor history.", ["Time Series", "Machine Learning"], ["Internet of Things"], "Remote", "Funded research"),
    ("energy@demo.in", "internship", "student", "IoT firmware intern", "Improve firmware on our inverter monitoring devices and reduce power use.", ["Embedded C", "Internet of Things"], ["Arduino"], "Bengaluru", "Paid internship"),
    ("faculty@demo.in", "project", "student", "Student researchers: surface inspection", "Help collect and label images and train inspection models in our lab.", ["Python", "Machine Learning"], ["OpenCV"], "On campus", "Academic credit"),
    ("energy@demo.in", "training", "any", "Applied MLOps workshop series", "Skill development sessions on packaging, serving and monitoring models.", [], ["Python", "Machine Learning"], "Online", "Free"),
]


FOR_COMPANIES = ("Industry partner wanted: visual inspection lab",
                 "Our lab offers computer vision expertise and seeks a manufacturer to share "
                 "production images and co-develop an inspection prototype.")


def add_company_listing() -> None:
    """Runs on every start, so databases seeded earlier get this demo listing too."""
    with db.connect(write=True) as conn:
        owner = conn.execute("SELECT id FROM users WHERE email = ?", ("faculty@demo.in",)).fetchone()
        if not owner or conn.execute("SELECT 1 FROM opportunities WHERE title = ?",
                                     (FOR_COMPANIES[0],)).fetchone():
            return
        conn.execute(
            "INSERT INTO opportunities (owner_id,kind,audience,title,description,required_skills,"
            "preferred_skills,location,compensation) VALUES (?,?,?,?,?,?,?,?,?)",
            (owner["id"], "research", "company", *FOR_COMPANIES, json.dumps([]),
             json.dumps(["Quality control"]), "Hybrid", "Co-funded research"))


def run() -> None:
    with db.connect(write=True) as conn:
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return
        ids = {}
        for email, role, name, org, headline, bio, skills in USERS:
            ids[email] = conn.execute(
                "INSERT INTO users (email,password_hash,role,name,organisation,headline,bio,skills) "
                "VALUES (?,?,?,?,?,?,?,?) RETURNING id",
                (email, auth.hash_password(PASSWORD), role, name, org, headline, bio,
                 json.dumps(skills))).fetchone()["id"]
        for owner, kind, audience, title, text, required, preferred, place, pay in OPPORTUNITIES:
            conn.execute(
                "INSERT INTO opportunities (owner_id,kind,audience,title,description,required_skills,"
                "preferred_skills,location,compensation) VALUES (?,?,?,?,?,?,?,?,?)",
                (ids[owner], kind, audience, title, text, json.dumps(required),
                 json.dumps(preferred), place, pay))
