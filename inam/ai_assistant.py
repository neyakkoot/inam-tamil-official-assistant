"""
Ultra-fast Gemini integration with Google Search Grounding,
Template Structure Analysis & Offline Fallback.
"""
import os
import re
import time
import json
from io import BytesIO
from datetime import datetime


def _secret(name: str, default: str = "") -> str:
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
    return _secret("GEMINI_MODEL", "gemini-3.8-flash-lite")


def ai_is_configured() -> bool:
    return bool(get_gemini_api_key())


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


def _fast_config(enable_search: bool = False):
    try:
        from google.genai import types
        kwargs = {
            "temperature": 0.15,
            "thinking_config": types.ThinkingConfig(thinking_budget=0),
        }
        if enable_search:
            kwargs["tools"] = [{"google_search": {}}]
        return types.GenerateContentConfig(**kwargs)
    except Exception:
        return None


def _call_gemini(contents, fast_mode: bool = True, preferred_models=None, enable_search: bool = False):
    """Gemini 3.8 மாதிரிகளில் அதிவேக இயக்கம்; தேவைப்படின் Google Search Grounding."""
    primary_model = get_ai_model()
    default_chain = (
        primary_model,
        "gemini-3.8-flash-lite",
        "gemini-3.8-flash",
    )
    models_to_try = preferred_models if preferred_models else default_chain

    unique_models = []
    for m in models_to_try:
        if m and m not in unique_models:
            unique_models.append(m)

    config = _fast_config(enable_search=enable_search) if fast_mode else None
    last_error = None
    client = _new_client()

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
                    if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "404" in err_str:
                        break
                    continue
    finally:
        try:
            client.close()
        except Exception:
            pass

    raise RuntimeError(f"QUOTA_OR_BUSY: {last_error}")


def _offline_format_voice_document(
    spoken_text: str,
    doc_style: str,
    office_name: str = "",
    place_date: str = "",
) -> str:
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
            f"{org_header}\nசெய்தி / பரப்புரை அறிக்கை\nஇடம் & நாள்: {today_str}\n{'-' * 55}\n\n"
            f"தலைப்பு: {first_sentence}\n\n    {formal_body}\n\n"
            f"வெளியீடு:\nமக்கள் தொடர்பு / ஒருங்கிணைப்பாளர்\n{org_header}"
        )
    if "அரசு" in resolved_style:
        return (
            f"தமிழ்நாடு அரசு\n{org_header}\n\nஅரசு அறிக்கை / செயல்முறை ஆணை\n"
            f"ந.க.எண்: [எண் நிரப்பப்பட வேண்டும்]                நாள்: {today_str}\n{'-' * 55}\n"
            f"பொருள்: {first_sentence} – தொடர்பாக.\n\nஆணை:\n    {formal_body}\n\n"
            f"                              அலுவலகத் தலைவர் / இயக்குநர்\n                              {org_header}"
        )
    if "கூட்டறிக்கை" in resolved_style:
        return (
            f"{org_header}\nகூட்டறிக்கை (Minutes of Meeting)\nஇடம் & நாள்: {today_str}\n{'-' * 55}\n"
            f"பொருள்: {first_sentence}\n\nகூட்டத்தில் விவாதிக்கப்பட்டு எடுக்கப்பட்ட முடிவுகள்:\n1. {formal_body}\n\n"
            f"ஒருங்கிணைப்பாளர்                                  தலைவர்"
        )
    if "அலுவல் கடிதம்" in resolved_style:
        return (
            f"அனுப்புநர்\n    {org_header}\n\nபெறுநர்\n    [பெறுநர் பதவி மற்றும் முகவரி]\n\n"
            f"ந.க.எண்: [எண்]                                  நாள்: {today_str}\n\n"
            f"ஐயா / அம்மையீர்,\n    பொருள்: {first_sentence} – சார்பு.\n\n    {formal_body}\n\n"
            f"                                        தங்கள் உண்மையுள்ள,\n                                        [கையொப்பம் / பதவி]"
        )
    return (
        f"{org_header}\nசுற்றறிக்கை\nந.க.எண்: [எண் நிரப்பப்பட வேண்டும்]                நாள்: {today_str}\n"
        f"{'-' * 55}\nபொருள்: {first_sentence} – தொடர்பாக.\n\n    {formal_body}\n\n"
        f"    அனைவரும் இதனைக் கவனத்தில் கொண்டு உரிய நடவடிக்கை மேற்கொள்ளுமாறு கேட்டுக்கொள்ளப்படுகிறார்கள்.\n\n"
        f"                                        இயக்குநர் / அலுவலகத் தலைவர்\n                                        {org_header}"
    )


