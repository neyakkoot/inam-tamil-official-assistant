"""
inam/ai_assistant.py – பதிப்பு 4.2
Ultra-fast Gemini integration with Template Structure Analysis & Offline Fallback.

முக்கிய மேம்பாடுகள்:
- DEFAULT_MODEL = "gemini-3.8-flash" (தற்போதைய நிலையான Flash மாதிரி)
- FALLBACK_MODELS = ("gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash",
                     "gemini-3.5-flash", "gemini-flash-latest")
- 404 NOT_FOUND (நிறுத்தப்பட்ட மாதிரி) → உடனடி அடுத்த மாதிரிக்கு மாற்றம்
- 429 RESOURCE_EXHAUSTED → quota பிழை, உடனடி offline fallback
- generate_document_from_template: sample_bytes காலியாக இருந்தாலும் offline fallback
- format_voice_to_document: "தானியங்கி" → auto-detect
- transcribe_tamil_audio: MIME detection + filename fallback
- _offline_template_fallback: public __all__-இல்
- retrieve_mozhi_context: Chroma/LaBSE (optional) + lexical fallback
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from io import BytesIO
from pathlib import Path


# ===========================================================================
# Configuration – தற்போதைய கிடைக்கக்கூடிய மாதிரிகள்
# ===========================================================================
DEFAULT_MODEL = "gemini-3.8-flash"

# Fallback வரிசை: நிலையான → alias → பாரம்பரியம் (404 ஐத் தவிர்க்க)
FALLBACK_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-flash-latest",
)

# நிறுத்தப்பட்ட / 404 தரக்கூடிய மாதிரிகள் – விரைவாகத் தவிர்க்க
_DEPRECATED_MODELS = {
    "gemini-1.5-flash",
    "gemini-1.5-pro",
    "gemini-1.0-pro",
    "gemini-pro",
    "gemini-2.0-flash",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
}


def _secret(name: str, default: str = "") -> str:
    """Streamlit secrets → environment → default."""
    try:
        import streamlit as st
        value = st.secrets.get(name, "")
        if value:
            return str(value).strip()
    except Exception:
        pass
    return os.getenv(name, default).strip()


def get_gemini_api_key() -> str:
    return _secret("GEMINI_API_KEY")


def get_ai_model() -> str:
    """
    பயன்படுத்தப்படும் Gemini மாதிரி.
    - சூழல்/Secrets-இல் GEMINI_MODEL அமைக்கப்பட்டிருந்தால் அதைப் பயன்படுத்து
    - ஆனால் நிறுத்தப்பட்ட மாதிரி (gemini-1.5-flash போன்று) எனில்
      DEFAULT_MODEL-க்கு மாற்று
    """
    model = _secret("GEMINI_MODEL", DEFAULT_MODEL) or DEFAULT_MODEL
    if model in _DEPRECATED_MODELS:
        return DEFAULT_MODEL
    return model


def ai_is_configured() -> bool:
    return bool(get_gemini_api_key())


def hybrid_capabilities() -> dict:
    """Report optional components without importing heavyweight models."""
    import importlib.util
    return {
        "gemini": ai_is_configured(),
        "indic_nlp": importlib.util.find_spec("indicnlp") is not None,
        "rapidfuzz": importlib.util.find_spec("rapidfuzz") is not None,
        "transformers": importlib.util.find_spec("transformers") is not None,
        "sentence_transformers": importlib.util.find_spec("sentence_transformers") is not None,
        "chromadb": importlib.util.find_spec("chromadb") is not None,
        "indicxlit": importlib.util.find_spec("ai4bharat") is not None,
    }


# ===========================================================================
# MOZHI context retrieval (optional)
# ===========================================================================
def retrieve_mozhi_context(query: str, max_chars: int = 7000) -> str:
    kb_path = os.getenv("MOZHI_KB_PATH", "").strip()
    if not kb_path:
        return ""
    path = Path(kb_path).expanduser()
    if not path.is_file():
        return ""
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""

    sections = [part.strip() for part in re.split(r"(?=^#{1,4} )", content, flags=re.MULTILINE) if part.strip()]
    sections = [part for part in sections if len(part) > 80]
    if not sections:
        sections = [content[i:i + 1200] for i in range(0, len(content), 1200)]

    # Vector retrieval (optional)
    try:
        import chromadb
        from sentence_transformers import SentenceTransformer
        model_name = os.getenv("MOZHI_EMBEDDING_MODEL", "sentence-transformers/LaBSE")
        model = SentenceTransformer(model_name)
        db_path = os.getenv("MOZHI_VECTOR_DB_PATH", str(path.parent / ".inam_mozhi_vectors"))
        client = chromadb.PersistentClient(path=db_path)
        collection = client.get_or_create_collection(
            name="mozhi_tamil_grammar", metadata={"hnsw:space": "cosine"}
        )
        source_id = str(path.resolve())
        indexed = collection.get(where={"source": source_id}, include=[])
        if not indexed.get("ids"):
            ids = [f"mozhi-{i}" for i in range(len(sections))]
            embeddings = model.encode(sections, normalize_embeddings=True).tolist()
            collection.add(
                ids=ids, documents=sections, embeddings=embeddings,
                metadatas=[{"source": source_id, "section": i} for i in range(len(sections))],
            )
        query_embedding = model.encode([query], normalize_embeddings=True).tolist()[0]
        result = collection.query(query_embeddings=[query_embedding], n_results=min(5, len(sections)))
        documents = (result.get("documents") or [[]])[0]
        if documents:
            return "\n\n---\n\n".join(documents)[:max_chars]
    except Exception:
        pass

    # Lexical fallback
    terms = {term for term in re.findall(r"[\u0B80-\u0BFF]{2,}", query) if len(term) > 1}
    if not terms:
        return ""
    ranked: list[tuple[int, str]] = []
    for section in sections:
        score = sum(section.count(term) for term in terms)
        if score:
            ranked.append((score, section))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return "\n\n---\n\n".join(section for _, section in ranked[:4])[:max_chars]


# ===========================================================================
# Gemini client
# ===========================================================================
def _new_client():
    key = get_gemini_api_key()
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY அமைக்கப்படவில்லை. Streamlit Secrets-இல் API Key-ஐ அமைக்கவும்."
        )
    from google import genai
    from google.genai import types
    try:
        return genai.Client(
            api_key=key,
            http_options=types.HttpOptions(timeout=25000),
        )
    except Exception:
        return genai.Client(api_key=key)


def _fast_config():
    try:
        from google.genai import types
        return types.GenerateContentConfig(
            temperature=0.15,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )
    except Exception:
        return None


def _is_model_not_found(err_str: str) -> bool:
    """404 / NOT_FOUND / is not found பிழையா?"""
    return (
        "404" in err_str
        or "NOT_FOUND" in err_str
        or "is not found" in err_str
        or "not supported for generateContent" in err_str
    )


def _is_quota_error(err_str: str) -> bool:
    """429 / RESOURCE_EXHAUSTED quota பிழையா?"""
    return (
        "429" in err_str
        or "RESOURCE_EXHAUSTED" in err_str
        or "quota" in err_str.lower()
    )


def _call_gemini(contents, fast_mode: bool = True, preferred_models=None) -> str:
    """
    Gemini மாதிரிகளில் அதிவேக இயக்கம்.
    - 404 NOT_FOUND (நிறுத்தப்பட்ட மாதிரி) → உடனடி அடுத்த மாதிரி
    - 429 RESOURCE_EXHAUSTED (quota) → QUOTA_OR_BUSY RuntimeError
    """
    primary_model = get_ai_model()
    if preferred_models:
        models_to_try = list(preferred_models)
    else:
        models_to_try = [primary_model, *FALLBACK_MODELS]

    # Duplicate + deprecated வடிகட்டல்
    unique_models: list[str] = []
    for m in models_to_try:
        if not m:
            continue
        if m in _DEPRECATED_MODELS and m != primary_model:
            continue
        if m not in unique_models:
            unique_models.append(m)

    # primary_model deprecated ஆனால் fallback-ஐச் சேர்
    if not unique_models:
        unique_models = list(FALLBACK_MODELS)

    config = _fast_config() if fast_mode else None
    last_error: Exception | None = None
    client = _new_client()
    quota_hit = False

    try:
        for model_name in unique_models:
            for attempt in range(2):
                if attempt > 0:
                    time.sleep(0.8)
                try:
                    kwargs = {"model": model_name, "contents": contents}
                    if config is not None:
                        kwargs["config"] = config
                    response = client.models.generate_content(**kwargs)
                    answer = (getattr(response, "text", None) or "").strip()
                    if answer:
                        return answer
                except Exception as exc:
                    last_error = exc
                    err_str = str(exc)

                    # 404 NOT_FOUND → இந்த மாதிரி இல்லை → அடுத்த மாதிரி
                    if _is_model_not_found(err_str):
                        break

                    # 429 RESOURCE_EXHAUSTED → quota → உடனடி நிறுத்தம்
                    if _is_quota_error(err_str):
                        quota_hit = True
                        break

                    # பிற பிழை → அடுத்த attempt
                    continue

            # 429 வந்தால் அடுத்த மாதிரியையும் முயற்சிக்காமல் நிறுத்து
            if quota_hit:
                break
    finally:
        try:
            client.close()
        except Exception:
            pass

    if quota_hit:
        raise RuntimeError(f"QUOTA_OR_BUSY: {last_error}")
    raise RuntimeError(f"MODEL_NOT_FOUND: {last_error}")


# ===========================================================================
# Offline fallback – voice to document
# ===========================================================================
def _offline_format_voice_document(
    spoken_text: str,
    doc_style: str,
    office_name: str = "",
    place_date: str = "",
) -> str:
    """Gemini வரம்பு முடிந்தாலும் உள்ளூர் விதிகளுடன் அலுவல் ஆவணமாக வடிவமைக்கும்."""
    from inam.corrector import correct_text, convert_to_official_style
    from inam.tamil_tools import check_sandhi

    cleaned, _ = correct_text(spoken_text.strip())
    cleaned, _ = check_sandhi(cleaned)
    formal_body, _ = convert_to_official_style(cleaned)

    resolved_style = doc_style
    if "தானியங்கி" in doc_style:
        if any(k in formal_body for k in ("விருது", "செய்தியாளர்", "விழா", "நிகழ்வு", "பத்திரிகை", "பொதுமக்கள்", "அழைப்பு")):
            resolved_style = "பரப்புரை / செய்தி அறிக்கை"
        elif any(k in formal_body for k in ("அரசாணை", "அரசு", "ஆணை", "மாவட்ட ஆட்சியர்", "துறைச் செயலாளர்")):
            resolved_style = "அரசு அறிக்கை / ஆணை"
        elif any(k in formal_body for k in ("கூட்டம்", "தீர்மானம்", "உறுப்பினர்கள்", "தலைமையில்")):
            resolved_style = "கூட்டறிக்கை"
        elif any(k in formal_body for k in ("அனுப்புநர்", "பெறுநர்", "ஐயா", "வேண்டுகோள்")):
            resolved_style = "அலுவல் கடிதம்"
        else:
            resolved_style = "சுற்றறிக்கை"

    today_str = place_date.strip() if place_date.strip() else datetime.now().strftime("%d.%m.%Y")
    org_header = office_name.strip() if office_name.strip() else "[அலுவலகம் / நிறுவனத்தின் பெயர்]"

    first_sentence = re.split(r"[.\n]", formal_body.strip())[0].strip()
    if len(first_sentence) > 95:
        first_sentence = first_sentence[:92].rsplit(" ", 1)[0] + "..."

    if "பரப்புரை" in resolved_style or "செய்தி" in resolved_style:
        return (
            f"{org_header}\n"
            f"செய்தி / பரப்புரை அறிக்கை\n"
            f"இடம் & நாள்: {today_str}\n"
            f"{'-' * 55}\n\n"
            f"தலைப்பு: {first_sentence}\n\n"
            f"    {formal_body}\n\n"
            f"வெளியீடு:\n"
            f"மக்கள் தொடர்பு / ஒருங்கிணைப்பாளர்\n"
            f"{org_header}"
        )

    if "அரசு" in resolved_style:
        return (
            f"தமிழ்நாடு அரசு\n"
            f"{org_header}\n\n"
            f"அரசு அறிக்கை / செயல்முறை ஆணை\n"
            f"ந.க.எண்: [எண் நிரப்பப்பட வேண்டும்]                நாள்: {today_str}\n"
            f"{'-' * 55}\n"
            f"பொருள்: {first_sentence} – தொடர்பாக.\n\n"
            f"ஆணை:\n"
            f"    {formal_body}\n\n"
            f"                              அலுவலகத் தலைவர் / இயக்குநர்\n"
            f"                              {org_header}"
        )

    if "கூட்டறிக்கை" in resolved_style:
        return (
            f"{org_header}\n"
            f"கூட்டறிக்கை (Minutes of Meeting)\n"
            f"இடம் & நாள்: {today_str}\n"
            f"{'-' * 55}\n"
            f"பொருள்: {first_sentence}\n\n"
            f"கூட்டத்தில் விவாதிக்கப்பட்டு எடுக்கப்பட்ட முடிவுகள்:\n"
            f"1. {formal_body}\n\n"
            f"ஒருங்கிணைப்பாளர்                                  தலைவர்"
        )

    if "அலுவல் கடிதம்" in resolved_style:
        return (
            f"அனுப்புநர்\n"
            f"    {org_header}\n\n"
            f"பெறுநர்\n"
            f"    [பெறுநர் பதவி மற்றும் முகவரி]\n\n"
            f"ந.க.எண்: [எண்]                                  நாள்: {today_str}\n\n"
            f"ஐயா / அம்மையீர்,\n"
            f"    பொருள்: {first_sentence} – சார்பு.\n\n"
            f"    {formal_body}\n\n"
            f"                                        தங்கள் உண்மையுள்ள,\n"
            f"                                        [கையொப்பம் / பதவி]"
        )

    return (
        f"{org_header}\n"
        f"சுற்றறிக்கை\n"
        f"ந.க.எண்: [எண் நிரப்பப்பட வேண்டும்]                நாள்: {today_str}\n"
        f"{'-' * 55}\n"
        f"பொருள்: {first_sentence} – தொடர்பாக.\n\n"
        f"    {formal_body}\n\n"
        f"    அனைவரும் இதனைக் கவனத்தில் கொண்டு உரிய நடவடிக்கை மேற்கொள்ளுமாறு "
        f"கேட்டுக்கொள்ளப்படுகிறார்கள்.\n\n"
        f"                                        இயக்குநர் / அலுவலகத் தலைவர்\n"
        f"                                        {org_header}"
    )


# ===========================================================================
# format_voice_to_document
# ===========================================================================
def format_voice_to_document(
    spoken_text: str,
    doc_style: str = "தானியங்கி (செய்தியின் தன்மைக்கு ஏற்ப)",
    office_name: str = "",
    place_date: str = "",
) -> str:
    """குரல் வழித் தட்டச்சு உரையை அலுவல் ஆவணமாக வடிவமை."""
    if not spoken_text.strip():
        raise ValueError("உரை காலியாக உள்ளது.")

    if get_gemini_api_key():
        prompt = f"""
