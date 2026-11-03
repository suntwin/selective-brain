"""Vocabulary trainer: the teacher's word list, learned 15 new words a day with spaced repetition.

Tables (supabase/007_vocab.sql):
  vocab_words     the family's word bank (a parent loads vocab/vocab_bank_*.json in Parent Hub -> Vocab)
  vocab_progress  one row per word she has started: stage, next_due, correct/wrong, lapses, leech
  vocab_reviews   one row per answer (mode, right/wrong, day)

Stages (each one tests the word a harder way):
  1 meaning   pick the meaning of the word          (new words start here, due tomorrow)
  2 reverse   see the meaning, pick the word         due 3 days after passing stage 1
  3 sentence  pick the word that fills the sentence  due 7 days later
  4 synonym   pick a synonym (or an opposite)        due 14 days later
  5 spell     type the word from its meaning         due 30 days later
  6 mastered  surprise check (any harder mode)       due 60, then 90 days later
A wrong answer sends the word back to stage 1 (due tomorrow) and counts a lapse; 3 lapses = a tricky word.
"""
from __future__ import annotations

import json
import random
import re
from datetime import date, timedelta
from pathlib import Path

from . import data, gamify as g
from .store import now_iso

SQL_FILE = "supabase/007_vocab.sql"
BANK_DIR = Path(__file__).resolve().parent.parent / "vocab"

DEFAULT_NEW_PER_DAY = 15
GAP = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30, 6: 60}       # days until the next review once a word reaches a stage
MASTERED_GAP = 90                                     # a mastered word that passes again
STAGE_MODE = {1: "meaning", 2: "reverse", 3: "sentence", 4: "synonym", 5: "spell"}
STAGE_LABEL = {1: "🌱 Just met", 2: "🌿 Growing", 3: "🌳 Getting there", 4: "💪 Strong", 5: "✍️ Spelling",
               6: "🏅 Mastered"}
MODE_LABEL = {"meaning": "What does it mean?", "reverse": "Which word fits the meaning?",
              "sentence": "Fill the gap", "synonym": "Closest in meaning", "opposite": "The opposite",
              "spell": "Spell it"}
LEECH_LAPSES = 3


class NotReady(Exception):
    """The vocab tables don't exist yet (007_vocab.sql not run)."""


def _safe(fn, *a, **k):
    try:
        return fn(*a, **k)
    except Exception as e:
        raise NotReady(str(e)) from e


def _today() -> date:
    return g.today()


def _d(x) -> date | None:
    if not x:
        return None
    if isinstance(x, date):
        return x
    return date.fromisoformat(str(x)[:10])


# ---------------------------------------------------------------- the word bank
def bundled_bank() -> dict | None:
    """The newest vocab/vocab_bank_*.json shipped with the app."""
    files = sorted(BANK_DIR.glob("vocab_bank_*.json"))
    if not files:
        return None
    return json.loads(files[-1].read_text(encoding="utf-8"))


def validate_bank(b: dict) -> list[str]:
    if not isinstance(b, dict) or b.get("kind") != "vocab_bank":
        return ["This isn't a vocab bank file (it needs \"kind\": \"vocab_bank\")."]
    errs, seen = [], set()
    for i, w in enumerate(b.get("words") or [], 1):
        for k in ("id", "word", "definition"):
            if not w.get(k):
                errs.append(f"word {i}: missing '{k}'")
        if w.get("id") in seen:
            errs.append(f"word {i}: duplicate id {w.get('id')}")
        seen.add(w.get("id"))
    if not seen:
        errs.append("no words")
    return errs


def bank_rows(bank: dict, family_id: str) -> list[dict]:
    rows = []
    for n, w in enumerate(bank["words"], 1):
        rows.append({"family_id": family_id, "id": w["id"], "word": w["word"], "pos": w.get("pos"),
                     "definition": w["definition"], "example": w.get("example"),
                     "synonyms": list(w.get("synonyms") or []), "antonyms": list(w.get("antonyms") or []),
                     "hook": w.get("hook") or "", "confusable": w.get("confusable") or "",
                     "priority": int(w.get("priority") or 2), "kid_safe": bool(w.get("kid_safe", True)),
                     "fix_note": w.get("fix_note") or "", "source_definition": w.get("source_definition") or "",
                     "ord": int(w.get("order") or n), "active": True})
    return rows


