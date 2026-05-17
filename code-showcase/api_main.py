"""
EduAnalytics FastAPI Data API
=============================
RESTful API layer that exposes learner analytics, at-risk predictions,
and subject performance metrics.

Run locally:
    uvicorn api.main:app --reload --port 8000

Endpoints:
    GET  /health                      → API + DB + model health
    GET  /api/learners                → Paginated learner list
    GET  /api/learners/at-risk        → At-risk learners (predicted)
    GET  /api/learners/{id}           → Single learner detail
    GET  /api/subjects/performance    → Subject-level aggregated stats
    GET  /api/predictions             → Run at-risk model + return all
    GET  /api/predictions/{id}        → Prediction for single learner
    GET  /api/model/metadata          → Model training metrics
    GET  /api/dashboard/summary       → High-level KPIs for dashboard

Authentication:
    Simple API key via X-API-Key header (read from .env).
"""
from __future__ import annotations

import os
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(
    title="EduAnalytics API",
    description="Data API for learner analytics, at-risk prediction, and subject performance",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)

API_KEY = os.getenv("EDUANALYTICS_API_KEY", "dev-key-change-me")


def _check_api_key(x_api_key: Optional[str] = Header(None, alias="X-API-Key")):
    if not x_api_key or x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


class HealthResponse(BaseModel):
    status: str
    database: str
    model: str
    timestamp: str


class LearnerSummary(BaseModel):
    id: int
    name: str
    grade: str
    gender: Optional[str]
    average_mark: float
    aps_score: Optional[int]
    symbol: Optional[str]


class AtRiskLearner(BaseModel):
    learner_id: int
    name: str
    grade: str
    at_risk: bool
    probability: float
    confidence: str
    top_drivers: List[str]
    subject_marks: dict


class SubjectPerformance(BaseModel):
    subject_code: str
    subject_name: str
    grade: int
    avg_mark: float
    pass_rate: float
    total_learners: int
    l1_count: int
    l2_count: int
    l3_count: int
    l4_count: int
    l5_count: int
    l6_count: int
    l7_count: int


class ModelMetadataResponse(BaseModel):
    trained_at: str
    model_type: str
    n_samples: int
    n_features: int
    accuracy: float
    roc_auc: float
    cv_mean: float
    cv_std: float
    feature_importance: dict


class DashboardSummary(BaseModel):
    total_learners: int
    total_subjects: int
    at_risk_count: int
    at_risk_percentage: float
    overall_pass_rate: float
    top_performing_subject: Optional[str]
    weakest_subject: Optional[str]
    last_updated: str


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check():
    """Return API, database, and ML model health status."""
    db_status = "ok"
    model_status = "ok"
    try:
        from app.core.database import get_session
        session = get_session()
        session.execute("SELECT 1")
        session.close()
    except Exception as exc:
        db_status = f"error: {exc}"

    try:
        from app.core.predictive_model import MODEL_PATH
        if not MODEL_PATH.exists():
            model_status = "not_trained"
    except Exception as exc:
        model_status = f"error: {exc}"

    return HealthResponse(
        status="healthy" if db_status == "ok" else "degraded",
        database=db_status,
        model=model_status,
        timestamp=datetime.now().isoformat(),
    )


@app.get("/api/learners", response_model=List[LearnerSummary], tags=["Learners"])
def list_learners(
    grade: Optional[str] = Query(None, description="Filter by grade (e.g. 10A)"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
):
    """Paginated list of all learners with current-term summary stats."""
    _check_api_key(x_api_key)
    from app.core.database import get_session, Learner, Mark, AcademicTerm
    from app.core.caps_calculator import CAPSCalculator

    session = get_session()
    try:
        current_term = (session.query(AcademicTerm)
                        .filter(AcademicTerm.is_active == True)
                        .order_by(AcademicTerm.year.desc(), AcademicTerm.term.desc())
                        .first())
        query = session.query(Learner).filter(Learner.is_active == True)
        if grade:
            query = query.filter(Learner.grade == grade)
        learners = query.offset(offset).limit(limit).all()
        out: List[LearnerSummary] = []
        for learner in learners:
            marks = {
                m.subject.code: m.mark_value
                for m in learner.marks
                if current_term and m.academic_term_id == current_term.id and m.mark_value is not None
            }
            avg = round(sum(marks.values()) / len(marks), 1) if marks else 0.0
            aps, sym = None, None
            if len(marks) >= 4:
                from app.core.caps_calculator import SubjectMark
                subjs = []
                for code, val in marks.items():
                    lvl = CAPSCalculator.calculate_level(val)
                    pts = CAPSCalculator.calculate_points(val)
                    subjs.append(SubjectMark(
                        subject_code=code, subject_name=code,
                        mark_value=val, level=lvl, points=pts,
                        exclude_from_aps=(code == "LO"),
                        is_core=(code in {"MATH", "ENGFA", "SEPHL"})
                    ))
                aps = CAPSCalculator.calculate_aps(subjs)
                sym = CAPSCalculator.calculate_symbol(avg).value
            out.append(LearnerSummary(
                id=learner.id, name=learner.surname, grade=learner.grade or "—",
                gender=learner.gender, average_mark=avg, aps_score=aps, symbol=sym,
            ))
        return out
    finally:
        session.close()


@app.get("/api/learners/at-risk", response_model=List[AtRiskLearner], tags=["Learners"])
def get_at_risk_learners(
    min_probability: float = Query(0.5, ge=0.0, le=1.0),
    limit: int = Query(100, ge=1, le=500),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
):
    """Return learners predicted as at-risk by the ML model."""
    _check_api_key(x_api_key)
    from app.core.predictive_model import AtRiskPredictor
    try:
        predictor = AtRiskPredictor()
        predictions = predictor.predict_all()
        filtered = [p for p in predictions if p.at_risk and p.probability >= min_probability][:limit]
        return [AtRiskLearner(
            learner_id=p.learner_id, name=p.name, grade=p.grade,
            at_risk=p.at_risk, probability=p.probability,
            confidence=p.confidence, top_drivers=p.top_drivers,
            subject_marks=p.subject_marks,
        ) for p in filtered]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}")