நீங்கள் தமிழ்நாடு அரசு, பல்கலைக்கழகம் மற்றும் மக்கள் தொடர்புத் துறையின் மூத்த தமிழ் ஆவண வடிவமைப்பாளர்.

பயனர் குரல் வழியாகப் பேசித் தட்டச்சு செய்த மூல உரை கீழே கொடுக்கப்பட்டுள்ளது.
தேர்ந்தெடுக்கப்பட்ட ஆவண வடிவம்: **{doc_style}**
அலுவலகம் / அமைப்பு: {office_name or "செய்திக்கு ஏற்ப அமைக்கவும்"}
இடம் / நாள்: {place_date or "செய்திக்கு ஏற்ப அமைக்கவும்"}

கட்டாய விதிகள்:
1. **"தானியங்கி (செய்தியின் தன்மைக்கு ஏற்ப)"** எனத் தேர்ந்தெடுக்கப்பட்டிருந்தால், உள்ளீட்டுச் செய்தி எதைப் பற்றியது என்பதைப் பகுப்பாய்ந்து—அது **சுற்றறிக்கை**, **பரப்புரை / செய்தி அறிக்கை**, **அரசு அறிக்கை / ஆணை**, **அலுவல் கடிதம்**, அல்லது **கூட்டறிக்கை** ஆகியவற்றில் எதற்குப் பொருந்துமோ அந்தத் துல்லியமான வடிவமைப்பைத் தேர்ந்தெடுத்து உருவாக்கவும்.
2. குரல் தட்டச்சில் ஏற்படும் ஒலிப்புப் பிழைகள், மயங்கொலிப் பிழைகள் (ண/ந/ன, ல/ள/ழ, ர/ற), சந்திப் பிழைகள் மற்றும் பேச்சுவழக்குச் சொற்களைக் களைந்து **தூய செந்தமிழ் அலுவல் நடையில்** எழுதவும்.
3. தலைப்பு, ந.க.எண் / அறிக்கை எண், நாள், பொருள், தெளிவான பத்திகள், மற்றும் கையொப்பம் / வெளியீட்டாளர் பகுதியை முறையாக அமைக்கவும்.
4. முன்னுரை அல்லது விளக்கம் எதுவுமின்றி, நேரடியாக Word ஆவணத்தில் அச்சிடத் தகுந்த இறுதி ஆவண உரையை மட்டும் வழங்கவும்.