def load_bank(bank: dict):
    fam = data.me()["family_id"]
    _safe(data.store().upsert_many, "vocab_words", bank_rows(bank, fam), on_conflict="family_id,id")
    import streamlit as st
    st.session_state.pop("vocab_words_cache", None)


def words() -> list[dict]:
    """The family's active words in introduction order (cached for the session)."""
    import streamlit as st
    fam = data.me()["family_id"]
    cache = st.session_state.get("vocab_words_cache")
    if cache and cache[0] == fam:
        return cache[1]
    rows = _safe(data.store().select_all, "vocab_words", eq={"family_id": fam}, order="ord")
    rows = sorted([r for r in rows if r.get("active", True)], key=lambda r: int(r.get("ord") or 0))
    for r in rows:   # jsonb may come back as text in some setups
        for k in ("synonyms", "antonyms"):
            if isinstance(r.get(k), str):
                try:
                    r[k] = json.loads(r[k])
                except Exception:
                    r[k] = []
    if rows:
        st.session_state.vocab_words_cache = (fam, rows)
    return rows


def word_map() -> dict:
    return {w["id"]: w for w in words()}


# ---------------------------------------------------------------- settings
def settings() -> dict:
    fam = data.me()["family_id"]
    s = {"new_per_day": DEFAULT_NEW_PER_DAY}
    try:
        rows = data.store().select("insights", eq={"id": f"vocab_settings_{fam}"})
        if rows:
            s.update({k: v for k, v in (rows[0].get("data") or {}).items() if k in s})
    except Exception:
        pass
    return s


def save_settings(new: dict):
    fam = data.me()["family_id"]
    data.store().upsert("insights", {"id": f"vocab_settings_{fam}", "family_id": fam, "kind": "vocab_settings",
                                     "title": "Vocab settings", "updated": str(_today()), "data": new},
                        on_conflict="id")


# ---------------------------------------------------------------- her progress
def progress(uid=None) -> dict:
    rows = _safe(data.store().select_all, "vocab_progress", eq={"user_id": uid or data.child()["id"]})
    return {r["word_id"]: r for r in rows}


def reviews(uid=None, days: int = 60) -> list[dict]:
    since = str(_today() - timedelta(days=days))
    return _safe(data.store().select_all, "vocab_reviews", eq={"user_id": uid or data.child()["id"]},
                 gte={"day": since})


def due_ids(prog: dict) -> list[str]:
    t = _today()
    due = [p for p in prog.values() if _d(p.get("next_due")) and _d(p["next_due"]) <= t]
    due.sort(key=lambda p: (str(p.get("next_due")), int(p.get("stage") or 1)))
    return [p["word_id"] for p in due]


def new_allowance(prog: dict, n_due: int, per_day: int) -> int:
    """Today's new words: fewer when reviews pile up, so a session never gets too big."""
    if n_due > 60:
        base = min(per_day, 5)
    elif n_due > 40:
        base = min(per_day, 10)
    else:
        base = per_day
    started_today = sum(1 for p in prog.values() if _d(p.get("introduced_on")) == _today())
    return max(0, base - started_today)


def next_new_ids(prog: dict, n: int) -> list[str]:
    return [w["id"] for w in words() if w["id"] not in prog][:n]


def plan_today(uid=None) -> dict:
    prog = progress(uid)
    due = due_ids(prog)
    per_day = int(settings()["new_per_day"])
    allow = new_allowance(prog, len(due), per_day)
    started_today = sum(1 for p in prog.values() if _d(p.get("introduced_on")) == _today())
    return {"due": due, "new": next_new_ids(prog, allow), "allow": allow, "per_day": per_day,
            "started_today": started_today, "prog": prog}


# ---------------------------------------------------------------- questions
def _seed(*parts) -> random.Random:
    return random.Random("|".join(str(p) for p in parts))


def _first_syn(w) -> str | None:
    syn = [s for s in (w.get("synonyms") or []) if s and s.lower() != w["word"].lower()]
    one = [s for s in syn if " " not in s]
    return (one or syn or [None])[0]


