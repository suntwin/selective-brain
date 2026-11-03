"""📖 Word Power: the teacher's vocabulary list, 15 new words a day, with spaced reviews that get harder.

Her page: ✨ Today's words · 🏆 Weekly test · 📚 My words.
Parent: render_parent(kid), shown in Parent Hub -> 📖 Vocab (and sidebar -> Her Words).
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import timedelta

import pandas as pd
import streamlit as st

from sb import data, gamify as g, nav, style, vocab as vb
from sb.style import esc

CHEERS = ["Brilliant! 🌟", "Yes! ✨", "Nailed it! 💫", "Word wizard! 🪄", "Spot on! 🎯", "Super! 💖"]


def _sql_needed(e=None):
    st.warning(f"Word Power needs its tables. Papa: run `{vb.SQL_FILE}` once in Supabase → SQL Editor, then reload."
               + (f"\n\n_({e})_" if e else ""))


def _bold_word(sentence: str, word: str) -> str:
    s = esc(sentence or "")
    return re.sub(r"\b(" + re.escape(esc(word)) + r")\b", r"<b>\1</b>", s, count=1, flags=re.I)


def word_card(w: dict, big=True) -> str:
    """The learning card: word, part of speech, meaning, example, synonyms/opposites, hook, watch-out."""
    size = "2.1rem" if big else "1.4rem"
    html = (f'<div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap">'
            f'<span class="sb-title" style="font-size:{size}">{esc(w["word"])}</span>'
            f'{style.pill(w.get("pos") or "", "lav")}</div>'
            f'<div style="font-size:1.15rem;font-weight:700;margin-top:6px">{esc(w["definition"])}</div>')
    if w.get("example"):
        html += f'<div style="margin-top:8px;font-style:italic">“{_bold_word(w["example"], w["word"])}”</div>'
    bits = []
    if w.get("synonyms"):
        bits.append("🤝 <b>Similar:</b> " + esc(", ".join(w["synonyms"])))
    if w.get("antonyms"):
        bits.append("↔️ <b>Opposite:</b> " + esc(", ".join(w["antonyms"])))
    if bits:
        html += '<div class="sb-small" style="margin-top:8px">' + " &nbsp;·&nbsp; ".join(bits) + "</div>"
    if w.get("hook"):
        html += f'<div class="sb-tip" style="margin-top:8px">💡 <b>Memory hook:</b> {esc(w["hook"])}</div>'
    if w.get("confusable"):
        html += (f'<div class="sb-small" style="margin-top:6px">⚠️ Don\'t mix it up with '
                 f'<b>{esc(w["confusable"])}</b></div>')
    return html


# ====================================================================== her page
def render():
    if data.me()["role"] != "child":
        st.markdown("## 📖 Her Words")
        render_parent(data.child())
        return
    try:
        wm = vb.word_map()
        plan = vb.plan_today()
    except vb.NotReady as e:
        st.markdown("## 📖 Word Power")
        _sql_needed(e)
        return
    if not wm:
        st.markdown("## 📖 Word Power")
        style.card("📦 Your word list isn't loaded yet. Ask Papa to load it in Parent Hub → 📖 Vocab.")
        return
    prog = plan["prog"]
    sm = vb.summary(prog, len(wm))
    stk = vb.vocab_streak()
    fire = "🔥" if stk["current"] else "🌱"
    style.card(
        f'<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;align-items:center">'
        f'<div><h1>📖 Word Power</h1><div class="sb-sub">{sm["started"]} of {sm["total"]} words met · '
        f'{sm["mastered"]} mastered · {fire} {stk["current"]}-day word streak</div></div>'
        f'<div style="font-size:48px">🪄</div></div>'
        f'<div style="margin-top:10px">{style.bar(sm["started"] / max(1, sm["total"]))}</div>', "sb-hero")
    if st.session_state.pop("vb_burst", False):
        style.sparkle_burst("vocab")
    t_today, t_test, t_words = st.tabs(["✨ Today's words", "🏆 Weekly test", "📚 My words"])
    with t_today:
        _today(wm, plan)
    with t_test:
        _weekly_test(wm, prog)
    with t_words:
        _my_words(wm, prog)


# ---------------------------------------------------------------------- ✨ today
def _build_session(plan: dict, wm: dict) -> dict:
    """Study all of today's new words on one page first, then one shuffled quiz (new-word checks mixed
    with today's reviews), then a shuffled wrap-up in a different style. Wrong answers come back at the end."""
    new = [wid for wid in plan["new"] if wid in wm]
    items = [{"kind": "study", "wid": new[0], "wids": new}] if new else []
    quiz = [{"kind": "review", "wid": wid, "mode": vb.mode_for(plan["prog"][wid], wm[wid])}
            for wid in plan["due"] if wid in wm]
    quiz += [{"kind": "check", "wid": wid, "mode": "meaning"} for wid in new]
    vb._seed("quiz", g.today()).shuffle(quiz)
    items += quiz
    if new:
        wrap = list(plan["new"])
        vb._seed("wrap", g.today()).shuffle(wrap)
        items += [{"kind": "wrap", "wid": wid, "mode": "reverse"} for wid in wrap]
    return {"day": str(g.today()), "items": items, "i": 0, "ans": None, "right": 0, "asked": 0,
            "retried": [], "n_due": len(plan["due"]), "n_new": len(plan["new"])}


