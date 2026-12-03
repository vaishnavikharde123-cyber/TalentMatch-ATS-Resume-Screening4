import os
from pathlib import Path
from functools import wraps
from flask import Flask, request, jsonify, render_template, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from flask_bcrypt import Bcrypt
from flask_restx import Api, Resource, fields
from werkzeug.utils import secure_filename
from parser import extract_resume_text
from matcher import analyze_match
from reports import build_report

BASE = Path(__file__).resolve().parent
for folder in ("uploads", "reports"):
    (BASE / folder).mkdir(exist_ok=True)
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("FLASK_SECRET_KEY", "dev-only-change-this"),
    JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY", "dev-only-change-this-too"),
    SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", f"sqlite:///{BASE/'ats_v2.db'}"),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
)
db = SQLAlchemy(app)
jwt = JWTManager(app)
bcrypt = Bcrypt(app)
api = Api(app, version="3.0", title="TalentMatch ATS API",
          description="Recruitment portal with resume matching, job management and application tracking.",
          doc="/api/docs", prefix="/api")

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="candidate")

class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    company = db.Column(db.String(180), default="Demo Company")
    description = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    max_applications = db.Column(db.Integer, nullable=False, default=100)
    is_open = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

class Candidate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    extracted_text = db.Column(db.Text, nullable=False)
    matched = db.Column(db.Text)
    missing = db.Column(db.Text)
    score = db.Column(db.Float, nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey("job.id"))
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)

