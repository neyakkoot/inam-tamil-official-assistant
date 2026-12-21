"""
app.py – இனம் – தமிழ் அலுவல் உதவி (பதிப்பு 4.4 – AI Writing Studio)

முக்கிய அம்சங்கள்:
- நவீன Cream & Emerald/Terracotta Writing Studio வடிவமைப்பு
- இரு-பத்தி மொழித்திருத்தப் பணிமேடை (Writing Desk + One-Click AI Suggestions Panel)
- '✓ ஏற்று' (Accept One), '✕ நிராகரி' (Dismiss), '✓ அனைத்தையும் ஏற்று' (Accept All) வசதிகள்
- நிகழ்நேர எழுத்து & சொல் எண்ணிக்கை
- அனைத்து 6 முதன்மைத் தாவல்கள் + மூல ஆதாரங்கள் தாவல்
- மேல் தலைப்பு மறையாமல் இருக்கப் பாதுகாப்பான padding-top இடைவெளி
"""

import os
import re
import html as _html
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from inam.corrector import correct_text, convert_to_official_style, analyze_tamil_text
from inam.ai_assistant import (
    improve_with_ai_detailed,
    ai_is_configured,
    get_ai_model,
    hybrid_capabilities,
    generate_document_from_template,
    transcribe_tamil_audio,
    format_voice_to_document,
)
from inam.documents import DOCUMENT_TYPES, build_document
from inam.exporters import make_docx, make_txt, make_html
from inam.tamil_tools import (
    phonetic_to_tamil,
    convert_encoding,
    check_sandhi,
    suggest_tamil_words,
    lookup_dictionary,
    sort_tamil_lines,
    build_word_index,
    format_bibliography,
    number_to_tamil_words,
    tamil_words_to_number,
    TAMIL_DICTIONARY,
)

# =========================================================
# 1. பக்க அமைப்பு (Page Config – ஒரே ஒரு முறை)
# =========================================================
st.set_page_config(
    page_title="இனம் – தமிழ் அலுவல் உதவி | AI Writing Partner",
    page_icon="✍️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

MAX_UPLOAD_MB = 10
_APP_DIR = Path(__file__).resolve().parent


# =========================================================
# 2. நவீன CSS வடிவமைப்பு (Built-in + assets/style.css)
# =========================================================
CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Tamil:wght@400;500;600;700;800&display=swap');

    .stApp {
        background-color: #FAF8F5;
        color: #1E293B;
        font-family: 'Noto Sans Tamil', 'Nirmala UI', 'Latha', sans-serif;
    }

    /* மேல் தலைப்பு மறையாமல் இருக்க இடைவெளி */
    .block-container {
        padding-top: 4.5rem !important;
        padding-bottom: 2.5rem !important;
    }

    /* மேல் பட்டை (Hero Top Navbar) */
    .top-navbar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 12px;
        background-color: #FFFFFF;
        padding: 16px 24px;
        border-radius: 16px;
        border: 1px solid #E7E2D8;
        box-shadow: 0 4px 14px rgba(20, 83, 45, 0.04);
        margin-bottom: 16px;
    }
    .brand-title {
        font-size: 1.5rem;
        font-weight: 800;
        color: #14532D;
        margin: 0;
    }
    .brand-subtitle {
        font-size: 0.88rem;
        color: #64748B;
        margin: 2px 0 0 0;
    }
    .badge-pill {
        background-color: #FEF3C7;
        color: #92400E;
        padding: 6px 14px;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 700;
        border: 1px solid #FDE68A;
    }

    /* எழுத்துப் பணிமேடை அட்டைகள் */
    .studio-card {
        background-color: #FFFFFF;
        border: 1px solid #E7E2D8;
        border-radius: 16px;
        padding: 18px 20px;
        box-shadow: 0 4px 16px rgba(20, 83, 45, 0.035);
        margin-bottom: 14px;
    }
    .card-header {
        font-size: 1.05rem;
        font-weight: 700;
        color: #14532D;
        margin-bottom: 10px;
        display: flex;
        align-items: center;
        gap: 8px;
    }

    /* பரிந்துரை அட்டை (Suggestion Box) */
    .suggestion-box {
        background-color: #FFFBEB;
        border-left: 4px solid #D97706;
        border-radius: 10px;
        padding: 12px 14px;
        margin-bottom: 8px;
    }
    .suggestion-cat {
        font-size: 0.78rem;
        font-weight: 700;
        color: #B45309;
        margin-bottom: 4px;
    }
    .wrong-word {
        background-color: #FEE2E2;
        color: #991B1B;
        padding: 2px 7px;
        border-radius: 6px;
        text-decoration: line-through;
        font-weight: 600;
    }
    .right-word {
        background-color: #DCFCE7;
        color: #166534;
        padding: 2px 7px;
        border-radius: 6px;
        font-weight: 700;
    }
    .reason-text {
        font-size: 0.85rem;
        color: #475569;
        margin-top: 6px;
    }

    /* புள்ளிவிவர அட்டைகள் */
    .stat-card {
        background: #FAF8F5;
        border: 1px solid #E7E2D8;
        border-radius: 12px;
        padding: 10px 8px;
        text-align: center;
    }
    .stat-num {
        font-size: 1.2rem;
        font-weight: 800;
        color: #14532D;
    }
    .stat-label {
        font-size: 0.76rem;
        color: #64748B;
    }

    /* முதன்மைப் பொத்தான் (Terracotta CTA) */
    div.stButton > button[kind="primary"] {
        background-color: #C26D2D !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
        box-shadow: 0 3px 8px rgba(194, 109, 45, 0.25) !important;
    }
    div.stButton > button[kind="primary"]:hover {
        background-color: #A85920 !important;
    }

    /* உரைப் பெட்டி */
    textarea {
        border-radius: 12px !important;
        border: 1.5px solid #CBD5E1 !important;
        font-size: 1.04rem !important;
        line-height: 1.65 !important;
        background-color: #FFFFFF !important;
    }
    textarea:focus {
        border-color: #14532D !important;
        box-shadow: 0 0 0 2px rgba(20, 83, 45, 0.12) !important;
    }
