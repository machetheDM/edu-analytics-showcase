"""
EduAnalytics Predictive At-Risk Model
======================================
Supervised classification model that predicts learner at-risk status
using historical marks, demographics, and previous term performance.

This upgrades the unsupervised K-Means clustering with a proper
classification pipeline that can be evaluated, versioned, and persisted.

Target definition (y = 1 means at-risk):
    • Average mark across all subjects < 40%  OR
    • Any core subject (MATH, ENGFA, SEPHL) < 30%

Features engineered from the database:
    • All 11 subject marks for current term
    • Previous term average (if available)
    • Previous term core-subject minimum
    • Gender (encoded)
    • Grade level
    • Subject count with mark < 40%
    • Subject count with mark < 30%
    • STEM average vs Language average difference
"""
from __future__ import annotations

import os
import pickle
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple

import numpy as np

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score

# ── Paths ────────────────────────────────────────────────────────────────────
MODEL_DIR = Path(__file__).parent.parent.parent / "data" / "models"
MODEL_PATH = MODEL_DIR / "atrisk_model.pkl"
SCALER_PATH = MODEL_DIR / "atrisk_scaler.pkl"
METADATA_PATH = MODEL_DIR / "atrisk_metadata.json"

ALL_SUBJECTS = ["SEPHL", "ENGFA", "MATH", "MLIT", "AGRS",
                "LO", "PHSC", "LFSC", "GEOG", "TRSM", "HIST"]
_CORE_SUBJECTS = {"MATH", "ENGFA", "SEPHL"}


@dataclass
class Prediction:
    learner_id:      int
    name:            str
    grade:           str
    at_risk:         bool
    probability:     float
    confidence:      str
    top_drivers:     List[str]
    subject_marks:   Dict[str, float] = field(default_factory=dict)


@dataclass
class ModelMetadata:
    trained_at:          str
    model_type:          str
    n_samples:           int
    n_features:          int
    accuracy:            float
    roc_auc:             float
    cv_mean:             float
    cv_std:              float
    feature_names:       List[str]
    feature_importance:  Dict[str, float] = field(default_factory=dict)


