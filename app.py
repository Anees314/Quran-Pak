"""Islamiat: Quran Pak Reader (Streamlit)."""
import html

import requests
import streamlit as st

API = "https://api.alquran.cloud/v1"
PAGE_SIZE = 20
TRANSLATIONS = {
    "Urdu + English": ["ur.jalandhry", "en.sahih"],
    "Urdu": ["ur.jalandhry"],
    "English": ["en.sahih"],
    "Arabic only": [],
}

st.set_page_config(page_title="Islamiat Quran Reader", page_icon="📖", layout="centered")


@st.cache_data(ttl=86400, show_spinner=False)
def get_surahs():
    r = requests.get(f"{API}/surah", timeout=20)
    r.raise_for_status()
    return r.json()["data"]


@st.cache_data(ttl=86400, show_spinner=False)
def get_surah(number, editions):
    r = requests.get(f"{API}/surah/{number}/editions/{','.join(editions)}", timeout=30)
    r.raise_for_status()
    return r.json()["data"]


def clean(text):
    return "".join(ch for ch in text.lower() if ch.isalnum())


st.markdown(
    """
    <style>
    .ar {direction:rtl; text-align:right; line-height:2.4;
         font-family:'Amiri Quran','Scheherazade New','Noto Naskh Arabic',serif;}
    .ur {direction:rtl; text-align:right; line-height:2.4;
         font-family:'Noto Nastaliq Urdu','Jameel Noori Nastaleeq',serif;}
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("📖 Islamiat: Quran Pak")

try:
    surahs = get_surahs()
except requests.RequestException:
    st.error("Could not reach the Quran service. Please check the internet and refresh.")
    st.stop()

with st.sidebar:
    st.header("Settings")
    query = st.text_input("Search Surah (name or number)")
    q = clean(query)
    matches = [s for s in surahs if not q or q == str(s["number"]) or q in clean(s["englishName"])]
    if not matches:
        st.warning("No Surah found.")
        matches = surahs
    surah_no = st.selectbox(
        "Surah",
        [s["number"] for s in matches],
        format_func=lambda n: f"{n}. {surahs[n - 1]['englishName']} ({surahs[n - 1]['name']})",
    )
    mode = st.radio("Translation", list(TRANSLATIONS))
    ar_size = st.slider("Arabic font size", 22, 60, 32)
    show_audio = st.checkbox("Show audio player", value=True)
    st.caption("Source: alquran.cloud. Please verify the text against a printed Mushaf.")

editions = ["quran-uthmani"] + TRANSLATIONS[mode]
try:
    with st.spinner("Loading Surah..."):
        data = get_surah(surah_no, tuple(editions))
except (requests.RequestException, ValueError, KeyError):
    st.error("Could not load this Surah. Please try again.")
    st.stop()

by_edition = dict(zip(editions, data))
arabic = by_edition["quran-uthmani"]
urdu = by_edition.get("ur.jalandhry")
english = by_edition.get("en.sahih")


def audio_url(ayah):
    """Secure (https) Mishary Alafasy recitation link for one Ayah."""
    return f"https://cdn.islamic.network/quran/audio/128/ar.alafasy/{ayah['number']}.mp3"

total = arabic["numberOfAyahs"]

st.subheader(f"{arabic['englishName']} · {arabic['name']}")
st.caption(f"{arabic['englishNameTranslation']} · {arabic['revelationType']} · {total} Ayahs")

pages = (total + PAGE_SIZE - 1) // PAGE_SIZE
page = 1
if pages > 1:
    page = st.number_input(f"Page (1 to {pages})", 1, pages, 1, step=1)
start = (page - 1) * PAGE_SIZE
end = min(start + PAGE_SIZE, total)

for i in range(start, end):
    a = arabic["ayahs"][i]
    with st.container(border=True):
        st.markdown(f"**{surah_no}:{a['numberInSurah']}**")
        st.markdown(
            f"<div class='ar' lang='ar' style='font-size:{ar_size}px'>{html.escape(a['text'])}</div>",
            unsafe_allow_html=True,
        )
        if urdu:
            st.markdown(
                f"<div class='ur' lang='ur' style='font-size:18px'>{html.escape(urdu['ayahs'][i]['text'])}</div>",
                unsafe_allow_html=True,
            )
        if english:
            st.write(english["ayahs"][i]["text"])
        if show_audio:
            url = audio_url(a)
            st.audio(url, format="audio/mpeg")
            st.markdown(f"[Open audio in a new tab]({url})")