class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("job.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    candidate_id = db.Column(db.Integer, db.ForeignKey("candidate.id"), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="Applied")
    is_saved = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    __table_args__ = (db.UniqueConstraint("job_id", "user_id", name="unique_user_job_application"),)


def current_user():
    ident = get_jwt_identity()
    return db.session.get(User, int(ident)) if ident else None

def role_required(role):
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user or user.role != role:
                return {"message": f"{role.title()} access required"}, 403
            return fn(*args, **kwargs)
        return wrapped
    return decorator
recruiter = role_required("recruiter")
candidate_only = role_required("candidate")

def job_dict(job):
    count = Application.query.filter_by(job_id=job.id).count()
    return {"id": job.id, "title": job.title, "company": job.company,
            "description": job.description, "max_applications": job.max_applications,
            "application_count": count, "remaining_slots": max(0, job.max_applications-count),
            "is_open": job.is_open and count < job.max_applications}

def application_dict(a):
    c = db.session.get(Candidate, a.candidate_id)
    j = db.session.get(Job, a.job_id)
    return {"id": a.id, "job_id": a.job_id, "job_title": j.title if j else "",
            "company": j.company if j else "", "candidate_id": c.id if c else None,
            "candidate_name": c.name if c else "", "candidate_email": c.email if c else "",
            "score": c.score if c else 0, "matched_skills": c.matched.split(", ") if c and c.matched else [],
            "missing_skills": c.missing.split(", ") if c and c.missing else [],
            "status": a.status, "is_saved": a.is_saved,
            "applied_at": a.created_at.isoformat() if a.created_at else None}

register_model = api.model("Register", {"name": fields.String(required=True), "email": fields.String(required=True),
    "password": fields.String(required=True), "role": fields.String(enum=["candidate", "recruiter"])})
login_model = api.model("Login", {"email": fields.String(required=True), "password": fields.String(required=True)})
job_model = api.model("Job", {"title": fields.String(required=True), "company": fields.String(),
    "description": fields.String(required=True), "max_applications": fields.Integer()})

@api.route("/auth/register")
class Register(Resource):
    @api.expect(register_model, validate=True)
    def post(self):
        data = request.json or {}
        email = data["email"].strip().lower()
        if User.query.filter_by(email=email).first(): return {"message": "Email already registered"}, 409
        role = data.get("role", "candidate")
        if role not in ("candidate", "recruiter"): return {"message": "Invalid role"}, 400
        if len(data["password"]) < 8: return {"message": "Password must be at least 8 characters"}, 400
        user = User(name=data["name"].strip(), email=email, role=role,
                    password_hash=bcrypt.generate_password_hash(data["password"]).decode())
        db.session.add(user); db.session.commit()
        return {"message": "Account created", "user_id": user.id}, 201

@api.route("/auth/login")
class Login(Resource):
    @api.expect(login_model, validate=True)
    def post(self):
        data = request.json or {}
        user = User.query.filter_by(email=data["email"].strip().lower()).first()
        if not user or not bcrypt.check_password_hash(user.password_hash, data["password"]):
            return {"message": "Invalid credentials"}, 401
        return {"access_token": create_access_token(identity=str(user.id)), "token_type": "Bearer",
                "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role}}

@api.route("/me")
class Me(Resource):
    @jwt_required()
    def get(self):
        u = current_user()
        return {"id": u.id, "name": u.name, "email": u.email, "role": u.role}

@api.route("/jobs")
class Jobs(Resource):
    def get(self):
        query = Job.query.order_by(Job.created_at.desc()).all()
        return [job_dict(j) for j in query]
    @recruiter
    @api.expect(job_model, validate=True)
    def post(self):
        d = request.json or {}; limit = int(d.get("max_applications", 100))
        if limit < 1: return {"message": "Application limit must be at least 1"}, 400
        j = Job(title=d["title"].strip(), company=d.get("company", "Demo Company").strip(),
                description=d["description"], max_applications=limit, created_by=current_user().id)
        db.session.add(j); db.session.commit()
        return {"message": "Job created", "job": job_dict(j)}, 201

@api.route("/jobs/<int:jid>")
class JobDetail(Resource):
    @recruiter
    def put(self, jid):
        j = db.session.get(Job, jid)
        if not j: return {"message": "Job not found"}, 404
        if j.created_by != current_user().id: return {"message": "You can only edit your own jobs"}, 403
        d = request.json or {}
        for key in ("title", "company", "description"):
            if key in d: setattr(j, key, d[key])
        if "max_applications" in d:
            limit = int(d["max_applications"])
            if limit < Application.query.filter_by(job_id=jid).count(): return {"message": "Limit cannot be lower than existing applications"}, 400
            if limit < 1: return {"message": "Limit must be at least 1"}, 400
            j.max_applications = limit
        if "is_open" in d: j.is_open = bool(d["is_open"])
        db.session.commit(); return {"message": "Job updated", "job": job_dict(j)}
    @recruiter
    def delete(self, jid):
        j = db.session.get(Job, jid)
        if not j: return {"message": "Job not found"}, 404
        if j.created_by != current_user().id: return {"message": "You can only delete your own jobs"}, 403
        if Application.query.filter_by(job_id=jid).count():
            j.is_open = False; db.session.commit()
            return {"message": "Job has applications, so it was closed instead of deleted"}
        db.session.delete(j); db.session.commit(); return {"message": "Job deleted"}

@api.route("/jobs/<int:jid>/apply")
class Apply(Resource):
    @candidate_only
    def post(self, jid):
        user = current_user(); job = db.session.get(Job, jid)
        if not job: return {"message": "Job not found"}, 404
        count = Application.query.filter_by(job_id=jid).count()
        if not job.is_open or count >= job.max_applications: return {"message": "Applications are closed or the application limit has been reached"}, 409
        if Application.query.filter_by(job_id=jid, user_id=user.id).first(): return {"message": "You have already applied for this job"}, 409
        f = request.files.get("resume")
        if not f or not f.filename: return {"message": "Please attach your resume (PDF, DOCX or TXT)"}, 400
        filename = secure_filename(f.filename); ext = Path(filename).suffix.lower()
        if ext not in (".pdf", ".docx", ".txt"): return {"message": "Only PDF, DOCX and TXT accepted"}, 400
        stored = os.urandom(12).hex() + ext; path = BASE / "uploads" / stored; f.save(path)
        try:
            extracted = extract_resume_text(path)
            if not extracted.strip(): raise ValueError("No readable text found. Scanned PDFs need OCR.")
            result = analyze_match(extracted, job.description)
        except Exception as exc:
            path.unlink(missing_ok=True); return {"message": str(exc)}, 422
        c = Candidate(name=user.name, email=user.email, filename=filename, extracted_text=extracted[:30000],
                      matched=", ".join(result["matched_skills"]), missing=", ".join(result["missing_skills"]),
                      score=result["score"], job_id=jid, user_id=user.id)
        db.session.add(c); db.session.flush()
        a = Application(job_id=jid, user_id=user.id, candidate_id=c.id)
        db.session.add(a); db.session.commit()
        return {"message": "Application submitted", "application": application_dict(a),
                "notice": "Match score is decision-support only, not an automated hiring decision"}, 201

@api.route("/my/applications")
class MyApplications(Resource):
    @candidate_only
    def get(self):
        return [application_dict(a) for a in Application.query.filter_by(user_id=current_user().id).order_by(Application.created_at.desc()).all()]

@api.route("/recruiter/applications")
class RecruiterApplications(Resource):
    @recruiter
    def get(self):
        q = Application.query.join(Job).filter(Job.created_by == current_user().id)
        jid = request.args.get("job_id", type=int)
        if jid: q = q.filter(Application.job_id == jid)
        saved = request.args.get("saved")
        if saved == "true": q = q.filter(Application.is_saved.is_(True))
        return [application_dict(a) for a in q.order_by(Application.created_at.desc()).all()]

@api.route("/recruiter/applications/<int:aid>")
class ManageApplication(Resource):
    @recruiter
    def patch(self, aid):
        a = db.session.get(Application, aid)
        if not a: return {"message": "Application not found"}, 404
        job = db.session.get(Job, a.job_id)
        if job.created_by != current_user().id: return {"message": "Forbidden"}, 403
        d = request.json or {}
        if "status" in d:
            if d["status"] not in ("Applied", "Under Review", "Shortlisted", "Interview", "Rejected", "Hired"):
                return {"message": "Invalid status"}, 400
            a.status = d["status"]
        if "is_saved" in d: a.is_saved = bool(d["is_saved"])
        db.session.commit(); return {"message": "Application updated", "application": application_dict(a)}

@api.route("/recruiter/top-candidates")
class TopCandidates(Resource):
    @recruiter
    def get(self):
        q = Application.query.join(Job).filter(Job.created_by == current_user().id, Application.is_saved.is_(True))
        return [application_dict(a) for a in q.order_by(Application.candidate_id, Application.id).all()]

@api.route("/candidates/<int:cid>/report")
class Report(Resource):
    @recruiter
    def get(self, cid):
        c = db.session.get(Candidate, cid)
        if not c: return {"message": "Candidate not found"}, 404
        return send_file(build_report(c), as_attachment=True, download_name=f"candidate_{cid}_report.pdf")

@app.get("/health")
def health():
    try:
        db.session.execute(db.text("SELECT 1")); return jsonify(status="healthy", database="connected", version="3.0")
    except Exception: return jsonify(status="degraded"), 503

@app.get("/")
def home(): return render_template("dashboard.html")

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