def _pool(w: dict, wm: dict) -> list[dict]:
    same = [x for x in wm.values() if x["id"] != w["id"] and x.get("pos") == w.get("pos")]
    return same if len(same) >= 6 else [x for x in wm.values() if x["id"] != w["id"]]


def blank_sentence(w: dict) -> str | None:
    ex = w.get("example") or ""
    pat = re.compile(r"\b" + re.escape(w["word"]) + r"\b", re.I)
    if not pat.search(ex):
        return None
    return pat.sub("_____", ex, count=1)


def make_question(w: dict, mode: str, wm: dict, salt="") -> dict:
    """{mode, prompt, options, answer (index), [hint]} for MCQ modes; {mode, prompt, hint, answer_text} for spell."""
    r = _seed(w["id"], mode, _today(), salt)
    pool = _pool(w, wm)
    r.shuffle(pool)
    if mode == "sentence" and not blank_sentence(w):
        mode = "reverse"
    if mode in ("synonym", "opposite"):
        syn = _first_syn(w)
        ants = [a for a in (w.get("antonyms") or []) if a]
        if mode == "opposite" and not ants:
            mode = "synonym"
        if mode == "synonym" and not syn:
            mode = "reverse"
    if mode == "spell":
        word = w["word"]
        letters = " ".join(["_"] * len(word.replace(" ", "")))
        return {"mode": mode, "prompt": w["definition"], "hint": f"{word[0].upper()} {letters[2:]}  ({len(word)} letters)",
                "sentence": blank_sentence(w), "answer_text": word}
    if mode == "meaning":
        right = w["definition"]
        wrong = []
        for x in pool:
            if x["definition"] != right and x["definition"] not in wrong:
                wrong.append(x["definition"])
            if len(wrong) == 3:
                break
        prompt = f"What does **{w['word'].lower()}** mean?"
    elif mode in ("reverse", "sentence"):
        right = w["word"].lower()
        wrong = []
        for x in pool:
            if x["word"].lower() != right and x["word"].lower() not in wrong:
                wrong.append(x["word"].lower())
            if len(wrong) == 3:
                break
        prompt = (f"Which word means: *{w['definition']}*?" if mode == "reverse"
                  else f"Which word fills the gap?\n\n> {blank_sentence(w)}")
    elif mode == "synonym":
        right = _first_syn(w)
        avoid = {s.lower() for s in (w.get("synonyms") or []) + (w.get("antonyms") or [])} | {w["word"].lower()}
        wrong = []
        for x in pool:
            s = _first_syn(x)
            if s and s.lower() not in avoid and s not in wrong:
                wrong.append(s)
            if len(wrong) == 3:
                break
        prompt = f"Which is **closest in meaning** to **{w['word'].lower()}**?"
    else:  # opposite
        right = [a for a in w["antonyms"] if a][0]
        wrong = [s for s in (w.get("synonyms") or [])[:1]]        # a synonym is the classic trap
        avoid = {a.lower() for a in w["antonyms"]} | {w["word"].lower()} | {s.lower() for s in wrong}
        for x in pool:
            s = _first_syn(x)
            if s and s.lower() not in avoid and s not in wrong:
                wrong.append(s)
            if len(wrong) == 3:
                break
        prompt = f"Which is the **opposite** of **{w['word'].lower()}**?"
    opts = [right] + wrong[:3]
    r.shuffle(opts)
    return {"mode": mode, "prompt": prompt, "options": opts, "answer": opts.index(right)}


def mode_for(p: dict | None, w: dict, salt="") -> str:
    stage = int((p or {}).get("stage") or 1)
    if stage >= 6:
        return _seed(w["id"], "mastered", _today(), salt).choice(["reverse", "sentence", "synonym", "opposite", "spell"])
    mode = STAGE_MODE.get(stage, "meaning")
    if mode == "synonym" and (w.get("antonyms") or []) and _seed(w["id"], "opp", _today()).random() < 0.4:
        mode = "opposite"
    return mode


