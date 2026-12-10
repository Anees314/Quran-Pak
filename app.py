"""Quran Pak: read and learn. Run with:  streamlit run app.py

All Quran text, translations and audio come from the AlQuran Cloud API
(https://alquran.cloud/api). No ayah is typed into this code.

Optional AI explanations use Groq. Set GROQ_API_KEY in Streamlit secrets, or
enter a key in the sidebar. Never write the key in this file.
"""
import html
import json
import random

import requests
import streamlit as st
import streamlit.components.v1 as components

API = "https://api.alquran.cloud/v1"
ARABIC = "quran-uthmani"
TRANSLITERATION = "en.transliteration"
TRANSLATIONS = {
    "اردو: جالندھری": "ur.jalandhry",
    "اردو: جوناگڑھی": "ur.junagarhi",
    "English: Saheeh International": "en.sahih",
    "English: Pickthall": "en.pickthall",
}
RECITERS = {
    "Mishary Alafasy": "ar.alafasy",
    "Mahmoud Al-Husary": "ar.husary",
}
PAGES = ["📖 Read", "🔍 Search", "🧠 Memorize", "❓ Quiz", "⭐ My Progress"]
PER_PAGE = 10
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"  # override with GROQ_MODEL in secrets

st.set_page_config(page_title="Quran Pak", page_icon="📖", layout="wide")


# ---------- Data ----------
@st.cache_data(ttl=86400, show_spinner="Loading...")
def api_get(path):
    response = requests.get(f"{API}/{path}", timeout=30)
    response.raise_for_status()
    return response.json()["data"]


def load_surah_list():
    return api_get("surah")


def load_surah(number, editions):
    """Return {edition id: list of ayahs} for one surah."""
    data = api_get(f"surah/{number}/editions/{','.join(editions)}")
    return {item["edition"]["identifier"]: item["ayahs"] for item in data}


# ---------- Continuous audio player ----------
PLAYER_HTML = """
<style>
 body{margin:0;font-family:sans-serif;color:#222}
 .box{border:1px solid #ccc;border-radius:10px;padding:12px;background:#f7faf8}
 .row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px}
 button,select{font-size:16px;padding:6px 12px;border-radius:8px;border:1px solid #888;background:#fff;cursor:pointer}
 #ar{font-family:'Amiri Quran',serif;font-size:30px;direction:rtl;text-align:right;line-height:2.2;margin-top:6px}
 #tr{font-size:16px;margin-top:4px}
 #info{font-weight:bold}
</style>
<link href="https://fonts.googleapis.com/css2?family=Amiri+Quran&display=swap" rel="stylesheet">
<div class="box">
 <div class="row">
  <button id="prev" title="Previous ayah">⏮</button>
  <button id="play" title="Play / Pause">▶ Play</button>
  <button id="next" title="Next ayah">⏭</button>
  <span id="info"></span>
 </div>
 <div class="row">
  <label>Start from <select id="start"></select></label>
  <label>Repeat each <select id="rep"><option>1</option><option>2</option><option>3</option><option>5</option></select>×</label>
  <label>Speed <select id="spd"><option>0.75</option><option selected>1</option><option>1.25</option></select></label>
 </div>
 <div id="ar"></div><div id="tr"></div>
 <audio id="au" preload="auto"></audio>
</div>
<script>
const items = __ITEMS__;
const au = document.getElementById("au");
const $ = id => document.getElementById(id);
let i = 0, plays = 0, playing = false;
items.forEach((it, k) => $("start").add(new Option("Ayah " + it.n, k)));
function show() {
  $("info").textContent = "Ayah " + items[i].n + " of " + items.length + (playing ? "  🔊" : "");
  $("ar").textContent = items[i].ar;
  $("tr").textContent = items[i].tr || "";
  $("start").value = i;
  $("play").textContent = playing ? "⏸ Pause" : "▶ Play";
}
function load(k) {
  i = Math.min(Math.max(k, 0), items.length - 1);
  plays = 0;
  au.src = items[i].url;
  au.playbackRate = parseFloat($("spd").value);
  show();
}
function go() {
  const p = au.play();
  if (p) p.catch(() => { playing = false; show(); });
}
$("play").onclick = () => {
  if (playing) { playing = false; au.pause(); }
  else { playing = true; go(); }
  show();
};
$("next").onclick = () => { load(i + 1); if (playing) go(); };
$("prev").onclick = () => { load(i - 1); if (playing) go(); };
$("start").onchange = () => { load(parseInt($("start").value)); if (playing) go(); };
$("spd").onchange = () => { au.playbackRate = parseFloat($("spd").value); };
au.onplay = () => { au.playbackRate = parseFloat($("spd").value); };
au.onended = () => {
  if (!playing) return;
  plays += 1;
  if (plays < parseInt($("rep").value)) { au.currentTime = 0; go(); return; }
  if (i < items.length - 1) { load(i + 1); go(); }
  else { playing = false; load(0); }
};
au.onerror = () => { $("info").textContent = "Audio could not be loaded. Check your internet."; };
load(0);
</script>
"""