</style>
"""


def _load_custom_css(css_path: Path) -> None:
    st.html(CUSTOM_CSS)
    if css_path.is_file():
        extra_css = css_path.read_text(encoding="utf-8")
        st.html(f"<style>\n{extra_css}\n</style>")


_load_custom_css(_APP_DIR / "assets" / "style.css")

# =========================================================
# 3. Session state initialization
# =========================================================
_DEFAULT_STATE = {
    "run_id": 0,
    "doc_run_id": 0,
    "kbd_buffer": "",
    "bib_list": [],
    "stt_result": "",
    "voice_formatted_doc": "",
    "source_input": "",
}
for _k, _v in _DEFAULT_STATE.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v


def _clear_text_results():
    for k in (
        "source", "corrected", "findings", "official", "style_notes",
        "grammar_audit", "accepted_text", "accepted_run_id",
    ):
        st.session_state.pop(k, None)


def _check_upload_size(file_obj, label="கோப்பு"):
    if file_obj is None:
        return True
    size_mb = getattr(file_obj, "size", 0) / (1024 * 1024)
    if size_mb > MAX_UPLOAD_MB:
        st.error(
            f"{label} அளவு {size_mb:.1f}MB – அதிகபட்சம் {MAX_UPLOAD_MB}MB மட்டுமே அனுமதிக்கப்படும்."
        )
        return False
    return True


# =========================================================
# 4. குரல் தட்டச்சுப் பலகை (Live Voice Typing)
# =========================================================
def _render_live_voice_typing_board():
    html_code = r"""
    <!DOCTYPE html>
    <html lang="ta">
    <head>
    <meta charset="UTF-8">
    <style>
        * { box-sizing: border-box; font-family: 'Noto Sans Tamil', 'Marutham', 'Latha', sans-serif; }
        body { margin: 0; padding: 4px; background: transparent; }
        .board-card {
            background: #ffffff; border: 1px solid #e7e2d8; border-radius: 16px;
            padding: 20px; box-shadow: 0 4px 16px rgba(20, 83, 45, 0.05);
        }
        .board-header { text-align: center; margin-bottom: 14px; }
        .board-title { font-size: 21px; font-weight: 700; color: #14532d; margin: 0 0 4px 0; }
        .board-sub { font-size: 13.5px; color: #475569; margin: 0; }
        .toolbar {
            display: flex; justify-content: space-between; align-items: center;
            flex-wrap: wrap; gap: 10px; margin-bottom: 12px;
        }
        .lang-group { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 600; color: #1e293b; }
        select {
            padding: 6px 12px; border-radius: 8px; border: 1px solid #cbd5e1;
            font-size: 14px; background: #faf8f5; cursor: pointer;
        }
        .status-pill {
            padding: 6px 14px; border-radius: 999px; font-size: 13px; font-weight: 600;
            background: #f1f5f9; color: #475569; border: 1px solid #e2e8f0;
        }
        .status-pill.listening { background: #dcfce7; color: #15803d; border-color: #86efac; }
        .status-pill.error { background: #fee2e2; color: #b91c1c; border-color: #fca5a5; }
        .editor-wrap {
            position: relative; border: 1.5px solid #cbd5e1; border-radius: 12px;
            background: #ffffff; padding: 12px 12px 12px 64px;
        }
        .editor-wrap:focus-within { border-color: #14532d; }
        .mic-btn {
            position: absolute; top: 14px; left: 12px; width: 42px; height: 42px;
            border-radius: 50%; border: none; background: #c26d2d; color: #ffffff;
            font-size: 19px; cursor: pointer; display: flex; align-items: center;
            justify-content: center; box-shadow: 0 3px 10px rgba(194, 109, 45, 0.35);
        }
        .mic-btn.recording {
            background: #dc2626; box-shadow: 0 0 0 6px rgba(220, 38, 38, 0.2);
            animation: pulse 1.3s infinite;
        }
        @keyframes pulse {
            0% { box-shadow: 0 0 0 0 rgba(220, 38, 38, 0.45); }
            70% { box-shadow: 0 0 0 10px rgba(220, 38, 38, 0); }
            100% { box-shadow: 0 0 0 0 rgba(220, 38, 38, 0); }
        }
        textarea {
            width: 100%; min-height: 145px; border: none; outline: none;
            resize: vertical; font-size: 17px; line-height: 1.65;
            color: #0f172a; background: transparent;
        }
        .footer-bar {
            display: flex; justify-content: space-between; align-items: center;
            flex-wrap: wrap; gap: 10px; margin-top: 12px; font-size: 13px;
        }
        .counters { color: #14532d; font-weight: 700; }
        .actions { display: flex; gap: 10px; align-items: center; }
        .action-btn {
            border: 1px solid #cbd5e1; background: #faf8f5; color: #1e293b;
            padding: 6px 12px; border-radius: 8px; font-size: 13px;
            font-weight: 600; cursor: pointer;
        }
        .action-btn.danger { color: #dc2626; border-color: #fecaca; background: #fef2f2; }
    </style>
    </head>
    <body>
    <div class="board-card">
        <div class="board-header">
            <h3 class="board-title">குரல் தட்டச்சுப் பலகை (Live Voice Typing)</h3>
            <p class="board-sub">பேசுங்கள்... உடனுக்குடன் துல்லியமான ஒருங்குறி (Unicode) உரையாக மாறும்</p>
        </div>
        <div class="toolbar">
            <div class="lang-group">
                <label for="langSelect">மொழி:</label>
                <select id="langSelect" onchange="changeLang()">
                    <option value="ta-IN" selected>தமிழ் (Tamil - India)</option>
                    <option value="ta-SG">தமிழ் (Singapore)</option>
                    <option value="ta-LK">தமிழ் (Sri Lanka)</option>
                    <option value="en-IN">English (India)</option>
                </select>
            </div>
            <div id="statusPill" class="status-pill">● தயார்</div>
        </div>
        <div class="editor-wrap">
            <button id="micBtn" class="mic-btn" onclick="toggleMic()" title="மைக் குறியீட்டை அழுத்திப் பேசத் தொடங்குங்கள்">🎙️</button>
            <textarea id="voiceText" oninput="syncManualEdit()" placeholder="இங்குள்ள மைக் குறியீட்டை அழுத்திப் பேசத் தொடங்குங்கள்..."></textarea>
        </div>
        <div class="footer-bar">
            <div class="counters">
                சொற்கள்: <span id="wordCount">0</span> &nbsp;|&nbsp; எழுத்துகள்: <span id="charCount">0</span>
            </div>
            <div class="actions">
                <button class="action-btn" onclick="copyText()">📋 நகலெடு (கீழே ஒட்ட)</button>
                <button class="action-btn" onclick="downloadTxt()">⬇️ TXT பதிவிறக்கு</button>
                <button class="action-btn danger" onclick="clearText()">🗑️ உரையை அழி</button>
            </div>
        </div>
    </div>
    <script>
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        const micBtn = document.getElementById("micBtn");
        const statusPill = document.getElementById("statusPill");
        const voiceText = document.getElementById("voiceText");
        const langSelect = document.getElementById("langSelect");
        const wordCountEl = document.getElementById("wordCount");
        const charCountEl = document.getElementById("charCount");

        let recognition = null;
        let isListening = false;
        let committedText = "";

        function updateCounters() {
            const val = voiceText.value;
            charCountEl.innerText = val.length;
            const trimmed = val.trim();
            wordCountEl.innerText = trimmed ? trimmed.split(/\s+/).length : 0;
        }
        function syncManualEdit() { committedText = voiceText.value; updateCounters(); }
        function setStatus(text, mode) {
            statusPill.innerText = text;
            statusPill.className = "status-pill" + (mode ? " " + mode : "");
        }

        if (SpeechRecognition) {
            recognition = new SpeechRecognition();
            recognition.lang = "ta-IN";
            recognition.continuous = true;
            recognition.interimResults = true;
            recognition.onstart = () => {
                isListening = true;
                micBtn.classList.add("recording");
                setStatus("● கேட்கிறது... பேசுங்கள்", "listening");
            };
            recognition.onresult = (event) => {
                let interimTranscript = "";
                for (let i = event.resultIndex; i < event.results.length; i++) {
                    const piece = event.results[i][0].transcript;
                    if (event.results[i].isFinal) {
                        const needsSpace = committedText && !committedText.endsWith(" ") && !committedText.endsWith("\n");
                        committedText += (needsSpace ? " " : "") + piece.trim();
                    } else {
                        interimTranscript += piece;
                    }
                }
                const spacer = (committedText && interimTranscript && !committedText.endsWith(" ")) ? " " : "";
                voiceText.value = committedText + spacer + interimTranscript;
                voiceText.scrollTop = voiceText.scrollHeight;
                updateCounters();
            };
            recognition.onerror = (event) => {
                if (event.error === "no-speech") return;
                isListening = false;
                micBtn.classList.remove("recording");
                setStatus(event.error === "not-allowed" ? "⚠️ மைக் அனுமதி மறுக்கப்பட்டது" : "⚠️ பிழை: " + event.error, "error");
            };
            recognition.onend = () => {
                if (isListening) { try { recognition.start(); } catch (e) {} }
                else { micBtn.classList.remove("recording"); setStatus("● தயார்", ""); }
            };
        } else {
            micBtn.disabled = true;
            setStatus("⚠️ Chrome அல்லது Edge உலாவியைப் பயன்படுத்தவும்", "error");
        }

        function toggleMic() {
            if (!recognition) return;
            if (isListening) { isListening = false; recognition.stop(); micBtn.classList.remove("recording"); setStatus("● நிறுத்தப்பட்டது", ""); }
            else { committedText = voiceText.value; recognition.lang = langSelect.value; try { recognition.start(); } catch (e) {} }
        }
        function changeLang() { if (recognition) { recognition.lang = langSelect.value; if (isListening) recognition.stop(); } }
        function copyText() {
            if (!voiceText.value) return;
            navigator.clipboard.writeText(voiceText.value).then(() => {
                setStatus("📋 நகலெடுக்கப்பட்டது!", "listening");
                setTimeout(() => setStatus(isListening ? "● கேட்கிறது... பேசுங்கள்" : "● தயார்", isListening ? "listening" : ""), 2200);
            });
        }
        function downloadTxt() {
            if (!voiceText.value.trim()) return;
            const blob = new Blob([voiceText.value], { type: "text/plain;charset=utf-8" });
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url; a.download = "inam-voice-typing.txt"; a.click();
            URL.revokeObjectURL(url);
        }
        function clearText() { committedText = ""; voiceText.value = ""; updateCounters(); if (!isListening) setStatus("● தயார்", ""); }
    </script>
    </body>
    </html>
    """
    components.html(html_code, height=540, scrolling=True)


# =========================================================
# 5. இனம் முத்திரை & நவீன மேல் பட்டை (Hero Header)
# =========================================================
def _resolve_stamp_path() -> Path | None:
    configured = os.getenv("INAM_STAMP_PATH", "").strip()
    candidates = []
    if configured:
        configured_path = Path(configured).expanduser()
        candidates.append(
            configured_path if configured_path.is_absolute() else _APP_DIR / configured_path
        )
    candidates.extend([
        _APP_DIR / "Inam_Logos" / "இனம் முத்திரை.jpg",
        _APP_DIR / "assets" / "inam_stamp.png",
    ])
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


_header_logo, _header_title = st.columns([0.85, 6.15], vertical_alignment="center")
with _header_logo:
    _stamp_path = _resolve_stamp_path()
    if _stamp_path is not None:
        st.image(str(_stamp_path), width=96)
with _header_title:
    st.markdown(
        """
        <div class="top-navbar">
            <div>
                <p class="brand-title">✍️ இனம் – தமிழ் அலுவல் உதவி & இலக்கணத் திருத்தி</p>
                <p class="brand-subtitle">உங்கள் தமிழ் எழுத்துத் துணைவன் • தொல்காப்பியம், நன்னூல் & செயற்கை நுண்ணறிவு அடிப்படை</p>
            </div>
            <div>
                <span class="badge-pill">✨ பதிப்பு 4.4 • inamtamil.com</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# =========================================================
# 6. பக்கப் பட்டி (Sidebar)
# =========================================================
with st.sidebar:
    st.subheader("அடிப்படை வசதிகள் (Offline)")
    st.success("13+ தமிழ் மொழிக் கருவிகள் – API தேவையில்லை")
    st.markdown("""
- மாதிரி ஆவண வடிவமைப்பு & Word (.docx) ஏற்றுமதி
- நேரடிக் குரல் தட்டச்சுப் பலகை (Live Voice Typing)
- தமிழ்த் தட்டச்சு விசைப்பலகை & ஒலிப்புத் தட்டச்சு
- ஒருங்குறி எழுத்துரு & குறியேற்ற மாற்றி
- சொற்பிழை & சந்திப்பிழை திருத்தி (TamilSandhi 20 விதிகள்)
- தமிழ்ச்சொல் சுட்டி & தமிழ்-ஆங்கில அகராதி
- அகரவரிசைப்படுத்தம் & சொல்லடைவு
- துணைநூற்பட்டியல் & எண் ↔ எழுத்து மாற்றி
""")
    st.divider()
    st.subheader("விருப்பத்தேர்வு AI இணைப்பு")
    if ai_is_configured():
        st.success("Gemini API அமைக்கப்பட்டுள்ளது")
        st.caption(f"மாதிரி: {get_ai_model()}")
    else:
        st.warning("Gemini API Key அமைக்கப்படவில்லை")
    with st.expander("Advanced Hybrid நிரலகு நிலை"):
        capabilities = hybrid_capabilities()
        labels = {
            "indic_nlp": "Indic NLP",
            "rapidfuzz": "RapidFuzz",
            "transformers": "Transformers",
            "sentence_transformers": "Sentence Transformers",
            "chromadb": "ChromaDB",
            "indicxlit": "IndicXlit",
            "gemini": "Gemini API",
        }
        for key, label in labels.items():
            st.write(f"{'✅' if capabilities.get(key) else '➖'} {label}")

# =========================================================
# 7. முதன்மைத் தாவல்கள் (All 6+1 Tabs)
# =========================================================
tab_text, tab_docs, tab_typing, tab_lang_tools, tab_research, tab_guide, tab_sources = st.tabs([
    "📝 மொழித்திருத்தம் (Writing Studio)",
    "📂 அலுவல் ஆவணம்",
    "🎙️ தட்டச்சு & குரல்",
    "📖 சொல் & அகராதி",
    "🔬 ஆய்வு & எண் மாற்றி",
    "ℹ️ வழிகாட்டி",
    "📚 மூல ஆதாரங்கள்",
])

# =========================================================
# தாவல் 1: மொழித்திருத்தம் (நவீன Two-Column Writing Studio)
# =========================================================
with tab_text:
    left_col, right_col = st.columns([1.45, 1], gap="large")

    # இடது பத்தி: தமிழ் உரைப் பணிமேடை
    with left_col:
        st.markdown('<div class="studio-card">', unsafe_allow_html=True)
        st.markdown('<div class="card-header">📄 தமிழ் உரைப் பணிமேடை (Tamil Writing Desk)</div>', unsafe_allow_html=True)

        source = st.text_area(
            "திருத்த வேண்டிய உரை",
            height=220,
            placeholder="தமிழில் தட்டச்சு செய்யவும் அல்லது குரல் தட்டச்சுப் பலகையிலிருந்து நகலெடுத்து ஒட்டவும்...",
            key="source_input",
            on_change=_clear_text_results,
            label_visibility="collapsed",
        )

        # நிகழ்நேர எழுத்து & சொல் எண்ணிக்கை
        _words = len(re.findall(r"[\u0B80-\u0BFFa-zA-Z0-9]+", source))
        st.caption(f"📊 **{len(source)}** எழுத்துகள் • **{_words}** சொற்கள்")

        c1, c2, c3 = st.columns(3)
        basic_clicked = c1.button("எழுத்து / சொல் திருத்தம்", type="primary", use_container_width=True)
        sandhi_clicked = c2.button("சந்திப்பிழை திருத்தம்", use_container_width=True)
        official_clicked = c3.button("அலுவல் மொழிநடை", use_container_width=True)

        c4, c5, c6 = st.columns([1.2, 1.2, 0.7])
        ai_clicked = c4.button("✨ கலப்பின AI திருத்தம்", use_container_width=True)
        audit_clicked = c5.button("🔍 முழுத் தமிழ் ஆய்வு", use_container_width=True)
        if c6.button("🗑️ அழி", use_container_width=True):
            _clear_text_results()
            st.session_state["source_input"] = ""
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

        # பொத்தான் செயல்பாடுகள்
        if basic_clicked:
            _clear_text_results()
            if source.strip():
                corrected, findings = correct_text(source)
                if not findings:
                    from inam.corrector import suggest_word_corrections
                    for word in re.findall(r"[\u0B80-\u0BFF]+", corrected):
                        if len(word) >= 4:
                            for s in suggest_word_corrections(word, limit=2, score_cutoff=80):
                                if s["word"] != word:
                                    findings.append({
                                        "category": "அகராதி பரிந்துரை",
                                        "original": word,
                                        "suggestion": s["word"],
                                        "reason": f"நெருக்கமான சொல் (நம்பிக்கை: {s['score']}%) – பொருளைப் பார்த்து உறுதிப்படுத்தவும்.",
                                    })
                st.session_state["run_id"] += 1
                st.session_state.update(
                    source=source, corrected=corrected, findings=findings, official=None, style_notes=[]
                )
            else:
                st.warning("முதலில் திருத்த வேண்டிய உரையை உள்ளிடவும்.")

        if sandhi_clicked:
            _clear_text_results()
            if source.strip():
                sandhi_fixed, sandhi_notes = check_sandhi(source)
                sandhi_findings = [
                    {
                        "category": "சந்திப்பிழை திருத்தி",
                        "original": "வல்லினம் மிகா இடம்",
                        "suggestion": "வல்லினம் மிகுதல்",
                        "reason": note,
                    }
                    for note in sandhi_notes
                ]
                st.session_state["run_id"] += 1
                st.session_state.update(
                    source=source, corrected=sandhi_fixed, findings=sandhi_findings, official=None, style_notes=[]
                )
            else:
                st.warning("முதலில் உரையை உள்ளிடவும்.")

        if official_clicked:
            _clear_text_results()
            if source.strip():
                corrected, findings = correct_text(source)
                corrected, _ = check_sandhi(corrected)
                formal, notes = convert_to_official_style(corrected)
                st.session_state["run_id"] += 1
                st.session_state.update(
                    source=source, corrected=corrected, findings=findings, official=formal, style_notes=notes
                )
            else:
                st.warning("முதலில் மாற்ற வேண்டிய உரையை உள்ளிடவும்.")

        if audit_clicked:
            if source.strip():
                audit_items = analyze_tamil_text(source)
                if "corrected" not in st.session_state:
                    rule_corrected, rule_findings = correct_text(source)
                    st.session_state.update(
                        source=source, corrected=rule_corrected, findings=rule_findings, official=None, style_notes=[]
                    )
                st.session_state["grammar_audit"] = audit_items
                st.session_state["run_id"] += 1
            else:
                st.warning("முதலில் ஆய்வு செய்ய வேண்டிய தமிழ் உரையை உள்ளிடவும்.")

        if ai_clicked:
            _clear_text_results()
            if not source.strip():
                st.warning("முதலில் மேம்படுத்த வேண்டிய உரையை உள்ளிடவும்.")
            else:
                rule_corrected, rule_findings = correct_text(source)
                rule_corrected, _ = check_sandhi(rule_corrected)

                if not ai_is_configured():
                    st.info("Gemini API Key இல்லை – உள்ளூர் விதிமுறைத் திருத்தம் மட்டும் வழங்கப்பட்டுள்ளது.")
                    st.session_state["run_id"] += 1
                    st.session_state.update(
                        source=source, corrected=rule_corrected, findings=rule_findings, official=None, style_notes=[]
                    )
                else:
                    try:
                        with st.spinner("Gemini AI ஆழ்திருத்தம் நடைபெறுகிறது..."):
                            improved, ai_suggestions = improve_with_ai_detailed(rule_corrected, rule_findings)
                        seen_originals = {r.get("original") for r in rule_findings}
                        combined_findings = rule_findings + [
                            s for s in ai_suggestions if s.get("original") not in seen_originals
                        ]
                        if not combined_findings:
                            combined_findings = [{
                                "category": "Gemini AI ஆய்வு",
                                "original": "உள்ளீட்டு உரை",
                                "suggestion": "உரை செம்மைப்படுத்தப்பட்டது",
                                "reason": "எழுத்து, மயங்கொலி, சந்தி மற்றும் அலுவல் மொழிநடை சரிபார்க்கப்பட்டது.",
                            }]
                        st.session_state["run_id"] += 1
                        st.session_state.update(
                            source=source, corrected=improved, findings=combined_findings, official=None, style_notes=[]
                        )
                    except Exception as exc:
                        st.info(f"Gemini AI வழங்கி பிழை – உள்ளூர் திருத்தம்: {str(exc)[:140]}")
                        st.session_state["run_id"] += 1
                        st.session_state.update(
                            source=source, corrected=rule_corrected, findings=rule_findings, official=None, style_notes=[]
                        )

        # திருத்தப்பட்ட உரைப் பலகை
        if "corrected" in st.session_state:
            rid = st.session_state["run_id"]
            st.markdown('<div class="studio-card">', unsafe_allow_html=True)
            st.markdown('<div class="card-header">✅ திருத்தப் பரிந்துரை (ஏற்கும் முன் மாற்றலாம்)</div>', unsafe_allow_html=True)
            corrected_edit = st.text_area(
                "பரிந்துரைக்கப்பட்ட திருத்தம்",
                value=st.session_state["corrected"],
                height=165,
                key=f"corr_{rid}",
                label_visibility="collapsed",
            )
            a_col, r_col = st.columns(2)
            if a_col.button("✓ திருத்தத்தை ஏற்கவும்", type="primary", use_container_width=True, key=f"accept_{rid}"):
                st.session_state["accepted_text"] = corrected_edit
                st.session_state["accepted_run_id"] = rid
                st.success("திருத்தத்தை ஏற்றுக்கொண்டீர்கள். இப்போது பதிவிறக்கம் செய்யலாம்.")
            if r_col.button("✕ பரிந்துரையை நிராகரி", use_container_width=True, key=f"reject_{rid}"):
                _clear_text_results()
                st.rerun()

            if st.session_state.get("accepted_run_id") == rid:
                st.download_button(
                    "⬇️ ஏற்றுக்கொண்ட உரையைப் பதிவிறக்கவும் – TXT",
                    make_txt(st.session_state["accepted_text"]),
                    "inam-corrected-tamil.txt",
                    "text/plain; charset=utf-8",
                    key=f"download_accepted_{rid}",
                    use_container_width=True,
                )

            if st.session_state.get("official") is not None:
                st.divider()
                st.markdown('<div class="card-header">🏛️ அலுவல் மொழிநடை வரைவு</div>', unsafe_allow_html=True)
                formal_edit = st.text_area(
                    "அலுவல் மொழிநடை",
                    value=st.session_state["official"],
                    height=150,
                    key=f"form_{rid}",
                    label_visibility="collapsed",
                )
                st.download_button(
                    "⬇️ அலுவல் மொழிநடை – TXT",
                    make_txt(formal_edit),
                    "inam-official-style.txt",
                    "text/plain; charset=utf-8",
                    use_container_width=True,
                )
                for note in st.session_state.get("style_notes", []):
                    st.caption("• " + note)
            st.markdown("</div>", unsafe_allow_html=True)

    # வலது பத்தி: AI Assistant & தனித்தனி / மொத்தத் திருத்தப் பரிந்துரைகள்
    with right_col:
        st.markdown('<div class="studio-card">', unsafe_allow_html=True)
        st.markdown('<div class="card-header">✨ AI இலக்கண உதவியாளர் & பரிந்துரைகள்</div>', unsafe_allow_html=True)

        findings_list = st.session_state.get("findings", [])
        audit_items = st.session_state.get("grammar_audit", [])
        all_items = findings_list + audit_items

        # 1. மேலே 'Accept all' பொத்தான் & எண்ணிக்கை
        h_left, h_right = st.columns([1.2, 1])
        h_left.caption(f"🔎 **{len(all_items)}** பரிந்துரைகள் கிடைத்துள்ளன")
        if all_items and h_right.button("✓ அனைத்தையும் ஏற்று (Accept all)", type="primary", use_container_width=True):
            updated_text = st.session_state.get("source_input", "")
            for it in findings_list:
                o = str(it.get("original", "")).strip()
                s = str(it.get("suggestion", "")).strip()
                if o and s and o in updated_text:
                    updated_text = updated_text.replace(o, s, 1)
            st.session_state["source_input"] = updated_text
            st.session_state["source"] = updated_text
            st.session_state["corrected"] = updated_text
            st.session_state["findings"] = []
            st.session_state["grammar_audit"] = []
            st.session_state["run_id"] += 1
            st.rerun()

        st.markdown("<hr style='margin: 10px 0; border-color: #E7E2D8;'>", unsafe_allow_html=True)

        # 2. பிழை இல்லாதபோது பச்சை நிற வெற்றிச் சின்னம்
        if not all_items:
            st.markdown(
                """
                <div style="text-align: center; padding: 48px 16px; color: #166534;">
                    <div style="font-size: 2.6rem; margin-bottom: 8px;">✅</div>
                    <div style="font-weight: 700; font-size: 1.05rem;">பரிந்துரைகள் ஏதும் இல்லை!</div>
                    <div style="font-size: 0.86rem; color: #64748B; margin-top: 4px;">
                        உங்கள் தமிழ் உரை சிறப்பாக உள்ளது.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            # 3. ஒவ்வொரு திருத்தத்தையும் தனித்தனியாக ஏற்கும் அட்டைகள்
            for idx, item in enumerate(all_items):
                cat = _html.escape(str(item.get("category", "இலக்கணக் குறிப்பு")))
                orig = str(item.get("original", "")).strip()
                sugg = str(item.get("suggestion", "")).strip()
                reason = _html.escape(str(item.get("reason", "")))

                diff_html = ""
                if orig and sugg:
                    diff_html = f'<div><span class="wrong-word">{_html.escape(orig)}</span> &nbsp;→&nbsp; <span class="right-word">{_html.escape(sugg)}</span></div>'
                elif sugg:
                    diff_html = f'<div><span class="right-word">{_html.escape(sugg)}</span></div>'

                st.markdown(
                    f"""
                    <div class="suggestion-box">
                        <div class="suggestion-cat">{idx + 1}. {cat}</div>
                        {diff_html}
                        <div class="reason-text">{reason}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # தனித் திருத்தத்தை மட்டும் ஏற்கும் 'Accept' பொத்தான்
                if orig and sugg:
                    btn_col1, btn_col2 = st.columns([1, 1])
                    if btn_col1.button("✓ ஏற்று", key=f"acc_one_{idx}_{st.session_state['run_id']}", use_container_width=True):
                        curr_text = st.session_state.get("source_input", "")
                        if orig in curr_text:
                            curr_text = curr_text.replace(orig, sugg, 1)
                            st.session_state["source_input"] = curr_text
                            st.session_state["source"] = curr_text
                            st.session_state["corrected"] = curr_text
                        if idx < len(findings_list):
                            st.session_state["findings"].pop(idx)
                        else:
                            st.session_state["grammar_audit"].pop(idx - len(findings_list))
                        st.session_state["run_id"] += 1
                        st.rerun()

                    if btn_col2.button("✕ நிராகரி", key=f"ign_one_{idx}_{st.session_state['run_id']}", use_container_width=True):
                        if idx < len(findings_list):
                            st.session_state["findings"].pop(idx)
                        else:
                            st.session_state["grammar_audit"].pop(idx - len(findings_list))
                        st.session_state["run_id"] += 1
                        st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

# =========================================================
# தாவல் 2: அலுவல் ஆவணம்
# =========================================================
with tab_docs:
    st.markdown('<div class="studio-card">', unsafe_allow_html=True)
    st.subheader("📂 மாதிரி அலுவல் கோப்பைப் பதிவேற்றி அதன் தன்மைக்கு ஏற்பப் புதிய ஆவணம் உருவாக்கல்")
    top_c1, top_c2, top_c3 = st.columns([1.2, 1, 1])
    doc_options = ["தானியங்கி (பதிவேற்றிய கோப்பின் தன்மைக்கு ஏற்ப)"] + list(DOCUMENT_TYPES.keys())
    kind = top_c1.selectbox("புதிய ஆவண வகை", doc_options)
    output_language = top_c2.selectbox(
        "வெளியீட்டு மொழி",
        [
            "தமிழ் (மாதிரி ஆங்கிலத்தில் இருந்தாலும் தமிழில் வடிவமைக்க)",
            "மாதிரி கோப்பின் மொழியிலேயே (Same as Sample)",
            "ஆங்கிலம் (English Official Style)",
        ],
    )
    sample_file = top_c3.file_uploader(
        "மாதிரி அலுவல் கோப்பு (PDF / DOCX / TXT)",
        type=["pdf", "docx", "txt"],
        key="official_template_upload",
    )
    if sample_file is not None and not _check_upload_size(sample_file, "மாதிரி கோப்பு"):
        sample_file = None

    h1, h2 = st.columns(2)
    office = h1.text_input("அலுவலகம் / துறை (எ.கா: தமிழ்நாடு அரசு – போக்குவரத்துத் துறை)")
    reference = h2.text_input("ந.க.எண் / சுற்றறிக்கை எண் (R.No. / Circular No.)")
    date = h1.text_input("நாள் (Dated)", placeholder="எ.கா: 21.12.2026")
    place = h2.text_input("இடம் (Place)", placeholder="எ.கா: சென்னை-5 / கோயம்புத்தூர்")
    subject = st.text_input("பொருள் (Sub)", placeholder="ஆவணத்தின் மையப் பொருளை உள்ளிடவும்...")
    ref_docs = st.text_area("பார்வை (Ref)", height=75)
    body = st.text_area("உள்ளே தரவேண்டிய குறிப்புகள் & விதிகள்", height=160)
    with st.expander("அட்டவணை விவரங்கள் / கூடுதல் உட்பிரிவுகள் (தேவைப்படின்)"):
        table_details = st.text_area("அட்டவணை அல்லது கூடுதல் விவரங்கள்", height=100)
    f1, f2 = st.columns(2)
    recipient = f1.text_area("பெறுநர் பட்டியல் (To)", height=95)
    signatory = f2.text_area("கையொப்பமிடுபவர் / பதவி & ஆணைப்படி", height=95)

    if st.button("✨ பதிவேற்றிய கோப்பின் தன்மைக்கு ஏற்ப ஆவணம் உருவாக்கு", type="primary", disabled=(sample_file is None and not body.strip())):
        details = {
            "ஆவண வகை": kind, "வெளியீட்டு மொழி": output_language, "அலுவலகம் / துறை": office,
            "ந.க.எண் / Circular No.": reference, "நாள்": date, "இடம்": place,
            "பொருள் (Sub)": subject, "பார்வை (Ref)": ref_docs,
            "உள்ளே தரவேண்டிய குறிப்புகள் / விதிகள்": body,
            "அட்டவணை / கூடுதல் விவரங்கள்": table_details,
            "பெறுநர் பட்டியல் (To)": recipient, "கையொப்பமிடுபவர் / பதவி": signatory,
        }
        try:
            with st.spinner("மாதிரி கோப்பின் கட்டமைப்பைப் பகுப்பாய்ந்து புதிய ஆவணத்தை உருவாக்குகிறது..."):
                st.session_state["doc"] = generate_document_from_template(
                    sample_bytes=sample_file.getvalue() if sample_file else b"",
                    filename=sample_file.name if sample_file else "",
                    doc_type=kind, details=details,
                )
            st.session_state["doc_run_id"] += 1
            st.success("புதிய அலுவல் ஆவணம் உருவாக்கப்பட்டது!")
        except Exception as exc:
            st.error(f"ஆவணத்தை உருவாக்க முடியவில்லை: {exc}")

    if "doc" in st.session_state:
        drid = st.session_state["doc_run_id"]
        document_edit = st.text_area("ஆவண வரைவு", value=st.session_state["doc"], height=320, key=f"doc_edit_{drid}")
        st.session_state["doc"] = document_edit
        d1, d2, d3 = st.columns(3)
        d1.download_button("📥 Word (.docx)", make_docx(document_edit), "inam-official-document.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", type="primary", use_container_width=True)
        d2.download_button("📄 TXT", make_txt(document_edit), "inam-official-document.txt", "text/plain; charset=utf-8", use_container_width=True)
        d3.download_button("🌐 HTML (PDF)", make_html(document_edit), "inam-official-document.html", "text/html; charset=utf-8", use_container_width=True)

    with st.expander("மாதிரி கோப்பு இல்லாமல் எளிய அடிப்படை ஆவணம் உருவாக்க"):
        basic_kind = st.selectbox("அடிப்படை ஆவண வகை", list(DOCUMENT_TYPES.keys()), key="basic_kind")
        b1, b2 = st.columns(2)
        basic_office = b1.text_input("அலுவலகம்", key="basic_office")
        basic_recipient = b1.text_input("பெறுநர்", key="basic_recipient")
        basic_date = b1.text_input("நாள்", key="basic_date")
        basic_ref = b2.text_input("ந.க.எண்", key="basic_ref")
        basic_subject = b2.text_input("பொருள்", key="basic_subject")
        basic_place = b2.text_input("இடம்", key="basic_place")
        basic_body = st.text_area("உள்ளடக்கம்", key="basic_body")
        basic_sign = st.text_input("கையொப்பமிடுபவர் / பதவி", key="basic_sign")
        if st.button("அடிப்படை ஆவண வரைவை உருவாக்கு"):
            st.session_state["doc"] = build_document(basic_kind, basic_office, basic_recipient, basic_date, basic_ref, basic_subject, basic_body, basic_place, basic_sign)
            st.session_state["doc_run_id"] += 1
    st.markdown("</div>", unsafe_allow_html=True)

# =========================================================
# தாவல் 3: தட்டச்சு & குரல்
# =========================================================
with tab_typing:
    t_sub_stt, t_sub1, t_sub2, t_sub3 = st.tabs([
        "🎙️ குரல் தட்டச்சு & ஆவண உருவாக்கம்",
        "⌨️ ஒலிப்பு & திரை விசைப்பலகை",
        "🔄 குறியேற்ற மாற்றி (Encoding)",
        "🔤 ஒருங்குறி எழுத்துருக்கள்",
    ])
    with t_sub_stt:
        _render_live_voice_typing_board()
        st.divider()
        st.subheader("📄 குரல் செய்தியை ஆவணமாக வடிவமைத்து Word (.docx) பதிவிறக்கம்")
        voice_raw_input = st.text_area("குரல் வழித் தட்டச்சு செய்த செய்தி", height=130, key="voice_doc_source")
        v1, v2, v3 = st.columns([1.2, 1, 1])
        voice_doc_style = v1.selectbox("ஆவண வடிவம்", ["தானியங்கி (செய்தியின் தன்மைக்கு ஏற்ப)", "சுற்றறிக்கை (Circular)", "பரப்புரை / செய்தி அறிக்கை", "அரசு அறிக்கை / அரசாணை", "அலுவல் கடிதம்", "குறிப்பாணை", "கூட்டறிக்கை"])
        voice_office = v2.text_input("அலுவலகம் / அமைப்பு")
        voice_place_date = v3.text_input("இடம் & நாள்")
        if st.button("✨ செய்திக்கு ஏற்ப வடிவமைத்து ஆவணம் உருவாக்கு", type="primary"):
            if voice_raw_input.strip():
                with st.spinner("அலுவல் ஆவணம் உருவாக்கப்படுகிறது..."):
                    st.session_state["voice_formatted_doc"] = format_voice_to_document(voice_raw_input, voice_doc_style, voice_office, voice_place_date)
                st.success("ஆவணம் வடிவமைக்கப்பட்டது!")
        if st.session_state["voice_formatted_doc"]:
            f_edit = st.text_area("வடிவமைக்கப்பட்ட ஆவண வரைவு", value=st.session_state["voice_formatted_doc"], height=280, key="voice_formatted_editor")
            st.session_state["voice_formatted_doc"] = f_edit
            dl1, dl2, dl3 = st.columns(3)
            dl1.download_button("📥 Word (.docx)", make_docx(f_edit), "inam-voice-official-document.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", type="primary", use_container_width=True)
            dl2.download_button("📄 TXT", make_txt(f_edit), "inam-voice-official-document.txt", "text/plain; charset=utf-8", use_container_width=True)
            dl3.download_button("🌐 HTML", make_html(f_edit), "inam-voice-official-document.html", "text/html; charset=utf-8", use_container_width=True)
        with st.expander("பதிவுசெய்த ஒலிக்கோப்பை (.webm, .mp3, .wav) Gemini AI மூலம் உரையாக மாற்ற"):
            cm, cu = st.columns(2)
            rec = cm.audio_input("ஒலிவாங்கி வழி பதிவு செய்க")
            up = cu.file_uploader("ஒலிக்கோப்பைப் பதிவேற்றவும்", type=["webm", "wav", "mp3", "m4a", "ogg", "opus", "aac", "flac"], key="stt_file_upload")
            act = rec or up
            if st.button("ஒலிக்கோப்பைத் தமிழ் உரையாக மாற்று", disabled=(not ai_is_configured() or act is None)):
                res = transcribe_tamil_audio(act.getvalue(), getattr(act, "type", "audio/wav"), getattr(act, "name", ""))
                st.session_state["stt_result"] = res
                st.session_state["voice_doc_source"] = res
                st.rerun()

    with t_sub1:
        phonetic_in = st.text_input("ஆங்கில எழுத்துகளில் தட்டச்சு செய்க (எ.கா: thamizh aluval uthavi)")
        if phonetic_in:
            st.success(f"**தமிழ் வெளியீடு:** {phonetic_to_tamil(phonetic_in)}")
        vowels = ["அ", "ஆ", "இ", "ஈ", "உ", "ஊ", "எ", "ஏ", "ஐ", "ஒ", "ஓ", "ஔ", "ஃ"]
        consonants = ["க", "ங", "ச", "ஞ", "ட", "ண", "த", "ந", "ப", "ம", "ய", "ர", "ல", "வ", "ழ", "ள", "ற", "ன"]
        signs = ["ா", "ி", "ீ", "ு", "ூ", "ெ", "ே", "ை", "ொ", "ோ", "ௌ", "்"]
        v_cols = st.columns(len(vowels))
        for i, ch in enumerate(vowels):
            if v_cols[i].button(ch, key=f"v_{i}"): st.session_state["kbd_buffer"] += ch
        c_cols = st.columns(9)
        for i, ch in enumerate(consonants):
            if c_cols[i % 9].button(ch, key=f"c_{i}"): st.session_state["kbd_buffer"] += ch
        s_cols = st.columns(len(signs))
        for i, ch in enumerate(signs):
            if s_cols[i].button(ch, key=f"s_{i}"): st.session_state["kbd_buffer"] += ch
        k1, k2, k3 = st.columns(3)
        if k1.button("இடைவெளி", use_container_width=True): st.session_state["kbd_buffer"] += " "
        if k2.button("பின்னழி", use_container_width=True): st.session_state["kbd_buffer"] = st.session_state["kbd_buffer"][:-1]
        if k3.button("முழுவதும் அழி", use_container_width=True): st.session_state["kbd_buffer"] = ""
        st.text_area("விசைப்பலகை உரைப் பெட்டி", key="kbd_buffer", height=120)

    with t_sub2:
        enc_mode = st.selectbox("மாற்றும் வகை", ["Bamini (பாமினி) -> Unicode (ஒருங்குறி)", "Unicode -> Bamini (பாமினி)", "TSCII -> Unicode (ஒருங்குறி)", "Unicode -> TSCII", "TAB -> Unicode (ஒருங்குறி)", "Unicode -> TAB", "TAM -> Unicode (ஒருங்குறி)", "Unicode -> TAM"])
        enc_in = st.text_area("மாற்ற வேண்டிய உரை", height=140, key="enc_in")
        if st.button("குறியேற்றம் மாற்று", type="primary") and enc_in.strip():
            st.text_area("மாற்றப்பட்ட உரை", value=convert_encoding(enc_in, enc_mode), height=140)

    with t_sub3:
        font = st.selectbox("எழுத்துரு", ["Noto Sans Tamil", "Marutham", "Noto Serif Tamil", "Latha", "Vijaya", "Kavivanar"])
        sample = st.text_input("மாதிரி உரை", value="யாதும் ஊரே யாவரும் கேளிர் – இனம் தமிழ் அலுவல் உதவி")
        st.markdown(f'<div style="font-family: \'{font}\', \'Noto Sans Tamil\', sans-serif; font-size: 24px; padding: 16px; border: 1px solid #e7e2d8; border-radius: 12px; background: #fff;">{_html.escape(sample)}</div>', unsafe_allow_html=True)

# =========================================================
# தாவல் 4: சொல் & அகராதி
# =========================================================
with tab_lang_tools:
    col_l1, col_l2 = st.columns(2)
    with col_l1:
        st.subheader("தமிழ்ச்சொல் சுட்டி")
        pq = st.text_input("தொடக்க எழுத்துகள் (எ.கா: அலு, சுற்)")
        if pq:
            for w in suggest_tamil_words(pq):
                st.write(f"• **{w}** — {TAMIL_DICTIONARY.get(w, {}).get('meaning', '')}")
        st.divider()
        st.subheader("தமிழ் - ஆங்கில அகராதி")
        dq = st.text_input("சொல்லை உள்ளிடவும்", key="dict_q")
        if dq:
            res = lookup_dictionary(dq)
            if isinstance(res, dict) and "meaning" in res:
                st.success(f"**பொருள்:** {res['meaning']}")
                st.write("**ஆங்கிலம்:** " + res.get("english", ""))
            elif isinstance(res, dict):
                for k, v in res.items():
                    st.write(f"**{k}** ({v.get('english', '')}): {v.get('meaning', '')}")
            else:
                st.warning("உள்ளூர் அகராதியில் இல்லை.")
    with col_l2:
        st.subheader("அகரவரிசைப்படுத்தம்")
        si = st.text_area("வரிக்கு ஒன்றாக உள்ளிடவும்", height=200)
        so = st.radio("வரிசை முறை", ["அ → ன", "ன → அ"], horizontal=True)
        if st.button("அகரவரிசைப்படுத்து", type="primary") and si.strip():
            st.text_area("பட்டியல்", value="\n".join(sort_tamil_lines(si.splitlines(), reverse=(so == "ன → அ"))), height=180)

# =========================================================
# தாவல் 5: ஆய்வு & எண் மாற்றி
# =========================================================
with tab_research:
    r1, r2, r3 = st.tabs(["சொல்லடைவு", "துணைநூற்பட்டியல்", "எண் ↔ எழுத்து மாற்றி"])
    with r1:
        idx_t = st.text_area("உரை", height=160, key="idx_text")
        ml = st.slider("குறைந்தபட்ச எழுத்து எண்ணிக்கை", 1, 6, 2)
        if st.button("சொல்லடைவு உருவாக்கு", type="primary") and idx_t.strip():
            rows = build_word_index(idx_t, min_length=ml)
            st.write(f"**தனித்த சொற்கள்:** {len(rows)}")
            st.dataframe(rows, use_container_width=True)
    with r2:
        bc1, bc2 = st.columns(2)
        ba = bc1.text_input("ஆசிரியர் பெயர்")
        bt = bc1.text_input("நூல் / கட்டுரைத் தலைப்பு")
        bp = bc2.text_input("பதிப்பகம் / ஆய்விதழ்")
        bpl = bc2.text_input("வெளியீட்டு இடம்")
        by = bc1.text_input("ஆண்டு")
        bs = bc2.selectbox("மேற்கோள் நடை", ["தமிழ் ஆய்வு நடை (Inam Style)", "APA 7th Style", "MLA 9th Style"])
        if st.button("பட்டியலில் சேர்", type="primary") and ba and bt and by:
            st.session_state["bib_list"].append(format_bibliography(ba, by, bt, bp, bpl, bs))
            st.success("சேர்க்கப்பட்டது.")
        if st.session_state["bib_list"]:
            sb = sort_tamil_lines(st.session_state["bib_list"])
            for i, item in enumerate(sb, 1): st.markdown(f"{i}. {item}")
            st.download_button("துணைநூற்பட்டியல் – TXT", make_txt("\n".join(sb)), "inam-bibliography.txt", "text/plain; charset=utf-8")
    with r3:
        nc1, nc2 = st.columns(2)
        nv = nc1.number_input("எண்", min_value=0, max_value=999_999_999, value=2026)
        nc1.success(f"**தமிழ் எழுத்தில்:** {number_to_tamil_words(int(nv))}")
        wv = nc2.text_input("தமிழ் எண்ணுப் பெயர்", value="இரண்டு ஆயிரத்து இருபத்து ஆறு")
        if wv.strip():
            nc2.info(f"**எண் வடிவில்:** {tamil_words_to_number(wv):,}")

# =========================================================
# தாவல் 6: வழிகாட்டி
# =========================================================
with tab_guide:
    st.markdown('<div class="studio-card">', unsafe_allow_html=True)
    st.subheader("பயன்பாட்டு வழிகாட்டி – இனம் 4.4")
    st.markdown("""
- **மொழித்திருத்தம் (Writing Studio):** இடதுபுறம் தமிழ் உரையை உள்ளிட்டுத் திருத்த, வலதுபுறம் பிழைப் பரிந்துரைகள் அட்டைகளாகத் தோன்றும். **✓ ஏற்று**, **✕ நிராகரி**, **✓ அனைத்தையும் ஏற்று** பொத்தான்கள் மூலம் உடனுக்குடன் உரையைத் திருத்தலாம்.
- **அலுவல் ஆவணம்:** அரசுச் சுற்றறிக்கை (PDF), DOCX, TXT மாதிரி கோப்புகளிலிருந்து புதிய Word (.docx) ஆவணம் உருவாக்கலாம்.
- **தட்டச்சு & குரல்:** நேரடிக் குரல் தட்டச்சு, குரல் செய்தி → Word (.docx) ஆவணம், குறியேற்ற மாற்றி, ஒருங்குறி எழுத்துருக்கள்.
- **கோப்பு அளவு வரம்பு:** அதிகபட்சம் **10MB**.
""")
    st.markdown("</div>", unsafe_allow_html=True)

# =========================================================
# தாவல் 7: மூல ஆதாரங்கள்
# =========================================================
with tab_sources:
    st.markdown('<div class="studio-card">', unsafe_allow_html=True)
    st.subheader("📚 மூல ஆதாரங்கள் & தமிழ் இயற்கை மொழி ஆய்வுத் தொகுப்புகள்")
    st.markdown("""
1. **தொல்காப்பியம் & நன்னூல் சந்தி விதிகள்** (`TamilSandhi` – 20 விதிகள்)
2. **எழுவாய்–பயனிலை இயைபு & காலப் பொருத்த விதிகள்** (`inam/grammar_rules.py`)
3. **Fuzzy & Character N-gram சொல் திருத்தி** (`difflib` & N-gram Index)
4. **SymSpell & Levenshtein சூழல் சார்ந்த சொல் திருத்தி** (`TamilSymSpellBigramChecker`)
5. **மயங்கொலி & ஆழ்கற்றல் மொழி மாதிரிகள்** (`TamilMayangoliSpell-mT5` & Google Gemini API)
6. **MOZHI தமிழ் இலக்கண அறிவுத்தளம்** (`inamtamil.com` / இனம் ஆய்விதழ்)
""")
    st.markdown("</div>", unsafe_allow_html=True)
