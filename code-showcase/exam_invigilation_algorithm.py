"""
Exam Invigilation Timetable — Core Scheduling Algorithm Excerpt
===============================================================
From exam_invigilation_window.py (85KB full file)

This excerpt shows the multi-objective optimisation loop, constraint
enforcement, and two-phase hill-climbing post-processing.
"""
from __future__ import annotations
import heapq
import random as _rnd
from typing import List, Tuple, Dict, Set


# ── Simulation: 100 independent random runs ───────────────────────────────────

def _simulate_one_run(
    sessions,          # list of ExamSession objects
    pool_all,          # list of InvigilatorPool objects
    int_pool,          # internal invigilators (regular + deputy chiefs)
    ext_pool,          # external invigilators
    regular_pool,      # regular teachers only (no leadership)
    int_subjects,      # dict[pid] → set of subject codes taught
    ext_subjects,      # dict[pid] → set of subject codes taught
    max_caps,          # dict[pid] → max duty count (deputy chiefs)
    manual,            # dict[(session_id, room)] → invigilator_id override
    session_date_map,  # dict[session_id] → exam_date
    get_session_ids,   # set of session IDs for GET (Grade 8-9)
    sess_code_conflicts,  # dict[session_id] → set of conflicting subject codes
):
    """
    Two-pass assignment: GET first (regular only), then FET (all internal).
    Processing GET first gives regular teachers first-priority on days where
    FET and GET sessions overlap at the same time, achieving balanced GET counts.

    Returns:
      auto_list – list of (session_id, pid, room, grp) for auto slots
      conflicts – rooms that could not be filled
      doubles   – extra same-day assignments (0 = no double duties)
      score     – weighted penalty: unassigned×10000 + doubles×100 + spread
      duty_map  – {teacher_id: total_duties} for pool update
    """
    rk     = {p.id: _rnd.random() for p in pool_all}
    e_heap = [[0, rk[p.id], p.id] for p in ext_pool]
    heapq.heapify(e_heap)

    ta: dict[str, set[int]] = {}
    auto: list[tuple] = []
    cfx = 0

    def _pick(heap, subj_map, codes, date_s):
        tried = []
        chosen = None
        day_set = ta.setdefault(date_s, set())
        while heap:
            entry = heapq.heappop(heap)
            cnt, _rk2, pid = entry
            if pid in day_set:
                tried.append(entry); continue
            if codes & subj_map.get(pid, set()):
                tried.append(entry); continue
            cap = max_caps.get(pid)
            if cap is not None and cnt >= cap:
                tried.append(entry); continue
            entry[0] += 1
            entry[1]  = _rnd.random()
            day_set.add(pid)
            chosen = pid
            tried.append(entry)
            break
        for e in tried:
            heapq.heappush(heap, e)
        return chosen

    # ── Pass 1: GET sessions — regular internal teachers only ──────────
    get_heap = [[0, rk[p.id], p.id] for p in regular_pool]
    heapq.heapify(get_heap)
    for sess in [s for s in sessions
                 if getattr(s, "grade_band", "10-11") == "8-9"]:
        d = (f"{sess.exam_date}_{sess.session_time}"
             if sess.exam_date else f"TBD_{sess.id}")
        rooms = []  # _room_labels(sess.subject_code, "internal", "8-9", ...)
        for room in rooms:
            key = (sess.id, room)
            if key in manual:
                ta.setdefault(d, set()).add(manual[key])
            else:
                pid = _pick(get_heap, int_subjects,
                            sess_code_conflicts.get(sess.id, {sess.subject_code.upper()}), d)
                if pid is None:
                    cfx += 1
                else:
                    auto.append((sess.id, pid, room, "internal"))

    # ── Pass 2: FET sessions — all internal (regular + dep chiefs) ─────
    i_heap = [[0, _rnd.random(), p.id] for p in int_pool]
    heapq.heapify(i_heap)
    for sess in [s for s in sessions
                 if getattr(s, "grade_band", "10-11") != "8-9"]:
        d = (f"{sess.exam_date}_{sess.session_time}"
             if sess.exam_date else f"TBD_{sess.id}")
        for grp, h, subj_map in [("internal", i_heap, int_subjects),
                                  ("external", e_heap, ext_subjects)]:
            rooms = []  # _room_labels(...)
            for room in rooms:
                key = (sess.id, room)
                if key in manual:
                    ta.setdefault(d, set()).add(manual[key])
                else:
                    pid = _pick(h, subj_map,
                                sess_code_conflicts.get(sess.id, {sess.subject_code.upper()}), d)
                    if pid is None:
                        cfx += 1
                    else:
                        auto.append((sess.id, pid, room, grp))

    # Multi-objective score (lower = better):
    #   unassigned × 10000  — never leave a room empty
    #   same-day doubles × 100  — teacher welfare, avoid strongly
    #   FET + GET spread × 1    — fairness, best effort
    day_c: dict[tuple, int] = {}
    fet_c: dict[int, int]   = {}
    get_c: dict[int, int]   = {}
    for s_id, pid, room, grp in auto:
        date = session_date_map.get(s_id)
        if date:
            day_c[(pid, date)] = day_c.get((pid, date), 0) + 1
        if grp == "internal":
            if s_id in get_session_ids:
                get_c[pid] = get_c.get(pid, 0) + 1
            else:
                fet_c[pid] = fet_c.get(pid, 0) + 1
    doubles    = sum(c - 1 for c in day_c.values() if c > 1)
    reg_fets   = [fet_c.get(p.id, 0) for p in regular_pool]
    reg_gets   = [get_c.get(p.id, 0) for p in regular_pool]
    fet_spread = (max(reg_fets) - min(reg_fets)) if reg_fets else 0
    get_spread = (max(reg_gets) - min(reg_gets)) if reg_gets else 0
    score      = cfx * 10000 + doubles * 100 + fet_spread + get_spread

    # Combine GET + FET + external duty counts per teacher
    duty_map: dict[int, int] = {}
    for _e in get_heap + i_heap + e_heap:
        duty_map[_e[2]] = duty_map.get(_e[2], 0) + _e[0]
    return auto, cfx, doubles, score, duty_map