def continuous_player(data, reciter_edition, translation_edition):
    items = []
    for k, ayah in enumerate(data[ARABIC]):
        items.append({
            "n": ayah["numberInSurah"],
            "ar": ayah["text"].replace("\ufeff", ""),
            "tr": data[translation_edition][k]["text"] if translation_edition else "",
            "url": data[reciter_edition][k]["audio"],
        })
    payload = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    page = PLAYER_HTML.replace("__ITEMS__", payload)
    if hasattr(st, "iframe"):          # newer Streamlit
        st.iframe(page, height=330)
    else:                              # older Streamlit
        components.html(page, height=330)


# ---------- AI helper (Groq) ----------
def get_secret(name, default=""):
    try:
        return st.secrets.get(name, default)
    except FileNotFoundError:  # no secrets file
        return default


def get_groq_key():
    return get_secret("GROQ_API_KEY") or st.session_state.get("user_groq_key", "").strip()


def ask_groq(ref, arabic, translation, language):
    system = (
        "You help a student understand one ayah of the Quran. "
        f"Answer in simple {language}, in plain text, in under 150 words. "
        "Explain the general meaning and one practical lesson, based only on the "
        "text given. Do not quote other ayat or hadith, do not state reasons of "
        "revelation, and do not give religious rulings (fatwa). If unsure, say so."
    )
    response = requests.post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {get_groq_key()}"},
        json={
            "model": get_secret("GROQ_MODEL", GROQ_MODEL),
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user",
                 "content": f"Ayah {ref}\nArabic: {arabic}\nTranslation: {translation}"},
            ],
        },
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def explain_ayah(number, index, ref, arabic):
    language = st.session_state.ai_language
    edition = "ur.jalandhry" if language == "Urdu" else "en.sahih"
    try:
        translation = load_surah(number, [edition])[edition][index]["text"]
        answer = ask_groq(ref, arabic, translation, language)
    except requests.HTTPError as error:
        code = error.response.status_code
        st.session_state.ai_error = {
            401: "The Groq API key is not valid.",
            429: "Groq limit reached. Please wait and try again.",
        }.get(code, f"The request failed (error {code}).")
        return
    except (requests.RequestException, KeyError, IndexError, ValueError):
        st.session_state.ai_error = "Could not get an explanation. Please try again."
        return
    st.session_state.explanations[f"{ref}:{language}"] = answer


def show_explanation(number, index, ref, arabic):
    key = f"{ref}:{st.session_state.ai_language}"
    if st.button("🤖 Explain with AI", key=f"ai_{ref}"):
        st.session_state.ai_error = ""
        if not get_groq_key():
            st.warning("Enter your Groq API key in the sidebar first.")
            return
        with st.spinner("Preparing explanation..."):
            explain_ayah(number, index, ref, arabic)
        if st.session_state.ai_error:
            st.error(st.session_state.ai_error)
    if key in st.session_state.explanations:
        st.caption("AI explanation: it can be wrong. Confirm with a trusted Tafseer or scholar.")
        show_text(st.session_state.explanations[key],
                  "urdu" if key.endswith("Urdu") else "english")


