# EduAnalytics

### Cut at-risk learner identification from weeks of manual mark review down to minutes — for 950+ learners at a rural South African high school. Designed, built and deployed solo, and in daily institutional use.

**Automated School Administration & Academic Intelligence Desktop Application** — PySide6 · scikit-learn · FastAPI · SQLite → Supabase

---

## 📸 Screenshots

Real output from the system — the monthly written-work compliance audit,
generated from captured classwork, homework and test records across every
subject and grade.

| Written-work compliance audit | Consolidated audit output |
|---|---|
| ![Automated written-work audit report showing classwork, homework and test counts per subject for Grades 8 to 12](screenshots/audit_1.webp) | ![Consolidated audit of written work across departments](screenshots/audit_2.webp) |

> **Application UI screenshots are pending.** The desktop dashboard and login
> screens run against live learner records, so publishable captures have to be
> taken from a simulated dataset rather than production. Rather than show
> anything that is not the real system, they are left out until that is done.

> 🎥 **Demo video coming soon** — a short walkthrough of the at-risk prediction flow, from SASAMS import to generated intervention report.

---

## Author

**Dingaan Mahlatse Machethe**  
Head of STEM Department — Mahlontebe Secondary School, Limpopo, South Africa  
MSc Data Science (University of East London) | MSc Cybersecurity — Cloud Security Architecture (EC-Council University) | PGDip Data Science (Regenesys Business School)

---

## Problem → Technique → Result

### The Problem
South African public schools manage 950+ learners using manual spreadsheets, paper-based scheduling, and fragmented admin workflows. There is no early warning system for at-risk learners — teachers discover failures only after term-end marks are captured. Department of Education compliance (CAPS/Umalusi rules, curriculum coverage audits, 3-day marking compliance) is tracked on paper. School administrators spend 10+ hours/week on manual report generation.

### Techniques Used
- **Supervised ML (scikit-learn):** RandomForest classifier with 20 engineered features (subject marks, term averages, core-subject minimums, STEM/Language differentials), 5-fold stratified cross-validation, ROC-AUC evaluation, `joblib` model persistence
- **Unsupervised ML (scikit-learn):** K-Means clustering (k=5) on 11-subject feature matrix with `StandardScaler` normalization, cluster centroid analysis for STEM vs Language dominance profiling
- **NLP / LLM Integration:** 25+ named query intents with keyword pattern matching, subject alias resolution, LLM context injection from live SQLite database, multi-provider architecture (Ollama / Groq / Gemini) with shared `chat_streaming()` interface
- **Data Engineering:** SASAMS government CSV importer parsing Department of Education exports, offline-first SQLite → Supabase PostgreSQL sync engine with `bcrypt` re-hashing, `QTimer`-based 10-minute auto-sync
- **API Design:** FastAPI with Pydantic validation, `X-API-Key` middleware auth, CORS, 8 REST endpoints for analytics and predictions
- **Optimisation:** Combinatorial scheduling algorithm — 100 random simulations, multi-objective scoring, two-phase hill-climbing for exam invigilation timetables
- **DevOps:** Multi-stage Docker build (Python 3.13 slim), Docker Compose with Ollama sidecar, health checks

### The Result
- **Automated at-risk identification** for 950+ learners — RandomForest model flags learners with <40% average or core subject <30% before term-end
- **AI-generated narrative reports** for HODs and principals — 5-phase agent pipeline (Analyst → Prioritiser → Communicator → Orchestrator → Trend) produces stakeholder-specific communications
- **Trend detection** — e.g. identified Grade 11 MATH pass rate dropped 26.5 percentage points T1→T2, triggering intervention
- **10+ hours/week saved** — replaced manual spreadsheet analysis, paper-based exam scheduling, and fragmented report generation
- **Production deployment** — in active institutional use, syncing to Supabase PostgreSQL consumed by EduPortal (mahlontebe.org.za, 950+ users)

---

## What This Is