def format_voice_to_document(
    spoken_text: str,
    doc_style: str = "தானியங்கி (செய்தியின் தன்மைக்கு ஏற்ப)",
    office_name: str = "",
    place_date: str = "",
) -> str:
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
1. "தானியங்கி" எனில் செய்திக்குப் பொருந்தும் வடிவத்தைத் தேர்ந்தெடுக்கவும்.
2. ஒலிப்புப் பிழை, மயங்கொலிப் பிழை, சந்திப் பிழை நீக்கித் தூய செந்தமிழ் அலுவல் நடையில் எழுதவும்.
3. தலைப்பு, ந.க.எண், நாள், பொருள், தெளிவான பத்திகள், கையொப்பம் ஆகியவற்றை முறையாக அமைக்கவும்.
4. முன்னுரை இன்றி இறுதி ஆவண உரையை மட்டும் வழங்கவும்.

குரல் வழித் தட்டச்சு செய்த செய்தி:
{spoken_text}
"""
        try:
            return _call_gemini(prompt, fast_mode=True)
        except Exception:
            pass

    return _offline_format_voice_document(spoken_text, doc_style, office_name, place_date)


def improve_with_ai(text: str) -> str:
    prompt = (
        "இணையத் தரவுகளைத் தேடித் தமிழ் எழுத்துப் பிழை, மயங்கொலிப் பிழை (ண/ந/ன, ல/ள/ழ, ர/ற), "
        "சந்திப் பிழை நீக்கித் தூய அலுவல் தமிழில் திருத்தப்பட்ட உரையை மட்டும் உடனே தரவும்:\n\n"
        + text
    )
    return _call_gemini(prompt, fast_mode=True, enable_search=True)


def improve_with_ai_detailed(text: str, rule_findings: list) -> tuple:
    prompt = (
        "நீங்கள் இணையத் தரவுகளைச் சரிபார்க்கும் தமிழ் இலக்கணப் பிழைதிருத்தி. "
        "கீழுள்ள உரையில் உள்ள எழுத்து, மயங்கொலி (ண/ந/ன, ல/ள/ழ, ர/ற), "
        "மெய்ம்மயக்கப் பிழைகள் (எ.கா: பட்னம்->பட்டணம், வந்தன்து->வந்தது), சந்திப் பிழைகளைத் திருத்தி JSON மட்டும் தரவும்.\n"
        'வடிவம்: {"corrected_text":"திருத்தப்பட்ட உரை","suggestions":[{"category":"பிழை வகை","original":"பிழை","suggestion":"திருத்தம்","reason":"சுருக்கக் காரணம்"}]}\n\n'
        "உரை:\n" + text
    )
    raw = _call_gemini(prompt, fast_mode=True, enable_search=True)
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        data = json.loads(cleaned)
        corrected_text = (data.get("corrected_text") or text).strip()
        suggestions = data.get("suggestions") or []
        if not isinstance(suggestions, list):
            suggestions = []
        return corrected_text, suggestions
    except Exception:
        return raw.strip(), []


def transcribe_tamil_audio(audio_bytes: bytes, mime_type: str = "audio/wav", filename: str = "") -> str:
    if not audio_bytes:
        raise ValueError("ஒலிப்பதிவுத் தரவு காலியாக உள்ளது.")
    from google.genai import types

    ext_mime_map = {
        ".webm": "audio/webm", ".wav": "audio/wav", ".mp3": "audio/mp3",
        ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".ogg": "audio/ogg",
        ".opus": "audio/ogg", ".aac": "audio/aac", ".flac": "audio/flac",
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
        preferred_models=("gemini-3.8-flash-lite", "gemini-3.8-flash"),
    )


def _document_prompt(doc_type: str, details: dict) -> str:
    details_json = json.dumps(details, ensure_ascii=False, indent=2)
    output_lang = details.get("வெளியீட்டு மொழி", "மாதிரி கோப்பின் மொழியிலேயே")
    return (
        "நீங்கள் தமிழ்நாடு அரசுத் துறைகள், இயக்குநரகங்கள் மற்றும் பல்கலைக்கழகங்களின் மூத்த அலுவல் ஆவண வடிவமைப்பாளர்.\n\n"
        f"பயனர் கோரிய ஆவண வகை: **{doc_type}**\n"
        f"வெளியீட்டு மொழி: **{output_lang}**\n"
        f"புதிய ஆவணத்தில் இடம்பெற வேண்டிய விவரங்கள்:\n{details_json}\n\n"
        "மாதிரி கோப்பின் தன்மை & கட்டமைப்பைப் பின்பற்றி முழுமையான இறுதி ஆவண உரையை மட்டும் வழங்கவும்."
    )


def _offline_template_fallback(sample_text: str, doc_type: str, details: dict) -> str:
    office = details.get("அலுவலகம் / துறை") or "[அலுவலகம் / துறையின் பெயர்]"
    ref_no = details.get("ந.க.எண் / Circular No.") or "[ந.க.எண் / சுற்றறிக்கை எண்]"
    date_str = details.get("நாள்") or datetime.now().strftime("%d.%m.%Y")
    subject = details.get("பொருள் (Sub)") or "[பொருள் நிரப்பப்பட வேண்டும்]"
    ref_docs = details.get("பார்வை (Ref)") or ""
    inside_notes = details.get("உள்ளே தரவேண்டிய குறிப்புகள் / விதிகள்") or ""
    table_notes = details.get("அட்டவணை / கூடுதல் விவரங்கள்") or ""
    recipients = details.get("பெறுநர் பட்டியல் (To)") or "[பெறுநர் விவரம்]"
    signatory = details.get("கையொப்பமிடுபவர் / பதவி") or "[அலுவலகத் தலைவர் / இணை ஆணையர்]"

    is_english_sample = bool(re.search(r"GOVERNMENT OF TAMIL NADU|CIRCULAR|Sub:|Ref:", sample_text, re.I))
    out_lang = details.get("வெளியீட்டு மொழி", "")

    if ("ஆங்கிலம்" in out_lang) or ("மாதிரி" in out_lang and is_english_sample):
        lines = [
            "GOVERNMENT OF TAMIL NADU", office.upper(),
            f"R.No. {ref_no}                                  Dated: {date_str}",
            f"CIRCULAR / ORDER ({doc_type})", "-" * 60, f"Sub:  {subject}",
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
            "\nTo:", recipients,
            "\n                                        //By Order//",
            "                                        Superintendent / Personal Assistant",
        ])
        return "\n".join(lines)

    lines = [
        "தமிழ்நாடு அரசு", office,
        f"ந.க.எண்: {ref_no}                                  நாள்: {date_str}",
        f"{doc_type}", "-" * 60, f"பொருள்: {subject}",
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
        "\nபெறுநர்:", recipients,
        "\n                                        //ஆணைப்படி//",
        "                                        கண்காணிப்பாளர் / நேர்முக உதவியாளர்",
    ])
    return "\n".join(lines)


def _generate_from_text(sample_text: str, doc_type: str, details: dict) -> str:
    if get_gemini_api_key():
        prompt = _document_prompt(doc_type, details) + "\n\nமாதிரி ஆவண உரை:\n" + sample_text[:30000]
        try:
            return _call_gemini(prompt, fast_mode=True)
        except Exception:
            pass
    return _offline_template_fallback(sample_text, doc_type, details)


def generate_document_from_template(sample_bytes: bytes, filename: str, doc_type: str, details: dict) -> str:
    if not sample_bytes:
        raise ValueError("மாதிரி கோப்பு காலியாக உள்ளது.")
    name = (filename or "").lower()
    if name.endswith(".docx"):
        from docx import Document
        doc = Document(BytesIO(sample_bytes))
        chunks = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                chunks.append(" | ".join(cell.text for cell in row.cells))
        sample_text = "\n".join(chunks)
        if not sample_text.strip():
            raise ValueError("DOCX கோப்பில் வாசிக்கக்கூடிய உரை இல்லை.")
        return _generate_from_text(sample_text, doc_type, details)
    if name.endswith(".txt"):
        sample_text = sample_bytes.decode("utf-8-sig", errors="replace")
        if not sample_text.strip():
            raise ValueError("TXT கோப்பில் உரை இல்லை.")
        return _generate_from_text(sample_text, doc_type, details)
    if name.endswith(".pdf"):
        if get_gemini_api_key():
            try:
                from google.genai import types
                pdf_part = types.Part.from_bytes(data=sample_bytes, mime_type="application/pdf")
                prompt = _document_prompt(doc_type, details) + "\nஇணைக்கப்பட்டுள்ள PDF வடிவமைப்பைப் பின்பற்றிப் புதிய ஆவணத்தை உருவாக்கவும்."
                return _call_gemini([prompt, pdf_part], fast_mode=True)
            except Exception:
                pass
        extracted = ""
        try:
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(sample_bytes))
            extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception:
            extracted = "GOVERNMENT OF TAMIL NADU CIRCULAR Sub: Ref: //By Order//"
        return _offline_template_fallback(extracted, doc_type, details)
    raise ValueError("DOCX, PDF அல்லது TXT கோப்பை மட்டும் பதிவேற்றவும்.")