# ---------- State ----------
defaults = {
    "page": PAGES[0],
    "surah": 1,
    "page_no": 1,
    "translations": ["اردو: جالندھری", "English: Saheeh International"],
    "reciter": "Mishary Alafasy",
    "font_size": 34,
    "show_translit": False,
    "show_audio": True,
    "ai_language": "Urdu",
    "explanations": {},
    "bookmarks": [],      # "surah:ayah" strings
    "completed": [],      # surah numbers
    "quiz": None,
    "score": 0,
    "asked": 0,
}
for key, value in defaults.items():
    st.session_state.setdefault(key, value)
# Keep widget values when their widget is not on the current page
for key in ("surah", "page_no", "translations", "reciter",
            "font_size", "show_translit", "show_audio", "ai_language"):
    st.session_state[key] = st.session_state[key]


def open_ayah(surah, ayah=1):
    st.session_state.surah = surah
    st.session_state.page_no = (ayah - 1) // PER_PAGE + 1
    st.session_state.page = PAGES[0]


def reset_page_no():
    st.session_state.page_no = 1


def move_page(step):
    st.session_state.page_no += step


def toggle(list_name, item):
    items = st.session_state[list_name]
    items.remove(item) if item in items else items.append(item)


# ---------- Display ----------
def inject_style():
    st.markdown(
        f"""<style>
        @import url('https://fonts.googleapis.com/css2?family=Amiri+Quran&family=Noto+Nastaliq+Urdu&display=swap');
        .arabic {{font-family:'Amiri Quran',serif; font-size:{st.session_state.font_size}px;
                  direction:rtl; text-align:right; line-height:2.4;}}
        .urdu {{font-family:'Noto Nastaliq Urdu',serif; font-size:20px;
                direction:rtl; text-align:right; line-height:2.6;}}
        .urdu, .english {{white-space:pre-wrap;}}
        </style>""",
        unsafe_allow_html=True,
    )


def show_text(text, css_class):
    safe = html.escape(text.replace("\ufeff", ""))
    st.markdown(f'<div class="{css_class}">{safe}</div>', unsafe_allow_html=True)


def surah_label(surahs, number):
    s = surahs[number - 1]
    return f"{number}. {s['englishName']} ({s['name']})"


def surah_picker(surahs, key="surah", **kwargs):
    return st.selectbox(
        "Choose a Surah",
        range(1, len(surahs) + 1),
        format_func=lambda n: surah_label(surahs, n),
        key=key,
        **kwargs,
    )


# ---------- Pages ----------
def read_page(surahs):
    number = surah_picker(surahs, on_change=reset_page_no)
    info = surahs[number - 1]
    st.subheader(f"{info['englishName']}: {info['englishNameTranslation']}")
    st.caption(f"{info['revelationType']} • {info['numberOfAyahs']} ayahs")

    editions = [ARABIC] + [TRANSLATIONS[t] for t in st.session_state.translations]
    if st.session_state.show_translit:
        editions.append(TRANSLITERATION)
    if st.session_state.show_audio:
        editions.append(RECITERS[st.session_state.reciter])
    data = load_surah(number, editions)

    total_pages = (info["numberOfAyahs"] - 1) // PER_PAGE + 1
    st.session_state.page_no = min(max(st.session_state.page_no, 1), total_pages)
    start = (st.session_state.page_no - 1) * PER_PAGE

    if st.session_state.show_audio:
        with st.expander("🔊 Play the whole Surah, ayah after ayah", expanded=False):
            first = st.session_state.translations
            continuous_player(data, RECITERS[st.session_state.reciter],
                              TRANSLATIONS[first[0]] if first else None)

    for i in range(start, min(start + PER_PAGE, info["numberOfAyahs"])):
        ayah = data[ARABIC][i]
        ref = f"{number}:{ayah['numberInSurah']}"
        with st.container(border=True):
            left, right = st.columns([5, 1])
            left.caption(f"Ayah {ref} • Juz {ayah['juz']}")
            saved = ref in st.session_state.bookmarks
            right.button("★ Saved" if saved else "☆ Save", key=f"bm_{ref}",
                         on_click=toggle, args=("bookmarks", ref))
            show_text(ayah["text"], "arabic")
            if st.session_state.show_translit:
                # The API's transliteration contains simple HTML tags
                st.markdown(data[TRANSLITERATION][i]["text"], unsafe_allow_html=True)
            for name in st.session_state.translations:
                edition = TRANSLATIONS[name]
                css = "urdu" if edition.startswith("ur.") else "english"
                show_text(data[edition][i]["text"], css)
            if st.session_state.show_audio:
                st.audio(data[RECITERS[st.session_state.reciter]][i]["audio"])
            show_explanation(number, i, ref, ayah["text"])

    prev_col, middle, next_col = st.columns([1, 2, 1])
    prev_col.button("← Previous", on_click=move_page, args=(-1,),
                    disabled=st.session_state.page_no == 1)
    middle.write(f"Page {st.session_state.page_no} of {total_pages}")
    next_col.button("Next →", on_click=move_page, args=(1,),
                    disabled=st.session_state.page_no == total_pages)

    done = number in st.session_state.completed
    st.button("✅ Completed (undo)" if done else "Mark this Surah as completed",
              on_click=toggle, args=("completed", number))


