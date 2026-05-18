# EduAnalytics Architecture

This document describes the system architecture, data flow, and integration design of the EduAnalytics + EduPortal ecosystem.

---

## System Context

EduAnalytics is a **desktop-first, offline-capable** PySide6 application designed for a resource-constrained environment (rural South African public school with unreliable internet). It must work fully without connectivity, then opportunistically sync to the cloud when a connection becomes available.

EduPortal is the **public-facing web companion** built with Next.js 15, deployed on Vercel, reading from the same Supabase PostgreSQL database that EduAnalytics syncs into.

```
                    ┌────────────────────────────────────────┐
                    │              SCHOOL LAN               │
                    │  ┌──────────────────────────────┐    │
                    │  │      EduAnalytics Desktop     │    │
                    │  │   PySide6 + SQLite (local)    │    │
                    │  │                              │    │
                    │  │  ┌────────┐  ┌────────────┐  │    │
                    │  │  │ SQLite │  │ SyncEngine │  │    │
                    │  │  │ (local)│  │ (QThread)  │  │    │
                    │  │  └───┬────┘  └──────┬─────┘  │    │
                    │  └──────┼──────────────┼────────┘    │
                    │         │              │             │
                    │         │         ┌────┴────┐        │
                    │         │         │Internet?│        │
                    │         │         └───┬─────┘        │
                    │         │             │            │
                    │         │      ┌──────┴──────┐      │
                    │         │      │   Supabase  │      │
                    │         │      │ PostgreSQL  │      │
                    │         │      └──────┬──────┘      │
                    │         │             │            │
                    │         │      ┌──────┴──────┐      │
                    │         │      │   EduPortal │      │
                    │         │      │  (Vercel)   │      │
                    │         │      └─────────────┘      │
                    │         │                           │
                    │  ┌──────┴──────┐                    │
                    │  │  WhatsApp   │                    │
                    │  │   APIs      │                    │
                    │  └─────────────┘                    │
                    │                                     │
                    │  ┌─────────────┐                    │
                    │  │   FastAPI   │                    │
                    │  │  (:8000)    │                    │
                    │  │  (Docker)   │                    │
                    │  └──────┬──────┘                    │
                    │         │                           │
                    │  ┌──────┴──────┐                    │
                    │  │  SQLAlchemy │                    │
                    │  │  (ORM)      │                    │
                    │  └──────┬──────┘                    │
                    │         │                           │
                    │  ┌──────┴──────┐                    │
                    │  │   SQLite    │                    │
                    │  │  (local)    │                    │
                    │  └─────────────┘                    │
                    └────────────────────────────────────────┘
```

## Detailed System Architecture (Mermaid)