def check_spelling(given: str, word: str) -> tuple[bool, bool]:
    """(right, close): close = one letter off."""
    a, b = (given or "").strip().lower(), word.strip().lower()
    if a == b:
        return True, False
    return False, _lev(a, b) <= 1


def _lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


# ---------------------------------------------------------------- writes
def _log(word_id: str, mode: str, correct: bool):
    data.store().insert("vocab_reviews", {"user_id": data.me()["id"], "word_id": word_id, "mode": mode,
                                          "correct": bool(correct), "day": str(_today())})


def introduce(word_id: str, correct: bool) -> dict:
    """A new word met today: starts at stage 1, first review tomorrow."""
    row = {"user_id": data.me()["id"], "word_id": word_id, "stage": 1,
           "next_due": str(_today() + timedelta(days=GAP[1])), "introduced_on": str(_today()),
           "correct": int(bool(correct)), "wrong": int(not correct), "lapses": 0, "leech": False,
           "last_seen": now_iso()}
    _safe(data.store().upsert, "vocab_progress", row, on_conflict="user_id,word_id")
    _log(word_id, "learn", correct)
    if correct:
        data.add_xp(g.XP["vocab_new"], "Vocab: learned a new word")
    return row


def answer(p: dict, mode: str, correct: bool, test=False) -> dict:
    """A review (or weekly-test) answer: move the word up a stage, or back to stage 1."""
    stage = int(p.get("stage") or 1)
    f = {"last_seen": now_iso(), "correct": int(p.get("correct") or 0) + int(bool(correct)),
         "wrong": int(p.get("wrong") or 0) + int(not correct)}
    if correct and not test:
        if stage >= 6:
            f.update({"stage": 6, "next_due": str(_today() + timedelta(days=MASTERED_GAP))})
        else:
            ns = stage + 1
            f.update({"stage": ns, "next_due": str(_today() + timedelta(days=GAP[ns]))})
    elif not correct:
        lapses = int(p.get("lapses") or 0) + 1
        f.update({"stage": 1, "next_due": str(_today() + timedelta(days=1)), "lapses": lapses,
                  "leech": lapses >= LEECH_LAPSES})
    _safe(data.store().update, "vocab_progress", {"user_id": p["user_id"], "word_id": p["word_id"]}, f)
    p.update(f)
    _log(p["word_id"], ("test_" if test else "") + mode, correct)
    if correct:
        data.add_xp(g.XP["vocab_spell"] if mode == "spell" else g.XP["vocab_review"],
                    "Vocab: spelled a word" if mode == "spell" else "Vocab: remembered a word")
    return p


def practice_log(word_id: str, mode: str, correct: bool):
    """Extra goes inside a session (wrap-up, retry): logged and rewarded lightly, no stage change."""
    _log(word_id, "practice_" + mode, correct)
    if correct:
        data.add_xp(g.XP["vocab_practice"], "Vocab: practice")


DONE_REASON = "Vocab: today's words done"
TEST_REASON = "Vocab: weekly word test"


def done_today(uid=None) -> bool:
    t = _today()
    return any(e["reason"] == DONE_REASON and g.to_local_date(e.get("created_at")) == t
               for e in data.xp_events(uid))


def finish_day():
    if not done_today():
        data.add_xp(g.XP["vocab_day"], DONE_REASON)


def vocab_streak(uid=None) -> dict:
    days = {g.to_local_date(e.get("created_at")) for e in data.xp_events(uid) if e["reason"] == DONE_REASON}
    t = _today()
    d = t if t in days else t - timedelta(days=1)
    cur = 0
    while d in days:
        cur += 1
        d -= timedelta(days=1)
    best, run = 0, 0
    if days:
        x, hi = min(days), max(days)
        while x <= hi:
            run = run + 1 if x in days else 0
            best = max(best, run)
            x += timedelta(days=1)
    return {"current": cur, "best": max(best, cur), "done_today": t in days}


# ---------------------------------------------------------------- weekly test
def last_test_day(revs: list[dict]) -> date | None:
    days = [_d(r["day"]) for r in revs if str(r.get("mode", "")).startswith("test_")]
    return max(days) if days else None