def search_page(surahs):
    st.subheader("Search in the translation")
    name = st.selectbox("Search language", list(TRANSLATIONS))
    word = st.text_input("Word to search (for example: mercy, صبر)").strip()
    if not word:
        return
    try:
        result = api_get(f"search/{requests.utils.quote(word, safe='')}/all/{TRANSLATIONS[name]}")
    except requests.HTTPError as error:
        if error.response.status_code == 404:
            st.info("No ayah found. Try another word.")
            return
        raise
    st.write(f"{result['count']} matches (showing up to 50)")
    css = "urdu" if TRANSLATIONS[name].startswith("ur.") else "english"
    for i, match in enumerate(result["matches"][:50]):
        surah, ayah = match["surah"]["number"], match["numberInSurah"]
        with st.container(border=True):
            st.caption(f"{surah_label(surahs, surah)}, Ayah {ayah}")
            show_text(match["text"], css)
            st.button("Open in reader", key=f"open_{i}",
                      on_click=open_ayah, args=(surah, ayah))


def memorize_page(surahs):
    st.subheader("Memorize (Hifz practice)")
    st.write("Listen on repeat, recite along, then hide the text and test yourself.")
    number = surah_picker(surahs, key="hifz_surah")
    total = surahs[number - 1]["numberOfAyahs"]
    ayah_no = st.number_input("Ayah number", 1, total, 1, key=f"hifz_ayah_{number}")
    reciter = RECITERS[st.session_state.reciter]
    data = load_surah(number, [ARABIC, reciter])

    if st.toggle("Hide the Arabic text"):
        st.info("Recite from memory, then switch this off to check.")
    else:
        show_text(data[ARABIC][ayah_no - 1]["text"], "arabic")
    st.audio(data[reciter][ayah_no - 1]["audio"], loop=True)


def new_question(surahs):
    correct = random.choice(surahs)
    kind = random.choice(["meaning", "ayahs", "place"])
    if kind == "place":
        question = f"Where was Surah {correct['englishName']} revealed?"
        answer, options = correct["revelationType"], ["Meccan", "Medinan"]
    else:
        if kind == "meaning":
            field = "englishNameTranslation"
            question = f"What does the name of Surah {correct['englishName']} mean?"
        else:
            field = "numberOfAyahs"
            question = f"How many ayahs are in Surah {correct['englishName']}?"
        answer = correct[field]
        others = list({s[field] for s in surahs} - {answer})
        options = random.sample(others, 3) + [answer]
        random.shuffle(options)
    return {"question": question, "answer": answer, "options": options,
            "id": random.random(), "checked": False}