குரல் வழித் தட்டச்சு செய்த செய்தி:
{spoken_text}
"""
        try:
            return _call_gemini(prompt, fast_mode=True)
        except Exception:
            pass

    return _offline_format_voice_document(spoken_text, doc_style, office_name, place_date)


# ===========================================================================
# improve_with_ai / detailed
# ===========================================================================
def improve_with_ai(text: str) -> str:
    prompt = (
        "தமிழ் எழுத்துப் பிழை, மயங்கொலிப் பிழை (ண/ந/ன, ல/ள/ழ, ர/ற), சந்திப் பிழை நீக்கி "
        "தூய அலுவல் தமிழில் திருத்தப்பட்ட உரையை மட்டும் உடனே தரவும்:\n\n"
        + text
    )
    return _call_gemini(prompt, fast_mode=True)


def improve_with_ai_detailed(text: str, rule_findings: list) -> tuple[str, list[dict]]:
    prompt = (
        "தமிழ் இலக்கணப் பிழைதிருத்தி. கீழுள்ள உரையில் உள்ள எழுத்து, மயங்கொலி (ண/ந/ன, ல/ள/ழ, ர/ற), "
        "சந்திப் பிழைகளைத் திருத்தி JSON மட்டும் தரவும்.\n"
        'வடிவம்: {"corrected_text":"திருத்தப்பட்ட உரை","suggestions":[{"category":"பிழை வகை","original":"பிழை","suggestion":"திருத்தம்","reason":"சுருக்கக் காரணம்"}]}\n\n'
        "உரை:\n" + text
    )
    kb_context = retrieve_mozhi_context(text)
    if rule_findings:
        prompt += "\n\nவிதி இயந்திரம் கண்டறிந்த குறிப்புகள் (சரிபார்க்க வேண்டிய ஆதாரம்):\n" + json.dumps(rule_findings, ensure_ascii=False)[:5000]
    if kb_context:
        prompt += "\n\nMOZHI அறிவுத்தளத் தொடர்புடைய பகுதிகள்:\n" + kb_context
    prompt += "\nஅறிவுத்தள ஆதாரம் இல்லாத இடங்களில் புதிய இலக்கண விதிகளை உருவாக்க வேண்டாம். சந்தேகமான மாற்றங்களைப் பரிந்துரையாக மட்டும் குறிப்பிடவும்."
    raw = _call_gemini(prompt, fast_mode=True)
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        data = json.loads(cleaned)
        corrected_text = (data.get("corrected_text") or text).strip()
        suggestions = data.get("suggestions") or []
        if not isinstance(suggestions, list):
            suggestions = []
        return corrected_text, suggestions
    except Exception:
        return text, [{
            "category": "AI வெளியீடு",
            "original": "",
            "suggestion": "",
            "reason": "AI பதில் சரியான JSON வடிவில் இல்லை; மூல உரை பாதுகாக்கப்பட்டது.",
        }]


# ===========================================================================
# transcribe_tamil_audio
# ===========================================================================
def transcribe_tamil_audio(
    audio_bytes: bytes, mime_type: str = "audio/wav", filename: str = ""
) -> str:
    if not audio_bytes:
        raise ValueError("ஒலிப்பதிவுத் தரவு காலியாக உள்ளது.")

    from google.genai import types

    ext_mime_map = {
        ".webm": "audio/webm",
        ".wav": "audio/wav",
        ".mp3": "audio/mp3",
        ".m4a": "audio/mp4",
        ".mp4": "audio/mp4",
        ".ogg": "audio/ogg",
        ".opus": "audio/ogg",
        ".aac": "audio/aac",
        ".flac": "audio/flac",
    }

    clean_mime = ""
    fname_lower = (filename or "").lower()
    for ext, mapped_mime in ext_mime_map.items():
        if fname_lower.endswith(ext):
            clean_mime = mapped_mime
            break

    if not clean_mime:
        if mime_type and (mime_type.startswith("audio/") or mime_type == "video/webm"):
            clean_mime = "audio/webm" if mime_type == "video/webm" else mime_type
        else:
            clean_mime = "audio/wav"

    prompt = (
        "இந்த ஒலிப்பதிவில் பேசப்பட்டுள்ள தமிழ் உரையைத் துல்லியமாகத் தமிழ் ஒருங்குறி (Unicode) "
        "எழுத்துகளில் மட்டும் எழுதித் தரவும். முன்னுரை அல்லது விளக்கம் வேண்டாம்."
    )
    audio_part = types.Part.from_bytes(data=audio_bytes, mime_type=clean_mime)

    return _call_gemini(
        [prompt, audio_part],
        fast_mode=True,
        preferred_models=("gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash"),
    )


# ===========================================================================
# Document from template
# ===========================================================================
def _document_prompt(doc_type: str, details: dict) -> str:
    details_json = json.dumps(details, ensure_ascii=False, indent=2)
    output_lang = details.get("வெளியீட்டு மொழி", "மாதிரி கோப்பின் மொழியிலேயே")

    return (
        "நீங்கள் தமிழ்நாடு அரசுத் துறைகள், இயக்குநரகங்கள் மற்றும் பல்கலைக்கழகங்களின் மூத்த அலுவல் ஆவண வடிவமைப்பாளர்.\n\n"
        f"பயனர் கோரிய ஆவண வகை: **{doc_type}**\n"
        f"வெளியீட்டு மொழி: **{output_lang}**\n"
        f"புதிய ஆவணத்தில் இடம்பெற வேண்டிய விவரங்கள் & உள்ளே தரவேண்டிய குறிப்புகள்:\n{details_json}\n\n"
        "மிக முக்கிய விதிகள்:\n"
        "1. **மாதிரி கோப்பின் தன்மை & கட்டமைப்பைப் பின்பற்றுதல்:** பதிவேற்றப்பட்ட மாதிரி கோப்பு எத்தகைய அமைப்பைக் கொண்டுள்ளதோ "
        "(உதாரணமாக: அரசுத் துறைத் தலைப்பு, ந.க.எண் / R.No., சுற்றறிக்கை எண் / Circular No., நாள் / Dated, "
        "பொருள் / Sub, பார்வை / Ref, $===000===$ பிரிப்பான், எண்ணிட்ட விதிகள்/நிபந்தனைகள், அட்டவணைகள், "
        "ஒப்பம் / Sd/-, பெறுநர் பட்டியல் / To, //ஆணைப்படி// அல்லது //By Order//) அச்சு அசலாக அதே அலுவல் கட்டமைப்பைப் பின்பற்றவும்.\n"
        "2. **தானியங்கி வகை உணர்தல்:** ஆவண வகை 'தானியங்கி (பதிவேற்றிய கோப்பின் தன்மைக்கு ஏற்ப)' என இருந்தால், "
        "மாதிரி கோப்பு சுற்றறிக்கையா, அரசாணையா, குறிப்பாணையா அல்லது அலுவல் கடிதமா என்பதைத் தானாகவே அடையாளம் கண்டு அதே வடிவத்தில் உருவாக்கவும்.\n"
        "3. **மொழி விதி:** வெளியீட்டு மொழி 'தமிழ்' எனில், மாதிரி கோப்பு ஆங்கிலத்தில் இருந்தாலும் அதன் வடிவமைப்பை மட்டும் எடுத்துக்கொண்டு முழு ஆவணத்தையும் பிழையற்ற தூய செந்தமிழ் அலுவல் நடையில் எழுதவும். 'ஆங்கிலம்' எனில் ஆங்கிலத்திலும், 'மாதிரி கோப்பின் மொழியிலேயே' எனில் மாதிரி கோப்பின் மொழியிலும் எழுதவும்.\n"
        "4. **உள்ளே தரவேண்டிய குறிப்புகள்:** பயனர் 'உள்ளே தரவேண்டிய குறிப்புகள் / விதிகள்' பகுதியில் தந்துள்ள அனைத்துத் தகவல்கள், எண்கள், விதிமுறைகள் மற்றும் அட்டவணை விவரங்களையும் தெளிவான பத்திகளாகவும் எண்ணிட்ட உட்பிரிவுகளாகவும் (1, 2, i, ii...) உள்ளடக்கவும்.\n"
        "5. மாதிரி கோப்பில் உள்ள பழைய பெயர்கள், பழைய தேதிகள், பழைய நிறுவன முகவரிகளை நகலெடுக்க வேண்டாம்; தரப்படாத விவரங்களுக்கு மட்டும் `[விவரம் நிரப்பப்பட வேண்டும்]` என இடவும்.\n"
        "6. முன்னுரையோ விளக்கமோ இன்றி, நேரடியாக Word ஆவணத்தில் அச்சிடத் தகுந்த முழுமையான இறுதி ஆவண உரையை மட்டும் வழங்கவும்.\n"
    )


def _offline_template_fallback(sample_text: str, doc_type: str, details: dict) -> str:
    """Gemini API வரம்பு முடிந்திருந்தாலும், மாதிரி கட்டமைப்பையும் குறிப்புகளையும் இணைத்து ஆவணம் உருவாக்கும்."""
    office = details.get("அலுவலகம் / துறை") or "[அலுவலகம் / துறையின் பெயர்]"
    ref_no = details.get("ந.க.எண் / Circular No.") or "[ந.க.எண் / சுற்றறிக்கை எண்]"
    date_str = details.get("நாள்") or datetime.now().strftime("%d.%m.%Y")
    subject = details.get("பொருள் (Sub)") or "[பொருள் நிரப்பப்பட வேண்டும்]"
    ref_docs = details.get("பார்வை (Ref)") or ""
    inside_notes = details.get("உள்ளே தரவேண்டிய குறிப்புகள் / விதிகள்") or ""
    table_notes = details.get("அட்டவணை / கூடுதல் விவரங்கள்") or ""
    recipients = details.get("பெறுநர் பட்டியல் (To)") or "[பெறுநர் விவரம்]"
    signatory = details.get("கையொப்பமிடுபவர் / பதவி") or "[அலுவலகத் தலைவர் / இணை ஆணையர்]"

    is_english_sample = bool(re.search(
        r"GOVERNMENT OF TAMIL NADU|CIRCULAR|Sub:|Ref:", sample_text, re.I
    ))
    out_lang = details.get("வெளியீட்டு மொழி", "")

    if ("ஆங்கிலம்" in out_lang) or ("மாதிரி" in out_lang and is_english_sample):
        lines = [
            "GOVERNMENT OF TAMIL NADU",
            office.upper(),
            f"R.No. {ref_no}                                  Dated: {date_str}",
            f"CIRCULAR / ORDER ({doc_type})",
            "-" * 60,
            f"Sub:  {subject}",
        ]
        if ref_docs.strip():
            lines.append(f"Ref:  {ref_docs}")
        lines.append("\n$===000===\n")
        for idx, para in enumerate([p.strip() for p in inside_notes.splitlines() if p.strip()], 1):
            lines.append(f"{idx}. {para}\n")
        if table_notes.strip():
            lines.append("Details / Schedule:\n" + table_notes.strip() + "\n")
        lines.extend([
            f"\n                                        Sd/- {signatory}",
            "\nTo:",
            recipients,
            "\n                                        //By Order//",
            "                                        Superintendent / Personal Assistant",
        ])
        return "\n".join(lines)

    # தமிழ் அலுவல் வடிவம்
    lines = [
        "தமிழ்நாடு அரசு",
        office,
        f"ந.க.எண்: {ref_no}                                  நாள்: {date_str}",
        f"{doc_type}",
        "-" * 60,
        f"பொருள்: {subject}",
    ]
    if ref_docs.strip():
        lines.append(f"பார்வை: {ref_docs}")
    lines.append("\n" + "=" * 25 + "\n")
    for idx, para in enumerate([p.strip() for p in inside_notes.splitlines() if p.strip()], 1):
        lines.append(f"{idx}. {para}\n")
    if table_notes.strip():
        lines.append("விவர அட்டவணை / இணைப்பு:\n" + table_notes.strip() + "\n")
    lines.extend([
        f"\n                                        ஒப்பம்/- {signatory}",
        "\nபெறுநர்:",
        recipients,
        "\n                                        //ஆணைப்படி//",
        "                                        கண்காணிப்பாளர் / நேர்முக உதவியாளர்",
    ])
    return "\n".join(lines)


def _generate_from_text(sample_text: str, doc_type: str, details: dict) -> str:
    if get_gemini_api_key():
        prompt = (
            _document_prompt(doc_type, details)
            + "\n\nபின்பற்ற வேண்டிய மாதிரி ஆவணத்தின் முழு உரை:\n"
            + (sample_text or "")[:30000]
        )
        try:
            return _call_gemini(prompt, fast_mode=True)
        except Exception:
            pass
    return _offline_template_fallback(sample_text, doc_type, details)


def _extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """PDF bytes-இலிருந்து உரை எடு (pypdf முயற்சி)."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(pdf_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception:
        return ""


