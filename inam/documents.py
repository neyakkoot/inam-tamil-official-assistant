"""
inam/documents.py
அலுவல் ஆவண வகைகள் மற்றும் அடிப்படை ஆவண உருவாக்கி.

மேம்பாடுகள் (3.7):
- DOCUMENT_TYPES-இன் keys: app.py selectbox-உடன் பொருந்தும் வகையில்
  "சுற்றறிக்கை (Circular)" போன்ற வடிவங்கள் + உள்நாட்டு canonical key
- normalize_doc_type(): "சுற்றறிக்கை", "சுற்றறிக்கை (Circular)" இரண்டையும்
  canonical key ஆக மாற்றும்
- build_document(): அனைத்து 12 வகை ஆவணங்களுக்கும் தனித்துவ வடிவம்
- DOCUMENT_TYPE_FIELDS: ஒவ்வொரு வகைக்கும் தேவையான புலங்கள்
"""

from __future__ import annotations

from datetime import datetime


# ---------------------------------------------------------------------------
# ஆவண வகைகள் – app.py selectbox-உடன் 100% பொருந்தும் keys
# ---------------------------------------------------------------------------
DOCUMENT_TYPES: dict[str, str] = {
    "அலுவல் கடிதம் (Official Letter)": "letter",
    "அலுவலகக் குறிப்பு (Office Note)": "office_note",
    "அறிக்கை (Report)": "report",
    "சுற்றறிக்கை (Circular)": "circular",
    "குறிப்பாணை (Memorandum)": "memorandum",
    "அரசாணை (Government Order)": "government_order",
    "அரசாணை வரைவு (G.O. Draft)": "go_draft",
    "பாராட்டுக் கடிதம் (Appreciation Letter)": "appreciation_letter",
    "கூட்ட நடவடிக்கைக் குறிப்புகள் (Minutes)": "minutes",
    "நினைவூட்டல் கடிதம் (Reminder)": "reminder",
    "அழைப்பிதழ் (Invitation)": "invitation",
    "பணிச்சான்றிதழ் (Service Certificate)": "service_certificate",
}

# canonical key → app.py selectbox value
_CANONICAL_TO_LABEL: dict[str, str] = {v: k for k, v in DOCUMENT_TYPES.items()}

# எளிய பெயர்கள் → canonical key (பின்னோக்கு இணக்கத்தன்மை)
_SHORT_TO_CANONICAL: dict[str, str] = {
    "அலுவல் கடிதம்": "letter",
    "அலுவலகக் குறிப்பு": "office_note",
    "அறிக்கை": "report",
    "சுற்றறிக்கை": "circular",
    "குறிப்பாணை": "memorandum",
    "அரசாணை": "government_order",
    "அரசாணை வரைவு": "go_draft",
    "பாராட்டுக் கடிதம்": "appreciation_letter",
    "கூட்ட நடவடிக்கைக் குறிப்புகள்": "minutes",
    "நினைவூட்டல் கடிதம்": "reminder",
    "அழைப்பிதழ்": "invitation",
    "பணிச்சான்றிதழ்": "service_certificate",
}


def normalize_doc_type(doc_type: str) -> str:
    """
    எந்த வடிவிலான ஆவண வகைப் பெயரையும் canonical key ஆக மாற்று.
    - "சுற்றறிக்கை (Circular)" → "circular"
    - "சுற்றறிக்கை" → "circular"
    - "circular" → "circular"
    """
    if not doc_type:
        return "letter"
    s = doc_type.strip()
    # நேரடி label
    if s in DOCUMENT_TYPES:
        return DOCUMENT_TYPES[s]
    # canonical key
    if s in _CANONICAL_TO_LABEL:
        return s
    # short name
    if s in _SHORT_TO_CANONICAL:
        return _SHORT_TO_CANONICAL[s]
    # partial match – 괄호 நீக்கி
    base = s.split("(")[0].strip()
    if base in _SHORT_TO_CANONICAL:
        return _SHORT_TO_CANONICAL[base]
    # ஆங்கில விசைச்சொல்
    lower = s.lower()
    for canonical, label in _CANONICAL_TO_LABEL.items():
        if canonical in lower:
            return canonical
    return "letter"


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
def _today() -> str:
    return datetime.now().strftime("%d.%m.%Y")


def _ensure_list(value: str) -> list[str]:
    if not value:
        return []
    return [line.strip() for line in value.splitlines() if line.strip()]