def check_answer(choice_key):
    quiz = st.session_state.quiz
    choice = st.session_state.get(choice_key)
    if choice is None or quiz["checked"]:
        return
    quiz["checked"], quiz["choice"] = True, choice
    st.session_state.asked += 1
    st.session_state.score += choice == quiz["answer"]


def next_question():
    st.session_state.quiz = None


def quiz_page(surahs):
    st.subheader("Quiz: know the Surahs")
    if st.session_state.quiz is None:
        st.session_state.quiz = new_question(surahs)
    quiz = st.session_state.quiz
    choice_key = f"choice_{quiz['id']}"
    st.write(quiz["question"])
    st.radio("Your answer", quiz["options"], index=None, key=choice_key,
             disabled=quiz["checked"])
    st.button("Check", on_click=check_answer, args=(choice_key,),
              disabled=quiz["checked"])
    if quiz["checked"]:
        if quiz["choice"] == quiz["answer"]:
            st.success("Correct, MashaAllah!")
        else:
            st.error(f"The correct answer is: {quiz['answer']}")
        st.button("Next question", on_click=next_question)
    st.metric("Score", f"{st.session_state.score} / {st.session_state.asked}")


def load_progress():
    uploaded = st.session_state.progress_file
    if uploaded is None:
        return
    try:
        saved = json.load(uploaded)
        bookmarks = []
        for ref in saved["bookmarks"]:
            s, a = (int(x) for x in ref.split(":"))
            if 1 <= s <= 114 and a >= 1:
                bookmarks.append(f"{s}:{a}")
        completed = [n for n in saved["completed"] if n in range(1, 115)]
    except (ValueError, KeyError, TypeError, AttributeError):
        st.session_state.load_error = True
        return
    st.session_state.bookmarks = bookmarks
    st.session_state.completed = completed
    st.session_state.load_error = False


def progress_page(surahs):
    st.subheader("My Progress")
    count = len(st.session_state.completed)
    st.progress(count / 114, text=f"{count} of 114 Surahs completed")

    st.markdown("#### Bookmarks")
    if not st.session_state.bookmarks:
        st.write("No bookmarks yet. Tap ☆ Save on any ayah.")
    for ref in st.session_state.bookmarks:
        surah, ayah = map(int, ref.split(":"))
        st.button(f"{surah_label(surahs, surah)}, Ayah {ayah}", key=f"go_{ref}",
                  on_click=open_ayah, args=(surah, ayah))

    st.markdown("#### Keep your progress")
    st.caption("Progress is lost when the page is closed. Download it, and upload it next time.")
    st.download_button(
        "Download progress",
        json.dumps({"bookmarks": st.session_state.bookmarks,
                    "completed": st.session_state.completed}),
        file_name="quran_progress.json",
        mime="application/json",
    )
    st.file_uploader("Upload saved progress", type="json",
                     key="progress_file", on_change=load_progress)
    if st.session_state.get("load_error"):
        st.error("This file could not be read.")


# ---------- App ----------
def main():
    with st.sidebar:
        st.title("📖 Quran Pak")
        st.radio("Menu", PAGES, key="page")
        st.divider()
        st.multiselect("Translations", list(TRANSLATIONS), key="translations")
        st.selectbox("Reciter", list(RECITERS), key="reciter")
        st.slider("Arabic font size", 24, 56, key="font_size")
        st.checkbox("Show transliteration", key="show_translit")
        st.checkbox("Show audio", key="show_audio")
        st.divider()
        st.markdown("**AI helper (optional)**")
        st.radio("Explanation language", ["Urdu", "English"], key="ai_language")
        if get_secret("GROQ_API_KEY"):
            st.caption("Groq key loaded from secrets.")
        else:
            st.text_input("Groq API key", type="password", key="user_groq_key",
                          help="Get a key at https://console.groq.com/keys")

    inject_style()
    pages = dict(zip(PAGES, [read_page, search_page, memorize_page,
                             quiz_page, progress_page]))
    try:
        pages[st.session_state.page](load_surah_list())
    except requests.RequestException:
        st.error("Could not reach the Quran service. Check your internet and try again.")
        st.button("Retry")


main()