```mermaid
graph TB
    classDef edgeDevice fill:#e1f5fe,stroke:#0288d1,stroke-width:2px,color:#01579b
    classDef localEngine fill:#fff3e0,stroke:#f57c00,stroke-width:2px,color:#e65100
    classDef cloudDB fill:#e8f5e9,stroke:#388e3c,stroke-width:2px,color:#1b5a20
    classDef cloudEdge fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px,color:#4a148c
    classDef communications fill:#ffebee,stroke:#d32f2f,stroke-width:2px,color:#b71c1c

    subgraph Local_Desktop_App [EduAnalytics Client Environment]
        A[Local Operator UI <br> PySide6 Desktop Interface]:::edgeDevice
        B[(Local Database <br> SQLite Relational Storage)]:::edgeDevice

        subgraph Local_Compute_Engines [Local Analytical & Operational Processing]
            C1[Regulatory Engine <br> caps_calculator.py]:::localEngine
            C2[Data Pipeline ETL <br> sasams_importer.py]:::localEngine
            C3[Unsupervised ML <br> ml_engine.py / K-Means]:::localEngine
            C4[Scheduling Engine <br> Hill-Climbing Optimization]:::localEngine
        end
    end

    D[Sync Engine Daemon <br> Non-Blocking QThread Scheduler]:::localEngine

    subgraph Cloud_Backend_Infrastructure [Enterprise Cloud Matrix]
        E[(Supabase Managed Cloud DB <br> PostgreSQL Cluster)]:::cloudDB

        subgraph Vercel_Edge_Runtime [Vercel Hosting & Serverless Edge Computing]
            F[Next.js 15 Web Frontend <br> mahlontebe.org.za App Router]:::cloudEdge
            G[Middleware Security Grid <br> NextAuth.js v5 Stateless JWT]:::cloudEdge
            H[Automated Cron Scheduler <br> vercel.json Trigger Loops]:::cloudEdge
            I[Context-Injected API Router <br> RESTful Text-to-SQL RAG Engine]:::cloudEdge
        end
    end

    subgraph External_Integrations_Layer [Distributed Communication & AI Providers]
        J1[Meta WhatsApp Cloud API <br> Async Message Queue]:::communications
        J2[Google Gmail API <br> Document Delivery Gateway]:::communications
        K1[Local Offline Models <br> Ollama Qwen / Llama 3.2]:::localEngine
        K2[Cloud Failover Gateways <br> Groq / Gemini APIs]:::cloudEdge
    end

    A <-->|SQL Real-Time Transactions| B
    B <-->|Type-Safe NSC Enforcements| C1
    C2 -->|Sanitized Government Ingests| B
    B <-->|StandardScaler Dataset Vectors| C3
    B <-->|Combinatorial Constrained Inputs| C4

    B ==>|Tracks Relational Delta State via eaLearnerNumber| D
    D ==>|Secure bcrypt Transport over Sockets every 10 min| E

    E <-->|Prisma ORM Secure Relations: 18 Data Models| F
    G -->|Obfuscated Route Redirect Filtering| F
    H -->|Daily Midnight Automation Triggers| E
    I <-->|Persistent DB-Level Rate Limiting: ChatUsage| E

    I <-->|User Session Context Assembly| K1
    I <-->|Network Failover Target Intercepts| K2
    F -->|Event-Driven Automation Commands| J1
    F -->|PDF Performance Diagnostics Delivery| J2
```

---

## Data Flow: The Sync Bridge

The bridge between EduAnalytics (local) and EduPortal (cloud) is the **SyncEngine**, triggered automatically every 10 minutes when the school has internet access.

### Sync Protocol

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   EduAnalytics  │     │   SyncEngine    │     │   Supabase DB   │
│    (SQLite)     │────▶│   (QThread)     │────▶│  (PostgreSQL)   │
│                 │     │                 │     │                 │
│  • subjects     │     │  1. Check       │     │  • "Subject"     │
│  • staff/users  │     │     _is_online()│     │  • "User"        │
│  • marks        │     │                 │     │  • "Mark"        │
│                 │     │  2. Connect     │     │                 │
│  bridge key:    │     │     psycopg2    │     │  bridge key:    │
│  learner_number │     │                 │     │  eaLearnerNumber│
└─────────────────┘     │  3. Upsert      │     └─────────────────┘
                        │     staff       │              │
                        │     subjects    │              │
                        │     marks       │              ▼
                        │                 │     ┌─────────────────┐
                        │  4. Save state  │     │   EduPortal     │
                        │     (timestamp) │     │   (Next.js 15)  │
                        └─────────────────┘     └─────────────────┘