@app.get("/api/subjects/performance", response_model=List[SubjectPerformance], tags=["Subjects"])
def get_subject_performance(
    year: Optional[int] = Query(None),
    term: Optional[int] = Query(None),
    grade: Optional[int] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
):
    """Aggregated subject performance from SASAMS term results."""
    _check_api_key(x_api_key)
    from app.core.database import get_session, TermResult
    session = get_session()
    try:
        query = session.query(TermResult)
        if year: query = query.filter(TermResult.year == year)
        if term: query = query.filter(TermResult.term == term)
        if grade: query = query.filter(TermResult.grade == grade)
        results = query.order_by(TermResult.year.desc(), TermResult.term.desc()).all()
        return [SubjectPerformance(
            subject_code=r.subject, subject_name=r.subject, grade=r.grade,
            avg_mark=round(r.avg_mark, 1), pass_rate=r.pass_rate,
            total_learners=r.total_learners,
            l1_count=r.l1, l2_count=r.l2, l3_count=r.l3,
            l4_count=r.l4, l5_count=r.l5, l6_count=r.l6, l7_count=r.l7,
        ) for r in results]
    finally:
        session.close()


@app.get("/api/predictions", response_model=List[AtRiskLearner], tags=["Predictions"])
def get_all_predictions(x_api_key: Optional[str] = Header(None, alias="X-API-Key")):
    """Run the at-risk model on all current learners and return predictions."""
    _check_api_key(x_api_key)
    from app.core.predictive_model import AtRiskPredictor
    try:
        preds = AtRiskPredictor().predict_all()
        return [AtRiskLearner(
            learner_id=p.learner_id, name=p.name, grade=p.grade,
            at_risk=p.at_risk, probability=p.probability,
            confidence=p.confidence, top_drivers=p.top_drivers,
            subject_marks=p.subject_marks,
        ) for p in preds]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}")


@app.get("/api/model/metadata", response_model=ModelMetadataResponse, tags=["Model"])
def get_model_metadata(x_api_key: Optional[str] = Header(None, alias="X-API-Key")):
    """Return the ML model training metadata."""
    _check_api_key(x_api_key)
    from app.core.predictive_model import AtRiskPredictor
    meta = AtRiskPredictor().get_metadata()
    if not meta:
        raise HTTPException(status_code=404, detail="No trained model found.")
    return ModelMetadataResponse(
        trained_at=meta.trained_at, model_type=meta.model_type,
        n_samples=meta.n_samples, n_features=meta.n_features,
        accuracy=meta.accuracy, roc_auc=meta.roc_auc,
        cv_mean=meta.cv_mean, cv_std=meta.cv_std,
        feature_importance=meta.feature_importance,
    )


@app.get("/api/dashboard/summary", response_model=DashboardSummary, tags=["Dashboard"])
def get_dashboard_summary(x_api_key: Optional[str] = Header(None, alias="X-API-Key")):
    """High-level KPIs for dashboard consumption."""
    _check_api_key(x_api_key)
    from app.core.database import get_session, Learner, TermResult, AcademicTerm
    from app.core.predictive_model import AtRiskPredictor
    session = get_session()
    try:
        total_learners = session.query(Learner).filter(Learner.is_active == True).count()
        total_subjects = session.query(TermResult.subject).distinct().count()
        at_risk_count = 0
        try:
            at_risk_count = sum(1 for p in AtRiskPredictor().predict_all() if p.at_risk)
        except Exception:
            pass
        current_term = (session.query(AcademicTerm).filter(AcademicTerm.is_active == True)
                        .order_by(AcademicTerm.year.desc(), AcademicTerm.term.desc()).first())
        overall_pass, top_subj, weak_subj = 0.0, None, None
        if current_term:
            results = (session.query(TermResult)
                       .filter(TermResult.year == current_term.year, TermResult.term == current_term.term)
                       .all())
            if results:
                total_students = sum(r.total_learners for r in results)
                total_passed = sum(r.pass_count for r in results)
                overall_pass = round(total_passed / total_students * 100, 1) if total_students else 0.0
                avg_by_subj = {}
                for r in results:
                    avg_by_subj.setdefault(r.subject, []).append(r.pass_rate)
                avg = {s: sum(v) / len(v) for s, v in avg_by_subj.items()}
                if avg:
                    top_subj = max(avg, key=avg.get)
                    weak_subj = min(avg, key=avg.get)
        at_risk_pct = round(at_risk_count / total_learners * 100, 1) if total_learners else 0.0
        return DashboardSummary(
            total_learners=total_learners, total_subjects=total_subjects,
            at_risk_count=at_risk_count, at_risk_percentage=at_risk_pct,
            overall_pass_rate=overall_pass,
            top_performing_subject=top_subj, weakest_subject=weak_subj,
            last_updated=datetime.now().isoformat(),
        )
    finally:
        session.close()