EduAnalytics is a multi-module desktop application that replaces manual spreadsheets, paper-based scheduling, and fragmented administrative workflows with an integrated, offline-first system. When internet is available, it automatically syncs learner data to a shared Supabase PostgreSQL database consumed by its sister web application, **EduPortal** (Next.js 16, deployed on Vercel at [mahlontebe.org.za](https://www.mahlontebe.org.za)).

The two systems share the same learner records via the bridge key `eaLearnerNumber` — this is not two isolated apps, but a production-grade integrated EdTech ecosystem.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Desktop UI | PySide6 (Qt6 bindings) |
| ORM | SQLAlchemy |
| Local Database | SQLite |
| Cloud Sync Target | Supabase PostgreSQL |
| ML / Clustering | scikit-learn (K-Means, Random Forest), NumPy |
| Charts | Matplotlib (embedded in UI), Chart.js (HTML reports) |
| AI / LLM | Ollama (local), Groq Cloud API, Google Gemini API — all via unified interface |
| Vision AI | Gemini Vision, Groq Llama-4 Scout |
| Reports | python-pptx (PowerPoint), print-ready HTML with `@page` CSS |
| Communications | UltraMsg WhatsApp API, Meta WhatsApp Cloud API |
| Government Integration | SASAMS CSV importer (South African DoE system) |
| Predictive ML | Random Forest classification with feature importance, model persistence |
| API Layer | FastAPI — REST endpoints for analytics, predictions, dashboard KPIs |
| Containerization | Docker + Docker Compose (multi-stage build, health checks) |

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                        EduAnalytics                          │
│                  (PySide6 + SQLite — local)                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  CAPS Engine│  │  ML Engine  │  │   AI Chat Interface │  │
│  │ (Rules)     │  │ (K-Means)   │  │   (NL → SQL → LLM)  │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  Invigilation│  │  Sync Engine│  │  Report Generators  │  │
│  │  (Scheduler) │  │  (Offline → │  │  (HTML / PPTX)      │  │
│  │              │  │   Cloud)    │  │                     │  │
│  └─────────────┘  └──────┬──────┘  └─────────────────────┘  │
│                          │                                   │
│                    ┌─────┴─────┐                             │
│                    │  SQLite   │                             │
│                    │  (local)  │                             │
│                    └─────┬─────┘                             │
└────────────────────────┼────────────────────────────────────┘
                         │ psycopg2 (when online)
                         ▼
              ┌──────────────────────┐
              │  Supabase PostgreSQL │
              │   (shared cloud DB)   │
              └──────────┬───────────┘
                         │ Prisma ORM
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                        EduPortal                           │
│              (Next.js 15 + TypeScript — web)               │
│              https://www.mahlontebe.org.za                  │
└─────────────────────────────────────────────────────────────┘
```

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the full system diagram, data flow, and sync protocol.

---

## Key Modules

### 1. CAPS / Umalusi Rules Engine
`caps_calculator.py` — A fully self-contained engine encoding South African NSC rules as typed Python classes:
- CAPS Level calculation (1–7) from percentage marks
- APS score: best 6 subjects, Life Orientation excluded
- Symbol determination (A–G)
- Pass classification: Bachelor (APS ≥ 23), Diploma (APS ≥ 19), Higher Certificate (APS ≥ 17)
- `dataclass`-based type safety with `SubjectMark`, `LearnerResult`, `Level`, `Symbol` enumerations

**Skills demonstrated:** Domain-specific rule encoding, regulatory compliance implementation, Python type safety.

---

### 2. K-Means Learner Profiling
`ml_engine.py` — Unsupervised clustering for academic pattern detection:
- K-Means clustering (k=5) on an 11-subject feature matrix per learner
- `StandardScaler` normalization before clustering (prevents high-mark subjects from dominating)
- Cluster centroid analysis to extract STEM vs Language dominance
- Rank-ordered profile labelling: *High Achiever, STEM-Dominant, Language-Dominant, Above Average, Average Performer, Needs Support, At-Risk*
- Graceful degradation: if `scikit-learn` is unavailable, returns `None` — the app continues working

**Skills demonstrated:** Unsupervised ML, feature engineering from educational data, cluster interpretation, scikit-learn pipeline design.

---

### 3. Multi-Provider LLM Architecture
`llm_connector.py` — Provider-agnostic AI interface supporting offline and cloud inference:

| Provider | Model | Mode | Cost |
|----------|-------|------|------|
| Ollama (local) | llama3.2:3b / llama3.1:8b / qwen2.5:14b | Offline, ~4GB RAM | Free |
| Groq Cloud | llama-3.3-70b-versatile / mixtral-8x7b | Online fallback | Free tier |
| Google Gemini | gemini-2.0-flash / 1.5-pro | Online fallback | Free tier |
| Groq Vision | meta-llama/llama-4-scout-17b | Image analysis | Free tier |
| Gemini Vision | gemini-2.0-flash | Image analysis | Free tier |

- All providers share the same `chat_streaming()` interface — the UI never changes when the provider changes
- Token-by-token streaming with callbacks (`on_token`, `on_done`, `on_error`)
- Vision connectors accept `image_bytes + prompt` and return structured text extraction

**Skills demonstrated:** API abstraction, provider-agnostic design, streaming HTTP with `urllib`, interface contracts, offline-first AI architecture.

---

### 4. AI Chat Interface
`chat_window.py` — NL-to-data query engine with context injection:
- Connects directly to SQLite at startup and builds a full school context summary in the system prompt
- 25+ named query intents with signal/blocker keyword pattern matching (e.g. `subj_fail`, `top_aps`, `bachelor`, `at_risk`, `gender_overall`, `learner_profile`, `aps_band`)
- Educator-to-subject mapping from real school allocation
- Subject alias resolution ("maths" → MATH, "biology" → LFSC, "physics" → PHSC)
- Matplotlib chart generation embedded in chat responses (bar charts, pie charts rendered as `QPixmap`)
- Suggested query buttons for common questions

**Skills demonstrated:** NLP pattern matching, intent classification, text-to-SQL query design, data context injection into LLM prompts, Python threading for non-blocking UI.

---

### 5. Exam Invigilation Timetable Optimizer
`exam_invigilation_window.py` — Constraint-based scheduling algorithm:
- **Simulation:** 100 independent random runs, best run selected by multi-objective score
- **Scoring function** penalises: unassigned rooms, same-day double duties, duty count spread between teachers
- **Post-processing:** Two-phase hill-climbing — Phase 1: regular-to-regular swaps only; Phase 2: deputy chief donation only if spread ≥ 2 after Phase 1
- **Constraint enforcement:** subject conflict (teacher cannot invigilate their own subject), deputy chief duty cap, pool type separation (internal / external / GET)
- **Lock mechanism:** persistent file lock (`invigilation.lock`) prevents accidental regeneration of a finalised timetable
- **Report generation:** FET timetable, GET timetable, External timetable, per-teacher personal schedule — all as print-ready A4 HTML with signatures

**Skills demonstrated:** Combinatorial optimisation, multi-objective scoring, hill-climbing search, constraint satisfaction, algorithm design under real operational constraints.

---

### 6. Cloud Data Sync — Offline-First Architecture
`sync_engine.py` — Production-grade data pipeline:
- Connectivity check before every sync attempt (socket probe to Supabase host)
- Pushes subjects, staff users, and learner marks from local SQLite to Supabase PostgreSQL
- `bcrypt` password re-hashing on sync (never sends plaintext)
- JSON state file tracks last sync timestamp
- PySide6 `QTimer` triggers auto-sync every 10 minutes in the background
- `QThread`-based sync — never blocks the UI

**Skills demonstrated:** Offline-first architecture, cloud data pipeline design, connection resilience, concurrent programming.

---

### 7. SASAMS Government Data Importer
`sasams_importer.py` — Real pipeline integration:
- Parses CSV exports from **SASAMS**, the South African Schools Administration and Management System used by the Department of Education
- Extracts year, term, grade, subject, average mark, and the full Level 1–7 learner distribution from the government's own CSV format
- Maps subject names to internal codes
- Stores them as `TermResult` records

**Why this matters:** The data flowing through EduAnalytics is not synthetic — it is imported directly from the government system that manages 950+ learners across all grades. This is a real data engineering integration.

---

### 1M. Predictive At-Risk Model — Supervised Machine Learning
`predictive_model.py` — Upgrades the unsupervised K-Means clustering with a trainable Random Forest classifier:
- **Feature engineering:** 11 subject marks + previous term average + core-subject minimum + gender + grade + counts below 30/40 + STEM/Language differential
- **Target:** at-risk defined as average < 40% OR any core subject (MATH/ENGFA/SEPHL) < 30%
- **Train/test split** with stratification, `StandardScaler` normalization
- **Cross-validation:** 5-fold StratifiedKFold with ROC-AUC scoring
- **Model persistence:** `joblib` pickle + JSON metadata (accuracy, ROC-AUC, CV mean/std, feature importance)
- **Explainability:** human-readable prediction drivers ("Average 34% below threshold", "MATH failed at 28%")
- **Graceful fallback:** rule-based heuristic if scikit-learn unavailable

**Skills demonstrated:** Supervised ML pipelines, Random Forest, cross-validation, model persistence, feature importance interpretation, ML explainability.

---

### 1N. FastAPI Data API — RESTful Analytics Layer
`api/main.py` — Production-grade FastAPI application exposing the entire analytics backend:
- `/health` — API + DB + model health status
- `/api/learners` — paginated learner list with CAPS APS/symbol calculation
- `/api/learners/at-risk` — filtered at-risk predictions with probability threshold
- `/api/subjects/performance` — SASAMS term-result aggregated stats
- `/api/predictions` — run model inference across all learners
- `/api/model/metadata` — training metrics and feature importance map
- `/api/dashboard/summary` — high-level KPIs (pass rate, weakest subject, at-risk %)
- **Authentication:** `X-API-Key` header middleware
- **CORS enabled** for web dashboard consumption
- **Pydantic models** for request/response validation

**Skills demonstrated:** REST API design, FastAPI, Pydantic data validation, middleware auth, CORS, database-driven API endpoints, separation of concerns (UI vs API layer).

---

### 1O. Docker Containerization
`Dockerfile` + `docker-compose.yml` — Multi-stage build with optional Ollama sidecar:
- **Stage 1:** Python 3.13 slim base with Qt6 + build tools
- **Stage 2:** Dependency installation layer
- **Stage 3:** Application layer with health checks
- **Compose stack:** FastAPI service (`:8000`) + Ollama LLM sidecar (`:11434`) with persistent model volume
- **Health checks:** HTTP probe on `/health` endpoint
- **Environment-driven:** all secrets via `.env`, never baked into image

**Skills demonstrated:** Multi-stage Docker builds, container orchestration, health checks, environment-based configuration, DevOps readiness.

---

### 1P. Role-Based Access Control + Authentication
`login_window.py`, `user_management_window.py`, `database.py`:
- Roles: Admin, Principal, Deputy Principal, HOD, Teacher
- `bcrypt` password hashing (PBKDF2-SHA256 fallback)
- Admin-only access to user management module
- Session-based navigation: all windows check current user role before rendering

**Skills demonstrated:** Authentication design, role-based access control, secure password storage.

---

## Additional Modules (All Built and Integrated)

| Module | File | What It Does |
|--------|------|-------------|
| Curriculum Coverage Tracker | `curriculum_coverage_window.py` | Tracks content delivery per subject, teacher, grade against ATP |
| ATP Manager | `atp_manager_window.py` | Annual Teaching Plan management and scheduling |
| Audit Capture | `audit_capture_window.py` | Monthly written work compliance audit per educator |
| 3-Day Marking Rule | `three_days_marking_window.py` | Tracks marked-script return within legislated 3-day window |
| Mark Capture | `mark_capture_window.py` | Subject mark entry per learner per term |
| Teacher Reports | `teacher_report.py` | Individual educator performance reports |
| Learner Management | `learner_management_window.py` | Full learner register with progression tracking |
| Attendance | `attendance_window.py` | Daily register capture |
| SPIP | `spip_window.py` | Intervention plan capture and generation (pass rate < 75%) |
| Calendar | `calendar_window.py` | Academic calendar with event management |
| Notifications | `notifications_window.py` | In-app notification system |
| Departmental Meeting Reports | `dept_meeting_slides.py` + `dept_meeting_html.py` | AI-generated PowerPoint + interactive HTML dashboard |
| WhatsApp Delivery | `whatsapp_sender.py` | Dual-provider WhatsApp API for PDF report delivery |
| SPIP Generator | `spip_generator.py` | Print-ready intervention plan documents |
| One-on-One Reports | `one_on_one_report.py` | Individual learner counselling documentation |

---

## What This Project Demonstrates

### Data Science & AI
- **Supervised ML:** Random Forest classification for at-risk prediction with stratified train/test split, 5-fold cross-validation, and ROC-AUC evaluation
- K-Means unsupervised clustering with feature engineering and profile labelling
- CAPS/Umalusi rules encoding as a deterministic classification engine
- NLP intent recognition with 25+ query patterns and alias resolution
- LLM context injection from live database for personalised responses
- Multi-provider AI architecture (local Ollama + Groq + Gemini) with a shared interface
- Vision AI integration (image → text extraction)
- AI-generated diagnostic reports

### Data Engineering
- SASAMS government CSV importer — real national system pipeline
- Offline-first architecture: SQLite → Supabase PostgreSQL sync engine
- Scheduled data pipeline awareness (Vercel cron in sister project)
- Audit logging at application level

### Software Engineering
- 15+ integrated modules in a single desktop application
- FastAPI REST API layer with Pydantic validation, middleware auth, and CORS
- Multi-stage Docker build with health checks and compose orchestration
- MVC pattern: UI layer (PySide6) + Core layer (business logic + DB + reporting)
- Provider-agnostic interface contracts
- Non-blocking UI: `QThread` for all I/O and AI inference
- Combinatorial optimisation algorithm with multi-objective scoring + hill-climbing
- Print-ready HTML report generation (A4 layout, `@page` CSS, embedded base64 images)
- PowerPoint generation from database data (`python-pptx`)

### Cybersecurity & Security Architecture
- `bcrypt` password hashing
- Role-based access control enforced at window level
- Session-based authentication
- Secrets management via environment variables exclusively

### Cloud Computing
- Supabase PostgreSQL as cloud data store
- Docker containerization with multi-stage builds and health checks
- FastAPI server deployment-ready with environment-driven configuration
- Connectivity-aware sync engine with auto-retry
- Environment-variable configuration for all cloud credentials

---

## Screenshots

See the [`screenshots/`](screenshots/) directory for UI previews of key modules.

---

## The Honest Context

Every line of code in both EduAnalytics and EduPortal was written by one person, while:
- Holding a full-time Head of Department position managing four subjects and six educators
- Enrolled in two simultaneous postgraduate programmes
- Running these systems on real school hardware with real learner data

The problems these systems solve are not invented case studies. They are the problems that consumed hours of manual work every week in an institution with 950+ learners and 30 educators. The software replaced those hours.

---

## Related Projects

- **[EduPortal](https://github.com/machetheDM/edu-portal-showcase)** — The sister Next.js 15 web application. Public architectural mirror of the production deployment at [mahlontebe.org.za](https://www.mahlontebe.org.za).

---

## Contact

**Dingaan Mahlatse Machethe**  
GitHub: [@machetheDM](https://github.com/machetheDM)  
LinkedIn: *available on request*  

Code, database schema, and documentation available on request for verification by technical interviewers.