def _today(wm: dict, plan: dict):
    vs = st.session_state.get("vs")
    if vs and vs["day"] != str(g.today()):
        vs = st.session_state["vs"] = None
    if not vs:
        n_due, n_new = len(plan["due"]), len(plan["new"])
        if vb.done_today() and not n_due and not n_new:
            style.card('<div class="sb-title" style="font-size:1.4rem">🎉 Today\'s words are done!</div>'
                       '<div class="sb-small">Come back tomorrow for your next 15 words and your reviews. '
                       'Try the 🏆 Weekly test or browse 📚 My words.</div>')
            return
        if not n_due and not n_new:
            if plan["started_today"] or len(plan["prog"]) < len(wm):     # today's work was already done earlier
                vb.finish_day()
                style.card('<div class="sb-title" style="font-size:1.4rem">🎉 Today\'s words are done!</div>'
                           '<div class="sb-small">Come back tomorrow for your next words and reviews.</div>')
            else:
                style.card("🌈 Nothing due right now and no new words left. Amazing, you've met every word!")
            return
        mins = max(3, round((n_due * 12 + n_new * 45) / 60))
        bits = []
        if n_due:
            bits.append(f"🔁 <b>{n_due}</b> word{'s' if n_due != 1 else ''} to review")
        if n_new:
            bits.append(f"✨ <b>{n_new}</b> new word{'s' if n_new != 1 else ''}")
        note = ""
        if plan["allow"] < plan["per_day"] - plan["started_today"] and n_due > 40:
            note = (f'<div class="sb-small" style="margin-top:6px">Lots of reviews today, so only {n_new} new words. '
                    f'Reviews first keeps your words strong 💪</div>')
        style.card(f'<div class="sb-title" style="font-size:1.35rem">Today\'s words</div>'
                   f'<div style="margin-top:6px;font-size:1.1rem">{" &nbsp;+&nbsp; ".join(bits)}</div>'
                   f'<div class="sb-small" style="margin-top:4px">About {mins} minutes · study all your new words first, '
                   f'then a shuffled quiz (mixed with your reviews), then a quick wrap-up</div>{note}')
        if st.button("Let's go! 🚀", use_container_width=True, key="vb_start"):
            st.session_state.vs = _build_session(plan, wm)
            st.rerun()
        return
    _play(vs, wm, plan["prog"])