def _add(lines: list[str], *items: str) -> None:
    for item in items:
        if item is not None:
            lines.append(item)


# ---------------------------------------------------------------------------
# ஆவண வகைக்கான புலங்கள்
# ---------------------------------------------------------------------------
DOCUMENT_TYPE_FIELDS: dict[str, list[str]] = {
    "letter": ["அலுவலகம்", "ந.க.எண்", "நாள்", "பெறுநர்", "பொருள்", "உள்ளடக்கம்", "இடம்", "கையொப்பம்"],
    "office_note": ["அலுவலகம்", "ந.க.எண்", "நாள்", "பொருள்", "உள்ளடக்கம்", "கையொப்பம்"],
    "report": ["அலுவலகம்", "நாள்", "பொருள்", "உள்ளடக்கம்", "இடம்", "கையொப்பம்"],
    "circular": ["அலுவலகம்", "ந.க.எண்", "நாள்", "பொருள்", "உள்ளடக்கம்", "பெறுநர்", "இடம்", "கையொப்பம்"],
    "memorandum": ["அலுவலகம்", "ந.க.எண்", "நாள்", "பொருள்", "உள்ளடக்கம்", "பெறுநர்", "இடம்", "கையொப்பம்"],
    "government_order": ["துறை", "G.O. எண்", "நாள்", "பொருள்", "உள்ளடக்கம்", "பெறுநர்", "கையொப்பம்"],
    "go_draft": ["துறை", "G.O. எண்", "நாள்", "பொருள்", "உள்ளடக்கம்", "பெறுநர்", "கையொப்பம்"],
    "appreciation_letter": ["அலுவலகம்", "நாள்", "பெறுநர்", "பொருள்", "உள்ளடக்கம்", "இடம்", "கையொப்பம்"],
    "minutes": ["அலுவலகம்", "நாள்", "பொருள்", "உள்ளடக்கம்", "இடம்", "கையொப்பம்"],
    "reminder": ["அலுவலகம்", "ந.க.எண்", "நாள்", "பெறுநர்", "பொருள்", "உள்ளடக்கம்", "இடம்", "கையொப்பம்"],
    "invitation": ["அலுவலகம்", "நாள்", "பெறுநர்", "பொருள்", "உள்ளடக்கம்", "இடம்", "கையொப்பம்"],
    "service_certificate": ["அலுவலகம்", "ந.க.எண்", "நாள்", "பெறுநர்", "பொருள்", "உள்ளடக்கம்", "இடம்", "கையொப்பம்"],
}