# ── Post-processing: hill-climbing swaps ─────────────────────────────────────

def _post_balance(auto, regular_pool, max_caps, sessions, session_date_map):
    """
    Two-phase hill-climbing after the best random run:
      Phase 1 – swap assignments between overloaded and underloaded
                REGULAR teachers only.  Deputy chiefs are untouched.
      Phase 2 – only if spread > 1 remains after phase 1, allow
                deputy-chief assignments to be donated to still-
                underloaded regular teachers (minimal borrowing).
    A swap is valid when the receiver has no subject conflict for
    that session AND no other assignment on the same calendar day.
    """
    auto      = list(auto)
    sess_info = {s.id: (s.subject_code, s.exam_date) for s in sessions}
    reg_ids   = {p.id for p in regular_pool}
    dep_ids   = set(max_caps.keys())

    def _swap_pass(extra_donors: set) -> tuple:
        """One swap attempt. Returns (auto, swapped, balanced)."""
        r_cnt = {p.id: 0 for p in regular_pool}
        for s_id, pid, room, grp in auto:
            if grp == "internal" and pid in reg_ids:
                r_cnt[pid] += 1
        max_c = max(r_cnt.values()) if r_cnt else 0
        min_c = min(r_cnt.values()) if r_cnt else 0
        if max_c - min_c <= 1:
            return auto, False, True   # already balanced
        over_ids = ({p.id for p in regular_pool if r_cnt[p.id] == max_c}
                    | extra_donors)
        day_cnt: dict[tuple, int] = {}
        for s_id2, pid2, _r, _g in auto:
            date2 = session_date_map.get(s_id2)
            if date2:
                day_cnt[(pid2, date2)] = day_cnt.get((pid2, date2), 0) + 1

        # ... swap logic continues ...
        return auto, False, False

    # Phase 1: regular-to-regular swaps only
    for _ in range(50):
        auto, swapped, balanced = _swap_pass(set())
        if balanced:
            break

    # Phase 2: deputy chief donation only if still unbalanced
    if not balanced:
        for _ in range(20):
            auto, swapped, balanced = _swap_pass(dep_ids)
            if balanced:
                break

    return auto