def test_ready(prog: dict, revs: list[dict]) -> tuple[bool, str]:
    if len(prog) < 20:
        return False, f"The weekly test opens once you've met 20 words ({len(prog)} so far)."
    last = last_test_day(revs)
    if last and (_today() - last).days < 7:
        nxt = last + timedelta(days=7)
        return False, f"Next weekly test opens on {nxt.strftime('%a %d %b')}."
    return True, ""


def build_test(prog: dict, n: int = 20) -> list[dict]:
    """This week's words first, then older words she has started, in mixed modes."""
    t = _today()
    r = _seed("test", t)
    recent = [p for p in prog.values() if _d(p.get("introduced_on")) and (t - _d(p["introduced_on"])).days <= 7]
    older = [p for p in prog.values() if p not in recent]
    r.shuffle(recent)
    r.shuffle(older)
    pick = recent[:15]
    pick += older[: n - len(pick)]
    if len(pick) < n:
        pick += recent[15:15 + n - len(pick)]
    modes = ["meaning", "reverse", "sentence", "synonym", "spell"]
    return [{"wid": p["word_id"], "mode": modes[i % len(modes)]} for i, p in enumerate(pick)]


def finish_test(n_right: int, n: int):
    data.add_xp(g.XP["vocab_test"] + n_right, TEST_REASON + f" ({n_right}/{n})")


# ---------------------------------------------------------------- notebook
def reset_progress(uid: str) -> list[str]:
    """Parent: clear one child's Word Power progress (word list stays). Returns parts that couldn't be cleared."""
    st_ = data.store()
    skipped = []
    _safe(st_.delete, "vocab_progress", {"user_id": uid})
    _safe(st_.delete, "vocab_reviews", {"user_id": uid})
    try:    # needs 002_parent_reset.sql for a parent to delete her rows
        for e in data.xp_events(uid):
            if str(e.get("reason", "")).startswith("Vocab:"):
                st_.delete("xp_events", {"id": e["id"]})
        for c in data.notebook(uid):
            if str(c.get("source") or "").startswith("vocab:"):
                st_.delete("notebook", {"id": c["id"]})
        for k in list(data.badges(uid)):
            if k.startswith("vocab"):
                st_.delete("badges", {"user_id": uid, "badge_key": k})
    except Exception:
        skipped.append("XP, notebook cards and badges (run supabase/002_parent_reset.sql to allow this)")
    return skipped


def make_card(w: dict, my_sentence: str = ""):
    data.store().insert("notebook", {
        "user_id": data.me()["id"], "kind": "pattern", "topic": "Verbal_Vocabulary",
        "title": f"📖 {w['word']}", "technique": f"{w['definition']}" + (f" · Hook: {w['hook']}" if w.get("hook") else ""),
        "my_fix": my_sentence or (w.get("example") or ""), "question": {"stem": w.get("example") or "", "type": "vocab"},
        "source": f"vocab:{w['id']}", "box": 0, "next_review": str(_today()), "reviews": 0, "mastered": False})
    data.add_xp(g.XP["technique_added"], "Made a notebook card")


# ---------------------------------------------------------------- stats
def summary(prog: dict, total: int) -> dict:
    stages = [int(p.get("stage") or 1) for p in prog.values()]
    return {"total": total, "started": len(prog), "growing": sum(1 for s in stages if 2 <= s <= 3),
            "strong": sum(1 for s in stages if 4 <= s <= 5), "mastered": sum(1 for s in stages if s >= 6),
            "tricky": sum(1 for p in prog.values() if p.get("leech")),
            "not_started": max(0, total - len(prog))}


def finish_date(not_started: int, per_day: int) -> date:
    return _today() + timedelta(days=-(-not_started // max(1, per_day)))


def safe_stats(uid) -> dict:
    """For badges: words past their first review, words mastered, the vocab streak."""
    try:
        prog = progress(uid)
    except NotReady:
        return {"vocab_learned": 0, "vocab_mastered": 0, "vocab_streak": 0}
    return {"vocab_learned": sum(1 for p in prog.values() if int(p.get("stage") or 1) >= 2),
            "vocab_mastered": sum(1 for p in prog.values() if int(p.get("stage") or 1) >= 6),
            "vocab_streak": vocab_streak(uid)["best"]}
