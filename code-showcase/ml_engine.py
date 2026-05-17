"""
EduAnalytics ML Engine
======================
K-Means clustering for learner profiling by subject-mark patterns.

Usage:
    rows = _compute_analytics_data()["rows"]   # from DashboardWindow
    profiles = MLEngine.cluster_learners(rows)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Dict, Optional

import numpy as np

try:
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

SUBJECTS_ML = ["SEPHL", "ENGFA", "MATH", "MLIT", "AGRS",
               "LO", "PHSC", "LFSC", "GEOG", "TRSM", "HIST"]

_STEM  = {"MATH", "PHSC", "LFSC", "AGRS"}
_LANGS = {"SEPHL", "ENGFA"}

N_CLUSTERS = 5


# ── Data classes ───────────────────────────────────────────────────────────

@dataclass
class LearnerCluster:
    learner_id:     int
    name:           str
    grade:          str
    cluster_id:     int
    profile:        str
    colour:         str
    avg_mark:       float
    weakest_sub:    str
    weakest_mark:   float
    subject_marks:  Dict[str, float] = field(default_factory=dict)


@dataclass
class ClusterProfile:
    cluster_id:     int
    name:           str
    colour:         str
    count:          int
    percentage:     float
    avg_mark:       float
    centroid:       Dict[str, float] = field(default_factory=dict)
    learners:       List[LearnerCluster] = field(default_factory=list)


# ── Engine ─────────────────────────────────────────────────────────────────

class MLEngine:

    @staticmethod
    def _label_by_rank(rank: int, centroid_vec: np.ndarray) -> tuple[str, str]:
        """
        Assign a UNIQUE profile label based on performance rank (0 = best cluster).
        Ranks 1 and 3 also check STEM vs Language dominance for extra insight.
        """
        d        = dict(zip(SUBJECTS_ML, centroid_vec))
        stem_avg = float(np.mean([d[s] for s in _STEM  if s in d])) if _STEM  & d.keys() else 0
        lang_avg = float(np.mean([d[s] for s in _LANGS if s in d])) if _LANGS & d.keys() else 0
        diff     = stem_avg - lang_avg

        if rank == 0:
            return "High Achiever",      "#a6e3a1"
        if rank == 1:
            if diff >  10: return "STEM-Dominant",      "#89b4fa"
            if diff < -10: return "Language-Dominant",  "#cba6f7"
            return "Above Average",                     "#74c7ec"
        if rank == 2:
            return "Average Performer",                 "#f9e2af"
        if rank == 3:
            if diff >  10: return "STEM-Leaning",       "#89dceb"
            if diff < -10: return "Language-Leaning",   "#cba6f7"
            return "Needs Support",                     "#fab387"
        return "At-Risk",                               "#f38ba8"

    @classmethod
    def cluster_learners(cls, rows: list) -> Optional[List[ClusterProfile]]:
        """
        rows: list of dicts from _compute_analytics_data()['rows']
              each must have keys: 'learner', 'subject_marks' (dict), 'aps'
        Returns sorted list of ClusterProfile, or None if sklearn unavailable
        or too few learners.
        """
        if not SKLEARN_AVAILABLE:
            return None

        valid = [r for r in rows if r.get("subject_marks")]
        if len(valid) < N_CLUSTERS:
            return None

        # Feature matrix — one row per learner, one col per subject
        X = np.array(
            [[r["subject_marks"].get(c, 0) for c in SUBJECTS_ML] for r in valid],
            dtype=float,
        )

        scaler  = StandardScaler()
        X_sc    = scaler.fit_transform(X)
        km      = KMeans(n_clusters=N_CLUSTERS, random_state=42, n_init=10)
        labels  = km.fit_predict(X_sc)
        cents   = scaler.inverse_transform(km.cluster_centers_)   # original scale

        # Sort clusters by overall avg mark descending → rank 0=best, 4=worst → unique labels
        ranked      = sorted(range(N_CLUSTERS), key=lambda ci: float(np.mean(cents[ci])), reverse=True)
        profile_map = {ci: cls._label_by_rank(rank, cents[ci])
                       for rank, ci in enumerate(ranked)}

        # Build LearnerCluster objects
        lc_list: List[LearnerCluster] = []
        for i, row in enumerate(valid):
            l   = row["learner"]
            sm  = row["subject_marks"]
            ci  = int(labels[i])
            name_c, col_c = profile_map[ci]

            if sm:
                weakest  = min(sm, key=sm.get)
                avg      = round(sum(sm.values()) / len(sm), 1)
            else:
                weakest, avg = "—", 0.0

            lc_list.append(LearnerCluster(
                learner_id   = l.id,
                name         = l.surname,
                grade        = l.grade or "—",
                cluster_id   = ci,
                profile      = name_c,
                colour       = col_c,
                avg_mark     = avg,
                weakest_sub  = weakest,
                weakest_mark = sm.get(weakest, 0),
                subject_marks= sm,
            ))

        # Assemble ClusterProfile list
        total = len(lc_list)
        profiles: List[ClusterProfile] = []
        for ci in range(N_CLUSTERS):
            members = [lc for lc in lc_list if lc.cluster_id == ci]
            if not members:
                continue
            p_name, p_col = profile_map[ci]
            profiles.append(ClusterProfile(
                cluster_id  = ci,
                name        = p_name,
                colour      = p_col,
                count       = len(members),
                percentage  = round(len(members) / total * 100, 1),
                avg_mark    = round(sum(m.avg_mark for m in members) / len(members), 1),
                centroid    = dict(zip(SUBJECTS_ML, cents[ci])),
                learners    = members,
            ))

        profiles.sort(key=lambda p: p.avg_mark, reverse=True)
        return profiles

    @staticmethod
    def get_at_risk(profiles: List[ClusterProfile]) -> List[LearnerCluster]:
        """Return all learners in the At-Risk profile OR avg_mark < 40."""
        out = []
        for p in profiles:
            for lc in p.learners:
                if p.name == "At-Risk" or lc.avg_mark < 40:
                    if lc not in out:
                        out.append(lc)
        out.sort(key=lambda lc: lc.avg_mark)
        return out