class AtRiskPredictor:
    """
    Trainable supervised classifier for learner at-risk prediction.
    Falls back to rule-based heuristic if scikit-learn is unavailable.
    """

    def __init__(self):
        self.model = None
        self.scaler = None
        self.metadata = None
        self._feature_names: List[str] = []

    def train(self, force: bool = False) -> ModelMetadata:
        """Load historical data, engineer features, train, evaluate, persist."""
        if not force and MODEL_PATH.exists() and SCALER_PATH.exists():
            return self._load_model()

        X, y, learners = self._build_training_data()
        if len(X) < 30:
            raise RuntimeError(f"Need ≥30 learners with complete mark history, got {len(X)}")

        # Stratified train/test split
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.25, random_state=42, stratify=y
        )

        scaler = StandardScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s  = scaler.transform(X_test)

        clf = RandomForestClassifier(
            n_estimators=200,
            max_depth=10,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )
        clf.fit(X_train_s, y_train)

        # Evaluation
        y_pred = clf.predict(X_test_s)
        y_prob = clf.predict_proba(X_test_s)[:, 1]
        acc = float(np.mean(y_pred == y_test))
        roc = float(roc_auc_score(y_test, y_prob)) if len(set(y_test)) > 1 else 0.0

        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        cv_scores = cross_val_score(clf, scaler.transform(X), y, cv=cv, scoring="roc_auc")

        self._feature_names = self._feature_columns()
        imp = dict(zip(self._feature_names, map(float, clf.feature_importances_)))
        imp = dict(sorted(imp.items(), key=lambda kv: kv[1], reverse=True))

        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        with open(MODEL_PATH, "wb") as f:
            pickle.dump(clf, f)
        with open(SCALER_PATH, "wb") as f:
            pickle.dump(scaler, f)

        self.model = clf
        self.scaler = scaler
        self.metadata = ModelMetadata(
            trained_at=datetime.now().isoformat(),
            model_type="RandomForestClassifier",
            n_samples=len(y),
            n_features=len(self._feature_names),
            accuracy=round(acc, 4),
            roc_auc=round(roc, 4),
            cv_mean=round(float(cv_scores.mean()), 4),
            cv_std=round(float(cv_scores.std()), 4),
            feature_names=self._feature_names,
            feature_importance=imp,
        )
        self._save_metadata(self.metadata)
        return self.metadata

    def predict_all(self) -> List[Prediction]:
        """Run inference on all current-term learners."""
        if not self._ensure_loaded():
            return self._rule_based_predictions()

        X, learners = self._build_inference_data()
        if X is None or len(X) == 0:
            return []

        X_s = self.scaler.transform(X)
        probs = self.model.predict_proba(X_s)[:, 1]
        preds = (probs >= 0.5).astype(int)

        out = []
        for i, learner in enumerate(learners):
            prob = float(probs[i])
            pred = bool(preds[i])
            conf = "High" if prob <= 0.2 or prob >= 0.8 else ("Medium" if prob <= 0.35 or prob >= 0.65 else "Low")
            drivers = self._explain_instance(X[i], learner, pred, prob)
            out.append(Prediction(
                learner_id=learner["id"],
                name=learner["name"],
                grade=learner["grade"],
                at_risk=pred,
                probability=round(prob, 3),
                confidence=conf,
                top_drivers=drivers,
                subject_marks=learner.get("marks", {}),
            ))
        out.sort(key=lambda p: p.probability, reverse=True)
        return out

    # ── Internal helpers ──────────────────────────────────────────────────

    def _feature_columns(self) -> List[str]:
        return list(ALL_SUBJECTS) + [
            "prev_term_avg", "prev_core_min", "gender_m", "grade_num",
            "n_below_40", "n_below_30", "stem_avg", "lang_avg", "stem_lang_diff",
        ]

    def _build_training_data(self):
        """Load from DB → (X, y, learner_info)."""
        from app.core.database import get_session, Learner, Mark, AcademicTerm
        session = get_session()
        try:
            terms = (session.query(AcademicTerm).filter(AcademicTerm.is_active == True)
                     .order_by(AcademicTerm.year.desc(), AcademicTerm.term.desc())
                     .limit(2).all())
            current_term = terms[0] if terms else None
            prev_term = terms[1] if len(terms) > 1 else current_term
            if not current_term:
                return np.array([]), np.array([]), []

            learners = session.query(Learner).filter(Learner.is_active == True).all()
            X_rows, y_rows, info = [], [], []
            for learner in learners:
                curr = {m.subject.code: m.mark_value for m in learner.marks
                        if m.academic_term_id == current_term.id and m.mark_value is not None}
                if len(curr) < 3:
                    continue
                prev = {}
                if prev_term and prev_term.id != current_term.id:
                    prev = {m.subject.code: m.mark_value for m in learner.marks
                            if m.academic_term_id == prev_term.id and m.mark_value is not None}
                feat = self._extract_features(curr, prev, learner)
                label = self._compute_label(curr)
                X_rows.append(feat); y_rows.append(label)
                info.append({"id": learner.id, "name": learner.surname,
                             "grade": learner.grade or "—", "marks": curr})
            return np.array(X_rows, dtype=float), np.array(y_rows, dtype=int), info
        finally:
            session.close()

    def _build_inference_data(self):
        """Build feature matrix for the most recent term."""
        from app.core.database import get_session, Learner, Mark, AcademicTerm
        session = get_session()
        try:
            terms = (session.query(AcademicTerm).filter(AcademicTerm.is_active == True)
                     .order_by(AcademicTerm.year.desc(), AcademicTerm.term.desc())
                     .limit(2).all())
            current_term = terms[0] if terms else None
            prev_term = terms[1] if len(terms) > 1 else current_term
            if not current_term:
                return None, []
            learners = session.query(Learner).filter(Learner.is_active == True).all()
            X_rows, info = [], []
            for learner in learners:
                curr = {m.subject.code: m.mark_value for m in learner.marks
                        if m.academic_term_id == current_term.id and m.mark_value is not None}
                if len(curr) < 3:
                    continue
                prev = {}
                if prev_term and prev_term.id != current_term.id:
                    prev = {m.subject.code: m.mark_value for m in learner.marks
                            if m.academic_term_id == prev_term.id and m.mark_value is not None}
                feat = self._extract_features(curr, prev, learner)
                X_rows.append(feat)
                info.append({"id": learner.id, "name": learner.surname,
                             "grade": learner.grade or "—", "marks": curr})
            return np.array(X_rows, dtype=float), info
        finally:
            session.close()

    def _extract_features(self, curr, prev, learner) -> List[float]:
        subj_vals = [curr.get(s, 0.0) for s in ALL_SUBJECTS]
        prev_vals = [prev.get(s, 0.0) for s in ALL_SUBJECTS if prev.get(s) is not None]
        prev_avg = sum(prev_vals) / len(prev_vals) if prev_vals else 0.0
        prev_core = [prev.get(s, 0.0) for s in _CORE_SUBJECTS if prev.get(s) is not None]
        prev_core_min = min(prev_core) if prev_core else 0.0
        gender_m = 1 if (learner.gender or "").upper().startswith("M") else 0
        try:
            grade_num = int(str(learner.grade).replace("A", "").replace("B", "").replace("C", "").replace("D", ""))
        except Exception:
            grade_num = 10
        n_below_40 = sum(1 for v in curr.values() if v < 40)
        n_below_30 = sum(1 for v in curr.values() if v < 30)
        stem_vals = [curr.get(s, 0.0) for s in {"MATH", "PHSC", "LFSC", "AGRS"}]
        lang_vals = [curr.get(s, 0.0) for s in {"SEPHL", "ENGFA"}]
        stem_avg = sum(stem_vals) / len(stem_vals) if stem_vals else 0.0
        lang_avg = sum(lang_vals) / len(lang_vals) if lang_vals else 0.0
        return subj_vals + [prev_avg, prev_core_min, gender_m, grade_num,
                            n_below_40, n_below_30, stem_avg, lang_avg, stem_avg - lang_avg]

    def _compute_label(self, marks):
        if not marks:
            return 0
        avg = sum(marks.values()) / len(marks)
        if avg < 40:
            return 1
        for s in _CORE_SUBJECTS:
            if marks.get(s, 100) < 30:
                return 1
        return 0

    def _explain_instance(self, feat, learner, at_risk, prob):
        marks = learner.get("marks", {})
        drivers = []
        avg = sum(marks.values()) / len(marks) if marks else 0
        if avg < 40:
            drivers.append(f"Average mark {avg:.1f}% is below 40% threshold")
        for subj in _CORE_SUBJECTS:
            val = marks.get(subj)
            if val is not None and val < 30:
                drivers.append(f"Core subject {subj} failed ({val:.0f}%)")
        if not drivers:
            drivers.append("Pattern detected by model (review all subject marks)")
        return drivers[:4]

    def _ensure_loaded(self):
        if self.model is not None and self.scaler is not None:
            return True
        if MODEL_PATH.exists() and SCALER_PATH.exists():
            self._load_model()
            return True
        return False

    def _load_model(self):
        with open(MODEL_PATH, "rb") as f:
            self.model = pickle.load(f)
        with open(SCALER_PATH, "rb") as f:
            self.scaler = pickle.load(f)
        self.metadata = self._load_metadata()
        self._feature_names = self.metadata.feature_names if self.metadata else []
        return self.metadata

    def _save_metadata(self, meta):
        import json
        with open(METADATA_PATH, "w") as f:
            json.dump(meta.__dict__, f, indent=2, default=str)

    def _load_metadata(self):
        import json
        if not METADATA_PATH.exists():
            return None
        with open(METADATA_PATH) as f:
            return ModelMetadata(**json.load(f))

    def _rule_based_predictions(self):
        """Fallback when scikit-learn is unavailable."""
        from app.core.database import get_session, Learner, Mark, AcademicTerm
        session = get_session()
        try:
            current_term = (session.query(AcademicTerm)
                            .filter(AcademicTerm.is_active == True)
                            .order_by(AcademicTerm.year.desc(), AcademicTerm.term.desc())
                            .first())
            if not current_term:
                return []
            learners = session.query(Learner).filter(Learner.is_active == True).all()
            out = []
            for learner in learners:
                marks = {m.subject.code: m.mark_value for m in learner.marks
                         if m.academic_term_id == current_term.id and m.mark_value is not None}
                if len(marks) < 3:
                    continue
                avg = sum(marks.values()) / len(marks)
                at_risk = avg < 40 or any(marks.get(s, 100) < 30 for s in _CORE_SUBJECTS)
                out.append(Prediction(
                    learner_id=learner.id, name=learner.surname,
                    grade=learner.grade or "—", at_risk=at_risk,
                    probability=0.85 if at_risk else 0.15,
                    confidence="High", top_drivers=self._explain_instance(None, {"marks": marks}, at_risk, 0),
                    subject_marks=marks,
                ))
            out.sort(key=lambda p: p.probability, reverse=True)
            return out
        finally:
            session.close()