def _play(vs: dict, wm: dict, prog: dict):
    items = vs["items"]
    if vs["i"] >= len(items):
        _session_done(vs)
        return
    it = items[vs["i"]]
    w = wm.get(it["wid"])
    if not w:
        vs["i"] += 1
        st.rerun()
    step = {"review": "🔁 Review", "learn": "✨ New word", "check": "✨ Quick check", "wrap": "🎁 Wrap-up",
            "retry": "🔄 One more try", "study": "📚 Study time"}[it["kind"]]
    st.markdown(f'<div class="sb-small">{step} · {vs["i"] + 1} of {len(items)}</div>', unsafe_allow_html=True)
    st.markdown(style.bar(vs["i"] / max(1, len(items))), unsafe_allow_html=True)
    if it["kind"] == "study":
        _study(vs, wm, it)
        return
    if it["kind"] == "learn":
        style.card(word_card(w))
        if st.button("Got it! Test me 👉", use_container_width=True, key=f"vb_learn_{vs['i']}"):
            vs["i"] += 1
            st.rerun()
        return
    q = vb.make_question(w, it["mode"], wm, salt=f"{it['kind']}{vs['i']}")
    ans = vs.get("ans")
    if ans is None:
        _ask(vs, it, w, q, prog)
    else:
        _feedback(vs, it, w, q, ans, prog)


def _study(vs, wm, it):
    """All of today's new words on one page: read, say, remember. Then the shuffled quiz."""
    ws = [wm[x] for x in it.get("wids", []) if x in wm]
    n = len(ws)
    style.card(f'<div class="sb-title" style="font-size:1.4rem">📚 Study your {n} new word{"s" if n != 1 else ""}</div>'
               f'<div style="margin-top:4px;font-weight:700">Read each word, its meaning and the example. '
               f'Say them out loud. When you think you know them all, start the quiz. '
               f'The questions come in a <b>random order</b>, mixed with words from earlier days!</div>')
    names = " · ".join(esc(w["word"]) for w in ws)
    st.markdown(f'<div class="sb-small" style="margin:4px 0 10px">Today: <b>{names}</b></div>', unsafe_allow_html=True)
    cols = st.columns(2)
    for k, w in enumerate(ws):
        with cols[k % 2]:
            style.card(f'<div class="sb-small">{k + 1} of {n}</div>' + word_card(w, big=False))

    st.write("")
    if st.button("I've studied them all. Quiz me! 🎯", use_container_width=True, key="vb_study_go"):
        vs["i"] += 1
        vs["ans"] = None
        st.rerun()
    st.caption("No rush. The quiz only starts when you press the button.")


def _ask(vs, it, w, q, prog):
    i = vs["i"]
    style.card(f'<div class="sb-small">{esc(vb.MODE_LABEL.get(q["mode"], ""))}</div>')
    if q["mode"] == "spell":
        st.markdown(f"**Meaning:** {q['prompt']}")
        if q.get("sentence"):
            st.markdown(f"> {q['sentence']}")
        st.caption(f"Starts with **{q['hint']}**")
        with st.form(f"vb_spell_{i}", clear_on_submit=False):
            typed = st.text_input("Type the word", key=f"vb_typed_{i}")
            ok = st.form_submit_button("Check ✔️", use_container_width=True)
        if ok and typed.strip():
            right, close = vb.check_spelling(typed, q["answer_text"])
            _record(vs, it, w, q["mode"], right, prog, chosen=typed.strip(), close=close)
        return
    st.markdown(q["prompt"])
    for k, opt in enumerate(q["options"]):
        if st.button(opt, key=f"opt_v{i}_{k}", use_container_width=True, type="tertiary"):
            _record(vs, it, w, q["mode"], k == q["answer"], prog, chosen=opt)


