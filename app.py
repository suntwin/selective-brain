"""Selective Brain — Siyonah's sparkly SEHS practice app."""
import streamlit as st

st.set_page_config(page_title="Selective Brain", page_icon="🦄", layout="wide",
                   initial_sidebar_state="auto")

from sb import style  # noqa: E402
from sb.store import get_store  # noqa: E402

style.apply()
store = get_store()


def login():
    st.markdown(
        '<div class="sb-hero" style="text-align:center;padding:2.2rem 1rem">'
        '<div style="font-size:64px">🦄</div><h1>Selective Brain</h1>'
        '<div class="sb-sub">Tiny daily sparkles → one giant leap in June 2027 ✨</div></div>',
        unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        if store.demo:
            st.info("Demo mode (no Supabase keys yet) — pick who's playing.")
            c1, c2 = st.columns(2)
            if c1.button("🦄 I'm Siyonah", use_container_width=True):
                st.session_state.profile = store.sign_in("siyonah@demo", "")
                st.session_state.landing = True
                st.rerun()
            if c2.button("🧭 I'm Papa", use_container_width=True, type="tertiary"):
                st.session_state.profile = store.sign_in("papa@demo", "")
                st.session_state.landing = True
                st.rerun()
            return
        with st.form("login"):
            email = st.text_input("Email")
            pw = st.text_input("Password", type="password")
            if st.form_submit_button("Let's sparkle ✨", use_container_width=True):
                try:
                    prof = store.sign_in(email.strip(), pw)
                except Exception as e:  # bad credentials etc.
                    st.error(f"Hmm, that didn't work: {e}")
                else:
                    if prof:
                        st.session_state.profile = prof
                        st.session_state.landing = True
                        st.rerun()
                    st.error("Logged in, but no profile found — run supabase/seed_family.sql.")


def logout():
    store.sign_out()
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.rerun()


if "profile" not in st.session_state or not st.session_state.profile:
    login()
    st.stop()

from views import drill, home, notebook, parent, past, routine, shop, stars, test_review, vocab  # noqa: E402

prof = st.session_state.profile
if prof["role"] == "child":
    pages = [
        st.Page(home.render, title="Home", icon="🏠", url_path="home", default=True),
        st.Page(routine.render, title="My Routine", icon="🗓️", url_path="routine"),
        st.Page(drill.render, title="Today's Drill", icon="🎯", url_path="drill"),
        st.Page(vocab.render, title="Word Power", icon="📖", url_path="vocab"),
        st.Page(past.render, title="Past drills", icon="📚", url_path="past"),
        st.Page(test_review.render, title="Test Review", icon="📝", url_path="tests"),
        st.Page(notebook.render, title="My Notebook", icon="📒", url_path="notebook"),
        st.Page(stars.render, title="My Stars", icon="🏆", url_path="stars"),
        st.Page(shop.render, title="Reward Shop", icon="🎁", url_path="shop"),
    ]
else:
    pages = [
        st.Page(parent.render, title="Parent Hub", icon="🧭", url_path="parent", default=True),
        st.Page(routine.render, title="Her Routine", icon="🗓️", url_path="routine"),
        st.Page(past.render, title="Past drills", icon="📚", url_path="past"),
        st.Page(test_review.render, title="Her Test Reviews", icon="📝", url_path="tests"),
        st.Page(vocab.render, title="Her Words", icon="📖", url_path="vocab"),
        st.Page(home.render, title="Siyonah's Home", icon="🏠", url_path="home"),
        st.Page(notebook.render, title="Her Notebook", icon="📒", url_path="notebook"),
        st.Page(stars.render, title="Her Stars", icon="🏆", url_path="stars"),
        st.Page(shop.render, title="Reward Shop", icon="🎁", url_path="shop"),
    ]

from sb import nav as _nav  # noqa: E402

_nav.PAGES.clear()
_nav.PAGES.update({p.url_path: p for p in pages})

with st.sidebar:
    st.markdown(f"### {prof.get('avatar', '🦄')} Hi, {prof['display_name']}!")
    if store.demo:
        st.caption("Demo mode · data stored locally")
nav = st.navigation(pages)
if st.session_state.pop("landing", False) and nav.url_path != pages[0].url_path:
    st.switch_page(pages[0])
with st.sidebar:
    st.divider()
    if st.button("Log out", type="tertiary", use_container_width=True):
        logout()
nav.run()
style.xp_toasts()
