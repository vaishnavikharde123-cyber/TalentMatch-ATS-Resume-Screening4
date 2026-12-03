# TalentMatch ATS V3 – Recruitment & Resume Screening Platform

A portfolio-ready Flask recruitment application with separate HR/recruiter and candidate experiences. It includes resume parsing, explainable job matching, job administration, application limits, candidate status tracking and a saved shortlist.

## Main features

### HR / Recruiter
- Register and log in with a recruiter account.
- Create jobs with a maximum application count.
- Edit job details, close/reopen jobs, and view applicants by job.
- Review candidate resume match scores and matched/missing skills.
- Update application status: Applied, Under Review, Shortlisted, Interview, Rejected or Hired.
- Save/unsave strong applicants and view a separate **Saved top candidates** list.
- Download candidate PDF reports.

### Candidate / Job seeker
- Register and log in with a candidate account.
- Browse open jobs and see remaining application slots.
- Apply to a job by uploading a PDF, DOCX or TXT resume.
- Prevent duplicate applications to the same job.
- View submitted applications and track recruiter status updates.

### Technical
- Flask + Flask-RESTX Swagger documentation at `/api/docs`.
- SQLAlchemy with MySQL 8.4 using Docker Compose; SQLite fallback for local development.
- JWT authentication and bcrypt password hashing.
- Resume text extraction with PyMuPDF and python-docx.
- Explainable matching baseline: 80% explicit skill coverage + 20% TF-IDF cosine similarity.
- Dockerfile, Docker Compose and GitHub Actions syntax-check workflow.

## Run with Docker (recommended)

Install Docker Desktop, open a terminal in this project folder and run:

```bash
docker compose up --build
```

Open:
- Dashboard: http://localhost:5000
- Swagger API: http://localhost:5000/api/docs
- Health check: http://localhost:5000/health

The compose file contains demo database credentials for local development only. Replace them and the Flask/JWT secrets before deploying anywhere public.

## Run locally with SQLite

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://localhost:5000. The local database is `ats_v2.db` in the project folder.

**Database upgrade note:** this V3 schema adds fields and tables compared with the earlier V2 starter. For a fresh demo, stop the app and remove the old local `ats_v2.db` before first run (this deletes its demo data), or use a fresh database. For an existing database with data you need to keep, create and test a proper Alembic/Flask-Migrate migration instead of deleting it. If Docker has an old database volume, back it up and use a migration; do not remove a volume containing data you need.

## Quick demo flow

1. Register an account and select **HR / Recruiter**.
2. Log in; post a job and set its maximum applications (for example, 100).
3. Open a private/incognito browser window and register as **Candidate / Job seeker**.
4. Browse jobs and apply with a sample PDF/DOCX/TXT resume.
5. Return to the recruiter session, view applications, update status and save a top candidate.
6. In the candidate session, refresh **My applications** to see the status update.

## API endpoints

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | Public | Register candidate or recruiter |
| POST | `/api/auth/login` | Public | Login and receive JWT |
| GET | `/api/me` | Logged in | Current account |
| GET | `/api/jobs` | Public | Browse jobs and remaining slots |
| POST | `/api/jobs` | Recruiter | Create a job |
| PUT | `/api/jobs/{id}` | Owning recruiter | Edit, close or reopen job |
| DELETE | `/api/jobs/{id}` | Owning recruiter | Delete if no applications; otherwise close |
| POST | `/api/jobs/{id}/apply` | Candidate | Submit resume and apply |
| GET | `/api/my/applications` | Candidate | Track own applications |
| GET | `/api/recruiter/applications` | Recruiter | Review applications; optional `job_id` filter |
| PATCH | `/api/recruiter/applications/{id}` | Owning recruiter | Update status or save shortlist entry |
| GET | `/api/recruiter/top-candidates` | Recruiter | View saved candidates |
| GET | `/api/candidates/{id}/report` | Recruiter | Download PDF report |

Use `Authorization: Bearer <token>` for protected API calls. The browser dashboard handles token use after login.

## Matching methodology and responsible use

The matching score is a heuristic: 80% job-skill coverage + 20% TF-IDF text similarity. It is **not** a trained AI hiring model and has not been validated as a predictor of job performance. It can miss equivalent skills and context. Recruiters must review resumes themselves and must not use this score as the sole basis for hiring decisions.

## Important limitations / production hardening

- No OCR for scanned/image-only PDFs.
- Recruiter self-registration is enabled for a portfolio demo; real deployments should use admin-approved recruiter accounts.
- This is a learning/portfolio project, not a production hiring platform. Add database migrations, CSRF strategy for browser sessions, rate limiting, pagination, audit logs, malware scanning, secure resume storage, retention/deletion controls, email notifications, automated tests and monitoring before production use.
- Candidate data and resumes are personal information. Use synthetic/demo data in public demonstrations and never commit real resumes, secrets, database files or uploaded files.
- The CI workflow currently checks Python compilation; it is not a complete integration test suite.

## GitHub

```bash
git init
git add .
git commit -m "Build TalentMatch ATS V3"
git branch -M main
git remote add origin YOUR_REPOSITORY_URL
git push -u origin main
```