def _record(vs, it, w, mode, right, prog, chosen="", close=False):
    wid = w["id"]
    leech_now = False
    if it["kind"] == "review":
        p = prog.get(wid)
        if p:
            before = bool(p.get("leech"))
            vb.answer(p, mode, right)
            leech_now = bool(p.get("leech")) and not before
    elif it["kind"] == "check":
        prog[wid] = vb.introduce(wid, right)
    else:
        vb.practice_log(wid, mode, right)
    vs["asked"] += 1
    vs["right"] += int(right)
    if not right and wid not in vs["retried"]:
        vs["retried"].append(wid)
        vs["items"].append({"kind": "retry", "wid": wid, "mode": "meaning" if mode != "meaning" else "reverse"})
    vs["ans"] = {"right": right, "chosen": chosen, "close": close, "leech": leech_now}
    st.rerun()


def _feedback(vs, it, w, q, ans, prog):
    i = vs["i"]
    if ans["right"]:
        cheer = CHEERS[(i + len(w["word"])) % len(CHEERS)]
        st.markdown(f'<div class="sb-ok">✅ {cheer}</div>', unsafe_allow_html=True)
    else:
        right_txt = q["answer_text"] if q["mode"] == "spell" else q["options"][q["answer"]]
        msg = "So close! One letter off." if ans.get("close") else "Not quite."
        st.markdown(f'<div class="sb-bad" style="background:#ffe9ee;border:2px solid #ffb3c3;border-radius:20px;'
                    f'padding:.8rem 1rem;font-weight:800">❌ {msg} You said <i>{esc(ans["chosen"])}</i>. '
                    f'The answer is <b>{esc(right_txt)}</b>. It\'ll come back so you can nail it 💪</div>',
                    unsafe_allow_html=True)
    style.card(word_card(w, big=False))
    if ans.get("leech"):
        st.info("🧩 This one is a tricky word. Write your own sentence with it. That's the best way to make it stick!")
        sent = st.text_input("My sentence", key=f"vb_leech_{i}")
        if st.button("📒 Save it to my notebook", key=f"vb_leechsave_{i}", disabled=not sent.strip()):
            vb.make_card(w, sent.strip())
            st.toast("Saved to your notebook 📒")
    if st.button("Next ▶", use_container_width=True, key=f"vb_next_{i}"):
        vs["i"] += 1
        vs["ans"] = None
        st.rerun()


def _session_done(vs):
    first = not vb.done_today()
    vb.finish_day()
    if first:
        data.award_badges(data.stats())
        st.session_state.vb_burst = True
        st.rerun()                      # so the streak in the header counts today
    acc = vs["right"] / max(1, vs["asked"])
    stk = vb.vocab_streak()
    style.card(f'<div class="sb-title" style="font-size:1.5rem">🎉 Today\'s words: done!</div>'
               f'<div style="margin-top:6px;font-size:1.1rem">✨ {vs["n_new"]} new · 🔁 {vs["n_due"]} reviewed · '
               f'🎯 {round(acc * 100)}% right</div>'
               f'<div class="sb-small" style="margin-top:6px">🔥 Word streak: {stk["current"]} day'
               f'{"s" if stk["current"] != 1 else ""}. See you tomorrow!</div>', "sb-card sb-ok")
    if st.button("Back to the start", key="vb_reset", type="tertiary"):
        st.session_state.vs = None
        st.rerun()


