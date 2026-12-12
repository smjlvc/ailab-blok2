"""
app.py — web aplikacija Studentskog asistenta (Streamlit).

Pokretanje:  streamlit run app.py
(ako komanda nije pronađena:  python -m streamlit run app.py)

Ključna ideja Streamlita: svaki klik ponovo pokreće CIJELU skriptu od vrha.
Zato koristimo st.session_state (pamti razgovor) i @st.cache_resource (indeks se pravi jednom).
"""

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI

import rag

ROOT = Path(__file__).resolve().parent
MAX_QUESTION_CHARS = 500   # najduže dozvoljeno pitanje (zaštita od zloupotrebe)
MAX_QUESTIONS = 20         # najviše pitanja po razgovoru (kontrola troškova)

# ---------------------------------------------------------------- stranica
st.set_page_config(page_title="Asistent za volontiranje i aktivizam", page_icon="🤝")

st.markdown(
    """
<style>
.block-container { max-width: 820px; padding-top: 4.5rem; }
.zaglavlje { background: #4a1f70; border-radius: 22px; padding: 1.6rem 2rem; margin-bottom: 1rem; }
.zaglavlje h1 { color: #fff; font-size: 2.1rem; font-weight: 800; padding: 0; margin: 0 0 .6rem; }
.zaglavlje h1 span { color: #ffd166; }
.zaglavlje p { color: #efe6f7; font-size: 1.08rem; margin: 0; }
[data-testid="stSidebar"] { background: #f5f0fa; }
.st-key-prijedlozi button { background: #fff; color: #2a2233; border: 1.5px solid #ddd2e8; border-radius: 14px; min-height: 3.2rem; }
.st-key-prijedlozi button:hover { background: #fff6dc; color: #2a2233; border-color: #e0a100; }
.stChatMessage { border-radius: 18px; padding: 1rem 1.15rem; }
@media (max-width: 640px) { .zaglavlje h1 { font-size: 1.45rem; } }
</style>
<div class="zaglavlje">
  <h1>Asistent za <span>volontiranje</span> i <span>aktivizam</span></h1>
  <p>Zdravo! Reci mi šta te zanima, a ja ću ti pomoći da pronađeš svoje mjesto u Tuzli.</p>
</div>
""",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("O asistentu")
    st.write("Odgovaram na pitanja o volontiranju i aktivizmu.")
    st.caption("Odgovori su samo iz naše baze znanja.")
    if st.button("🔄 Novi razgovor", width="stretch"):
        st.session_state.messages = []
        st.rerun()

PRIJEDLOZI = [
    "Gdje mogu volontirati ako imam 15 godina?",
    "Koji pozivi za volontere su trenutno otvoreni?",
    "Koja je razlika između aktivizma i volontiranja?",
    "Kako da pokrenem vlastiti projekat?",
]


def postavi(pitanje):
    st.session_state.kliknuto = pitanje


with st.container(key="prijedlozi"):
    st.caption("Klikni na pitanje ili napiši svoje:")
    kolone = st.columns(2)
    for i, pitanje in enumerate(PRIJEDLOZI):
        kolone[i % 2].button(
            pitanje,
            key=f"prijedlog_{i}",
            on_click=postavi,
            args=(pitanje,),
            width="stretch",
        )

# ---------------------------------------------------------------- klijent i indeks
load_dotenv(ROOT / ".env")
if not os.getenv("OPENAI_API_KEY"):
    st.error("Nedostaje OPENAI_API_KEY. Napravi datoteku .env pored app.py (kopija .env.example) i upiši ključ.")
    st.stop()


@st.cache_resource
def get_client():
    return OpenAI()


@st.cache_resource(show_spinner="Pripremam bazu znanja...")
def get_index():
    return rag.load_or_build_index(get_client(), ROOT / "data", ROOT / "index.npz")


client = get_client()
index = get_index()

# ---------------------------------------------------------------- historija razgovora
if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("sources"):
            st.caption("Izvori: " + ", ".join(m["sources"]))

# ---------------------------------------------------------------- novo pitanje
unos = st.chat_input("Napiši svoje pitanje...")
question = unos or st.session_state.pop("kliknuto", None)

if question:
    broj_pitanja = sum(m["role"] == "user" for m in st.session_state.messages)
    if len(question) > MAX_QUESTION_CHARS:
        st.warning(f"Pitanje je predugo (najviše {MAX_QUESTION_CHARS} znakova).")
    elif broj_pitanja >= MAX_QUESTIONS:
        st.warning("Dostignut je limit pitanja u ovom razgovoru. Klikni „Novi razgovor“.")
    else:
        with st.chat_message("user"):
            st.markdown(question)

        history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
        with st.chat_message("assistant"):
            try:
                stream, sources = rag.answer(client, index, question, history=history, stream=True)
                odgovor = st.write_stream(stream)
            except Exception as e:
                st.error(f"Greška pri komunikaciji s modelom: {e}")
                st.stop()
            if sources:
                st.caption("Izvori: " + ", ".join(sources))

        st.session_state.messages.append({"role": "user", "content": question})
        st.session_state.messages.append({"role": "assistant", "content": odgovor, "sources": sources})