```

### Bridge Key: `eaLearnerNumber`

Every learner in EduAnalytics has a `learner_number` field. EduPortal's `Learner` model has a corresponding `eaLearnerNumber` column. This is the only join key required to link a learner's marks, attendance, and predictions across both systems.

- **EduAnalytics** creates and owns the learner number (typically the government-issued EMIS number).
- **EduPortal** receives it during sync and uses it for all subsequent lookups.
- **No duplication:** if a mark already exists for a given `(learnerId, subjectId, term, year)` tuple, the sync skips it.

---

## EduAnalytics Internal Architecture

### Layer Model

```
┌─────────────────────────────────────────────────────────────┐
│                         UI Layer                            │
│   PySide6 Widgets — 25+ windows, dark-themed, responsive    │
│   • login_window.py          • main_window.py               │
│   • dashboard_window.py      • chat_window.py               │
│   • exam_invigilation_window.py • mark_capture_window.py    │
│   • curriculum_coverage_window.py • audit_capture_window.py │
│   • ... and 18 more                                         │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       Core / Business Layer                 │
│   ┌─────────────┐ ┌─────────────┐ ┌─────────────────────┐  │
│   │ caps_calculator│ ml_engine   │ llm_connector       │  │
│   │ sync_engine   │ sasams_importer│ report_builder     │  │
│   │ teacher_report│ spip_generator │ dept_meeting_*    │  │
│   └─────────────┘ └─────────────┘ └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       Data Access Layer                       │
│   SQLAlchemy ORM + SQLite                                    │
│   • Learner, Subject, Mark, AcademicTerm, User, etc.         │
│   • bcrypt password hashing                                  │
│   • Session-per-request pattern                              │
└─────────────────────────────────────────────────────────────┘
```

### Concurrency Model

All I/O and AI inference runs in background threads to keep the PySide6 UI responsive:

| Operation | Threading Strategy |
|-----------|-------------------|
| Cloud sync | `QThread` (SyncWorker) |
| AI chat response | `QThread` streaming tokens to UI via signals |
| LLM inference (Ollama) | Blocking HTTP inside `QThread`, callbacks emit tokens |
| Report generation | `QThread` for HTML/PPTX rendering |
| WhatsApp sending | Background thread with mini-batch staging |
| Database queries | Main thread (SQLite is file-locked, fast enough) |

### Offline-First Design Decisions

1. **SQLite is the source of truth.** All CRUD operations write to local SQLite first.
2. **Sync is additive, not destructive.** Marks are only inserted if they don't already exist in Supabase.
3. **Staff sync includes bcrypt re-hashing.** EduAnalytics stores PBKDF2-SHA256 hashes. During sync, plaintext passwords (stored for this purpose only) are re-hashed with bcrypt for EduPortal's NextAuth.js compatibility. Plaintext is never transmitted over the wire — the sync runs on the same machine that hosts both databases conceptually.
4. **Graceful degradation everywhere.** If `scikit-learn` is missing, ML features return `None`. If `psycopg2` is missing, sync is disabled. If Ollama is offline, chat falls back to Groq or Gemini.

---

## Security Architecture

### Authentication

```
┌─────────────┐     ┌─────────────┐     ┌─────────────────────┐
│  Login Form │────▶│ authenticate│────▶│ PBKDF2-SHA256 hash  │
│  (PySide6)  │     │  (database) │     │  + salt verification │
└─────────────┘     └─────────────┘     └─────────────────────┘
                                                    │
                                                    ▼
                                           ┌─────────────────┐
                                           │  User object    │
                                           │  (detached)     │
                                           │  role: Admin/   │
                                           │  HOD/Teacher/   │
                                           │  Principal/     │
                                           │  Deputy         │
                                           └─────────────────┘