def generate_document_from_template(
    sample_bytes: bytes,
    filename: str,
    doc_type: str,
    details: dict,
) -> str:
    """
    மாதிரி கோப்பு + விவரங்களிலிருந்து புதிய ஆவணம் உருவாக்கு.
    - sample_bytes காலியாக இருந்தாலும் offline fallback அழைக்கும்.
    """
    name = (filename or "").lower()

    # ---- DOCX ----
    if name.endswith(".docx") and sample_bytes:
        try:
            from docx import Document
            doc = Document(BytesIO(sample_bytes))
            chunks = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    chunks.append(" | ".join(cell.text for cell in row.cells))
            sample_text = "\n".join(chunks)
        except Exception:
            sample_text = ""
        return _generate_from_text(sample_text, doc_type, details)

    # ---- TXT ----
    if name.endswith(".txt") and sample_bytes:
        sample_text = sample_bytes.decode("utf-8-sig", errors="replace")
        return _generate_from_text(sample_text, doc_type, details)

    # ---- PDF ----
    if name.endswith(".pdf") and sample_bytes:
        if get_gemini_api_key():
            try:
                from google.genai import types
                pdf_part = types.Part.from_bytes(data=sample_bytes, mime_type="application/pdf")
                prompt = (
                    _document_prompt(doc_type, details)
                    + "\nஇணைக்கப்பட்டுள்ள இந்த பல பக்க PDF ஆவணத்தின் வடிவமைப்பு, தலைப்புகள், "
                    "எண்ணிட்ட விதிகள், அட்டவணை அமைப்பு மற்றும் கையொப்ப முறையினை முழுமையாகப் "
                    "பகுப்பாய்ந்து புதிய ஆவணத்தை உருவாக்கவும்."
                )
                return _call_gemini([prompt, pdf_part], fast_mode=True)
            except Exception:
                pass

        extracted = _extract_text_from_pdf(sample_bytes)
        if not extracted.strip():
            extracted = "GOVERNMENT OF TAMIL NADU CIRCULAR Sub: Ref: //By Order//"
        return _offline_template_fallback(extracted, doc_type, details)

    # ---- No sample / empty ----
    if not sample_bytes or not name:
        return _offline_template_fallback("", doc_type, details)

    raise ValueError("DOCX, PDF அல்லது TXT கோப்பை மட்டும் பதிவேற்றவும்.")


# ===========================================================================
# __all__
# ===========================================================================
__all__ = [
    "ai_is_configured",
    "get_ai_model",
    "get_gemini_api_key",
    "hybrid_capabilities",
    "generate_document_from_template",
    "improve_with_ai",
    "improve_with_ai_detailed",
    "transcribe_tamil_audio",
    "format_voice_to_document",
    "retrieve_mozhi_context",
    "_offline_template_fallback",
]