# ---------------------------------------------------------------------------
# build_document – அனைத்து வகைகளுக்கும்
# ---------------------------------------------------------------------------
def build_document(
    doc_type: str,
    office: str = "",
    recipient: str = "",
    date: str = "",
    reference: str = "",
    subject: str = "",
    body: str = "",
    place: str = "",
    signatory: str = "",
) -> str:
    """
    அலுவல் ஆவண வரைவை உருவாக்கு.
    doc_type: DOCUMENT_TYPES-இன் key அல்லது short name அல்லது canonical key.
    """
    canonical = normalize_doc_type(doc_type)
    date = (date or "").strip() or _today()
    lines: list[str] = []

    # ---------------- தலைப்பு ----------------
    if (office or "").strip():
        _add(lines, office.strip(), "")

    # ---------------- அரசாணை / வரைவு ----------------
    if canonical in ("government_order", "go_draft"):
        if subject.strip():
            _add(lines, f"சுருக்கம்: {subject.strip()}", "")
        if reference.strip():
            lines.append(f"அரசாணை எண்: {reference.strip()}")
        if date:
            lines.append(f"நாள்: {date}")
        if canonical == "go_draft":
            _add(lines, "", "வரைவு – சரிபார்ப்பிற்காக மட்டும்")
        _add(lines, "", "ஆணை:", "", body.strip())
        if canonical == "government_order":
            _add(lines, "", "(ஆளுநரின் ஆணைப்படி)")
        else:
            _add(
                lines,
                "",
                "குறிப்பு: இது வரைவு மட்டுமே; உரிய அதிகாரியின் "
                "பரிசீலனை மற்றும் ஒப்புதல் அவசியம்.",
            )
        if signatory.strip():
            _add(lines, "", signatory.strip())
        if recipient.strip():
            _add(lines, "", "பெறுநர்:", recipient.strip())
        return "\n".join(lines).strip() + "\n"

    # ---------------- பொது metadata ----------------
    if reference.strip():
        lines.append(f"ந.க.எண்: {reference.strip()}")
    if date:
        lines.append(f"நாள்: {date}")

    # ---------------- சுற்றறிக்கை ----------------
    if canonical == "circular":
        _add(lines, "", "சுற்றறிக்கை")
        if subject.strip():
            _add(lines, "", f"பொருள்: {subject.strip()}")
        _add(lines, "", body.strip())
        if place.strip():
            _add(lines, "", f"இடம்: {place.strip()}")
        if signatory.strip():
            _add(lines, "", "", signatory.strip())
        if recipient.strip():
            _add(lines, "", "பெறுநர் / நகல்:", recipient.strip())
        return "\n".join(lines).strip() + "\n"

    # ---------------- குறிப்பாணை ----------------
    if canonical == "memorandum":
        _add(lines, "", "குறிப்பாணை")
        if subject.strip():
            _add(lines, "", f"பொருள்: {subject.strip()}")
        _add(lines, "", body.strip())
        if place.strip():
            _add(lines, "", f"இடம்: {place.strip()}")
        if signatory.strip():
            _add(lines, "", "", signatory.strip())
        if recipient.strip():
            _add(lines, "", "பெறுநர்:", recipient.strip())
        return "\n".join(lines).strip() + "\n"

    # ---------------- பாராட்டுக் கடிதம் ----------------
    if canonical == "appreciation_letter":
        _add(lines, "", "பாராட்டுக் கடிதம்")
        if recipient.strip():
            _add(lines, "", "பெறுநர்:", recipient.strip())
        if subject.strip():
            _add(lines, "", f"பொருள்: {subject.strip()}")
        _add(lines, "", "அன்புடையீர் / மதிப்பிற்குரியீர்,", "", body.strip())
        if place.strip():
            _add(lines, "", f"இடம்: {place.strip()}")
        if signatory.strip():
            _add(lines, "", "", signatory.strip())
        return "\n".join(lines).strip() + "\n"

    # ---------------- பொது body ----------------
    if recipient.strip():
        _add(lines, "", "பெறுநர்:", recipient.strip())
    if subject.strip():
        _add(lines, "", f"பொருள்: {subject.strip()}")

    if canonical == "minutes":
        _add(lines, "", "கூட்ட நடவடிக்கைக் குறிப்புகள்", "", "கூட்டத்தின் விவரங்கள்:", body.strip())
    elif canonical == "office_note":
        _add(
            lines,
            "",
            "அலுவலகக் குறிப்பு",
            "",
            "குறிப்பு:",
            body.strip(),
            "",
            "மேற்கண்ட விவகாரம் பரிசீலனைக்காக சமர்ப்பிக்கப்படுகிறது.",
        )
    elif canonical == "report":
        _add(lines, "", "அறிக்கை", "", body.strip())
    elif canonical == "reminder":
        _add(lines, "", "நினைவூட்டல் கடிதம்", "", "ஐயா / அம்மையீர்,", "", body.strip())
    elif canonical == "invitation":
        _add(lines, "", "அழைப்பிதழ்", "", "அன்புடையீர்,", "", body.strip())
    elif canonical == "service_certificate":
        _add(lines, "", "பணிச்சான்றிதழ்", "", body.strip())
    else:  # letter – default
        _add(lines, "", "அலுவல் கடிதம்", "", "ஐயா / அம்மையீர்,", "", body.strip())

    if place.strip():
        _add(lines, "", f"இடம்: {place.strip()}")
    if signatory.strip():
        _add(lines, "", "", signatory.strip())

    return "\n".join(lines).strip() + "\n"


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------
def describe_document_type(doc_type: str) -> str:
    """ஆவண வகைக்கான விளக்கத்தைத் திருப்பு."""
    canonical = normalize_doc_type(doc_type)
    return _CANONICAL_TO_LABEL.get(canonical, "அலுவல் ஆவணம்")


def list_document_fields(doc_type: str) -> list[str]:
    """ஆவண வகைக்குத் தேவையான புலங்களின் பட்டியல்."""
    canonical = normalize_doc_type(doc_type)
    return DOCUMENT_TYPE_FIELDS.get(
        canonical,
        ["அலுவலகம்", "நாள்", "பொருள்", "உள்ளடக்கம்", "கையொப்பம்"],
    )


__all__ = [
    "DOCUMENT_TYPES",
    "DOCUMENT_TYPE_FIELDS",
    "build_document",
    "normalize_doc_type",
    "describe_document_type",
    "list_document_fields",
]