# ---------------------------------------------------------------------- 🏆 weekly test
def _weekly_test(wm: dict, prog: dict):
    vt = st.session_state.get("vt")
    if not vt:
        try:
            revs = vb.reviews(days=30)
        except vb.NotReady:
            revs = []
        ready, why = vb.test_ready(prog, revs)
        style.card('<div class="sb-title" style="font-size:1.3rem">🏆 Weekly word test</div>'
                   '<div class="sb-small">20 questions: this week\'s words plus some older ones, in every style '
                   '(meaning, gap-fill, synonyms, spelling). No hints until the end, just like the exam! '
                   f'+{g.XP["vocab_test"]} XP plus 1 XP per right answer.</div>')
        if not ready:
            st.caption(why)
            return
        if st.button("Start the weekly test 🏁", use_container_width=True, key="vt_start"):
            st.session_state.vt = {"items": vb.build_test(prog), "i": 0, "res": []}
            st.rerun()
        return
    items = vt["items"]
    if vt["i"] >= len(items):
        right = sum(1 for r in vt["res"] if r["right"])
        if not vt.get("paid"):
            vb.finish_test(right, len(items))
            vt["paid"] = True
            data.award_badges(data.stats())
        style.card(f'<div class="sb-title" style="font-size:1.5rem">🏆 {right} / {len(items)}</div>'
                   f'<div class="sb-small">Words you missed go back to the start of your reviews, so they\'ll '
                   f'come back tomorrow.</div>', "sb-card sb-ok")
        rows = [{"": "✅" if r["right"] else "❌", "Word": r["word"], "Style": vb.MODE_LABEL.get(r["mode"], r["mode"]),
                 "You said": r["chosen"], "Answer": r["answer"]} for r in vt["res"]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        if st.button("Done 👍", key="vt_done"):
            st.session_state.vt = None
            st.rerun()
        return
    it = items[vt["i"]]
    w = wm.get(it["wid"])
    p = prog.get(it["wid"])
    if not w or not p:
        vt["i"] += 1
        st.rerun()
    q = vb.make_question(w, it["mode"], wm, salt=f"test{vt['i']}")
    st.markdown(f'<div class="sb-small">Question {vt["i"] + 1} of {len(items)} · '
                f'{esc(vb.MODE_LABEL.get(q["mode"], ""))}</div>', unsafe_allow_html=True)
    st.markdown(style.bar(vt["i"] / len(items)), unsafe_allow_html=True)

    def done(right, chosen, answer_txt):
        vb.answer(p, q["mode"], right, test=True)
        vt["res"].append({"right": right, "word": w["word"], "mode": q["mode"], "chosen": chosen, "answer": answer_txt})
        vt["i"] += 1
        st.rerun()

    if q["mode"] == "spell":
        st.markdown(f"**Meaning:** {q['prompt']}")
        st.caption(f"Starts with **{q['hint']}**")
        with st.form(f"vt_spell_{vt['i']}"):
            typed = st.text_input("Type the word", key=f"vt_typed_{vt['i']}")
            ok = st.form_submit_button("Next ▶", use_container_width=True)
        if ok and typed.strip():
            done(vb.check_spelling(typed, q["answer_text"])[0], typed.strip(), q["answer_text"])
        return
    st.markdown(q["prompt"])
    for k, opt in enumerate(q["options"]):
        if st.button(opt, key=f"opt_t{vt['i']}_{k}", use_container_width=True, type="tertiary"):
            done(k == q["answer"], opt, q["options"][q["answer"]])


# ---------------------------------------------------------------------- 📚 my words
FILTERS = {"started": "All I've met", "tricky": "🧩 Tricky", "learning": "🌱 Learning", "strong": "💪 Strong",
           "mastered": "🏅 Mastered", "new": "⏳ Coming up"}


def _my_words(wm: dict, prog: dict):
    c1, c2 = st.columns([2, 1])
    f = c1.segmented_control("Show", list(FILTERS), format_func=FILTERS.get, default="started", key="vw_filter") or "started"
    qtxt = c2.text_input("Search", key="vw_search", placeholder="Find a word").strip().lower()
    rows = []
    for w in wm.values():
        p = prog.get(w["id"])
        stage = int(p.get("stage") or 1) if p else 0
        keep = {"started": p is not None, "tricky": bool(p and p.get("leech")), "learning": 1 <= stage <= 3,
                "strong": 4 <= stage <= 5, "mastered": stage >= 6, "new": p is None}[f]
        if keep and (not qtxt or qtxt in w["word"].lower() or qtxt in w["definition"].lower()):
            rows.append((w, p))
    if f == "started":
        rows.sort(key=lambda x: str(x[1].get("introduced_on")), reverse=True)
    st.caption(f"{len(rows)} word(s)" + (" · showing the first 60" if len(rows) > 60 else ""))
    if not rows:
        style.card("Nothing here yet. Do today's words to fill your collection ✨")
    for w, p in rows[:60]:
        stage = int(p.get("stage") or 1) if p else 0
        label = vb.STAGE_LABEL.get(stage, "⏳ Coming up")
        extra = ""
        if p:
            extra = f" · next {p.get('next_due')}" + (" · 🧩 tricky" if p.get("leech") else "")
        with st.expander(f"{w['word']} · {label}{extra}"):
            if p or f == "new":
                style.card(word_card(w, big=False))
            if p and (p.get("leech") or int(p.get("lapses") or 0) >= 2):
                sent = st.text_input("My own sentence", key=f"vw_sent_{w['id']}")
                if st.button("📒 Make a notebook card", key=f"vw_card_{w['id']}"):
                    vb.make_card(w, sent.strip())
                    st.toast("Saved to your notebook 📒")


# ====================================================================== Home card
def home_card(kid, is_child):
    try:
        wm = vb.word_map()
        if not wm:
            return
        plan = vb.plan_today(kid["id"])
        stk = vb.vocab_streak(kid["id"])
        done = vb.done_today(kid["id"])
    except Exception:
        return
    n_due, n_new = len(plan["due"]), len(plan["new"])
    if done and not n_due and not n_new:
        body = f'<div class="sb-small">✅ Done for today! 🔥 {stk["current"]}-day word streak</div>'
    else:
        body = (f'<div class="sb-small">🔁 {n_due} to review · ✨ {n_new} new · '
                f'🔥 {stk["current"]}-day streak</div>')
    style.card(f'<div class="sb-title" style="font-size:1.15rem">📖 Today\'s words</div>{body}')
    if st.button("My words 📖" if is_child else "Her words 📖", use_container_width=True, key="home_vocab"):
        nav.go("vocab")


# ====================================================================== parent
def render_parent(kid):
    try:
        wm = vb.word_map()
    except vb.NotReady as e:
        _sql_needed(e)
        return
    if not wm:
        _bank_loader(first=True)
        return
    try:
        prog = vb.progress(kid["id"])
        revs = vb.reviews(kid["id"], days=30)
    except vb.NotReady as e:
        _sql_needed(e)
        return
    sett = vb.settings()
    sm = vb.summary(prog, len(wm))
    stk = vb.vocab_streak(kid["id"])
    due = vb.due_ids(prog)
    week = [r for r in revs if vb._d(r["day"]) >= g.today() - timedelta(days=6)]
    acc = (sum(1 for r in week if r["correct"]) / len(week)) if week else None
    c = st.columns(5)
    c[0].metric(f"Words met (of {sm['total']})", sm["started"])
    c[1].metric("Mastered", sm["mastered"])
    c[2].metric("Tricky words", sm["tricky"])
    c[3].metric("Accuracy (7 days)", f"{acc * 100:.0f}%" if acc is not None else "—")
    c[4].metric("Word streak", f"{stk['current']} 🔥")
    fin = vb.finish_date(sm["not_started"], int(sett["new_per_day"]))
    st.caption(f"At {sett['new_per_day']} new words a day she meets every word by **{fin.strftime('%d %b %Y')}** · "
               f"{len(due)} review(s) due today · today's words {'✅ done' if vb.done_today(kid['id']) else 'not done yet'}")

    l, r = st.columns([1.3, 1])
    with l:
        st.markdown("**Last 14 days**")
        rows = []
        for k in range(13, -1, -1):
            d = g.today() - timedelta(days=k)
            dr = [x for x in revs if vb._d(x["day"]) == d]
            new = sum(1 for x in dr if x["mode"] == "learn")
            rev = [x for x in dr if x["mode"] not in ("learn",) and not str(x["mode"]).startswith("practice_")]
            rows.append({"Day": d.strftime("%a %d %b"), "New": new, "Reviews": len(rev),
                         "Right": f"{round(100 * sum(1 for x in rev if x['correct']) / len(rev))}%" if rev else "—"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=300)
    with r:
        st.markdown("**🧩 Tricky words** (3+ slips)")
        tricky = sorted([p for p in prog.values() if p.get("leech") or int(p.get("lapses") or 0) >= 2],
                        key=lambda p: -int(p.get("lapses") or 0))
        if not tricky:
            st.caption("None yet.")
        for p in tricky[:15]:
            w = wm.get(p["word_id"])
            if w:
                st.markdown(style.md(f"- **{w['word']}** ({p.get('lapses')} slips): {w['definition']}"))
        modes = Counter(x["mode"].replace("test_", "") for x in revs
                        if not x["correct"] and x["mode"] != "learn" and not str(x["mode"]).startswith("practice_"))
        if modes:
            st.markdown("**Where she slips (30 days)**")
            st.caption(" · ".join(f"{vb.MODE_LABEL.get(m, m)}: {n}" for m, n in modes.most_common(5)))

    st.divider()
    with st.expander("⚙️ Settings and word bank"):
        n = st.slider("New words per day", 5, 25, int(sett["new_per_day"]), key="vb_per_day")
        if st.button("Save", key="vb_save_set"):
            vb.save_settings({"new_per_day": int(n)})
            st.success("Saved.")
        st.caption("When lots of reviews are due, the app lowers new words for that day (10 when 40+ are due, "
                   "5 when 60+), so a session never gets too long.")
        st.markdown(f"**Word bank:** {len(wm)} words · "
                    f"{sum(1 for w in wm.values() if w.get('fix_note'))} definitions corrected from the teacher's list")
        _bank_loader(first=False)
        st.markdown("**🧹 Start her words again**")
        st.caption("Clears her word progress, answers, word XP, word notebook cards and word badges. "
                   "The word list and everything else stay.")
        ok = st.checkbox("Yes, clear her Word Power progress", key="vb_reset_ok")
        if st.button("Reset Word Power", disabled=not ok, key="vb_reset_go"):
            skipped = vb.reset_progress(kid["id"])
            st.session_state.pop("vs", None)
            st.session_state.pop("vt", None)
            st.success("Done. She starts fresh with today's words." +
                       (" Not cleared: " + "; ".join(skipped) if skipped else ""))


def _bank_loader(first: bool):
    bank = vb.bundled_bank()
    if first:
        st.info("📦 The word list isn't loaded yet. Load it once and she can start today.")
    if bank:
        n = len(bank.get("words") or [])
        if st.button(f"{'Load' if first else 'Reload'} the word list ({n} words) 📥", key=f"vb_load_{first}",
                     use_container_width=first):
            errs = vb.validate_bank(bank)
            if errs:
                st.error("; ".join(errs[:5]))
            else:
                with st.spinner("Loading words…"):
                    vb.load_bank(bank)
                st.success(f"Loaded {n} words.")
                st.rerun()
        st.caption(f"From the app: {bank.get('title')} ({bank.get('updated')}). Reloading keeps her progress.")
    up = st.file_uploader("…or upload a new vocab bank JSON", type=["json"], key=f"vb_up_{first}")
    if up is not None:
        import json
        try:
            b = json.loads(up.getvalue().decode("utf-8"))
        except Exception as e:
            st.error(f"Not valid JSON ({e})")
            return
        errs = vb.validate_bank(b)
        if errs:
            st.error("; ".join(errs[:5]))
        elif st.button(f"Load {len(b['words'])} words", key=f"vb_upload_go_{first}"):
            vb.load_bank(b)
            st.success("Loaded.")
            st.rerun()