```

### Role-Based Access Control

| Role | Permissions |
|------|------------|
| Admin | Full access including user management |
| Principal | Read all data, sign off on reports |
| Deputy | Read all data, deputy chief invigilation cap |
| HOD | Department-level analytics, audit capture, SPIP generation |
| Teacher | Own subject marks, own class reports, mark capture |

Every window checks `current_user.role` before rendering sensitive controls. Admin-only modules (User Management) are completely hidden from other roles.

### Data Protection

- **Environment variables** for all API keys and database URLs — never hardcoded
- **No learner PII in sync logs** — only `eaLearnerNumber` (already pseudonymized)
- **WhatsApp credentials** loaded from `wa_config.json` (gitignored)

---

## Report Generation Pipeline

EduAnalytics produces two categories of reports:

### 1. Print-Ready HTML (A4)
- `exam_invigilation_html.py` — FET/GET timetables, per-teacher cards, sign-off blocks
- `curriculum_coverage_html.py` — ATP tracking per grade/subject
- `dept_meeting_html.py` — Interactive Chart.js dashboard for departmental meetings
- `three_days_marking_html.py` — Compliance tracking
- `spip_generator.py` — Subject Performance Intervention Plans

All HTML reports use `@page` CSS for proper A4 pagination, embedded base64 logos, and signature blocks.

### 2. PowerPoint (.pptx)
- `dept_meeting_slides.py` — Full 9-section departmental meeting presentation
- Matplotlib charts embedded directly into slides
- Automatic term detection (April/July/October pull previous term data)
- AI-generated diagnostic insights via Groq API

---

## AI Integration Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      AI Subsystem                            │
│                                                             │
│   ┌─────────────┐   ┌─────────────┐   ┌─────────────────┐│
│   │   Ollama    │   │    Groq     │   │     Gemini      ││
│   │  (local)    │   │   (cloud)   │   │    (cloud)      ││
│   │             │   │             │   │                 ││
│   │ llama3.2:3b │   │ llama-3.3   │   │ gemini-2.0-flash││
│   │ llama3.1:8b │   │ mixtral-8x7b│   │ gemini-1.5-pro  ││
│   └──────┬──────┘   └──────┬──────┘   └────────┬────────┘│
│          │                 │                    │         │
│          └─────────────────┼────────────────────┘         │
│                            │                               │
│                    ┌───────┴───────┐                     │
│                    │ chat_streaming│                     │
│                    │  (unified)    │                     │
│                    │  interface    │                     │
│                    └───────┬───────┘                     │
│                            │                               │
│                    ┌───────┴───────┐                     │
│                    │  AI Chat UI   │                     │
│                    │  (PySide6)    │                     │
│                    │  + context    │                     │
│                    │  injection    │                     │
│                    └───────────────┘                     │
└─────────────────────────────────────────────────────────────┘
```

### Context Injection Flow

1. User asks: *"How is Grade 10A doing in Mathematics?"*
2. `chat_window.py` parses intent → `subject_query` + `grade_filter`
3. Executes parameterized SQL query against SQLite
4. Formats result as structured context block
5. Injects context into system prompt
6. Sends to active LLM provider via `chat_streaming()`
7. Streams tokens back to UI in real-time

---

## External Integrations

| System | Integration File | Purpose |
|--------|-----------------|---------|
| SASAMS (DoE) | `sasams_importer.py` | Import government CSV exports |
| Supabase | `sync_engine.py` | Cloud PostgreSQL sync target |
| Ollama | `llm_connector.py` | Local LLM inference |
| Groq Cloud | `llm_connector.py` | Online LLM fallback |
| Google Gemini | `llm_connector.py` | Online LLM + Vision fallback |
| WhatsApp | `whatsapp_sender.py` | WhatsApp API (QR-based) |
| Meta Cloud API | `whatsapp_sender.py` | WhatsApp Business API |
| FastAPI | `api/main.py` | REST API for analytics + predictions |
| Docker | `Dockerfile` / `docker-compose.yml` | Containerization + Ollama sidecar |

---

## Deployment Notes

EduAnalytics runs on **Windows PCs inside the school** — no server required. Deployment process:

1. Clone repository
2. `python -m venv .venv && .venv\Scripts\activate`
3. `pip install -r requirements.txt`
4. `python main.py`

Optional cloud sync requires:
- `.env` file with `SUPABASE_DIRECT_URL`
- `psycopg2-binary` installed
- Internet connectivity

---

## Future Roadmap

- [x] **Predictive at-risk model** — Random Forest classifier with feature importance (✅ implemented)
- [x] **FastAPI data API** — RESTful endpoints for all analytics (✅ implemented)
- [x] **Docker containerization** — Multi-stage build with compose stack (✅ implemented)
- [ ] PostgreSQL native backend option (replace SQLite for multi-workstation setups)
- [ ] WebSocket real-time sync (replace 10-minute polling)
- [ ] Mobile-responsive PWA companion for teachers
- [ ] RAG chatbot — vector store (FAISS/Chroma) for school policy retrieval

---

*Last updated: May 2026*
