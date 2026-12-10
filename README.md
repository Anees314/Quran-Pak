# 📖 Quran Pak: Read and Learn

A Streamlit app to read and learn from all 114 Surahs of the Quran.

## Features
- Arabic (Uthmani) text with Urdu and English translations
- Transliteration and ayah-by-ayah audio recitation
- Search in translations
- Memorization practice (repeat audio, hide text)
- Quiz about the Surahs
- Bookmarks and completion progress
- Play a whole Surah ayah after ayah (choose start ayah, repeat each ayah, speed)
- Optional AI explanation of an ayah in Urdu or English (Groq)

## Groq API key (optional)
Enter your key in the sidebar, or add it in Streamlit secrets
(app **Settings → Secrets**, or `.streamlit/secrets.toml` on your computer):

```toml
GROQ_API_KEY = "your-key-here"
```

A key in secrets is used by every visitor of your app.
Never upload your real key to GitHub. AI explanations can be wrong.

## Run on your computer
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Publish free on Streamlit Community Cloud
1. Create a GitHub repository and upload `app.py`, `requirements.txt` and `README.md`.
2. Sign in at https://share.streamlit.io with GitHub.
3. Create a new app, choose the repository, set the main file to `app.py`, and deploy.

## Data source
Text, translations and audio: [AlQuran Cloud API](https://alquran.cloud/api).
An internet connection is required.
