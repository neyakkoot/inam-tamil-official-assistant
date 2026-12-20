# Inam – Tamil Official Assistant (Version 3.6.0)

A Streamlit application for Tamil text correction, official language refinement, official document drafting, voice typing, and document downloads.

**Live Application:** https://inam-tamil-official-assistant.streamlit.app/

## Key Features

### Free Features – No API Required

- Tamil word and phrase correction using rule-based methods.
- Tamil spacing and punctuation correction.
- Official Tamil language style conversion.
- Official document draft generation.
- Word (.docx), TXT, and HTML downloads.
- Direct voice typing support in Chrome and Edge.
- Tamil typing keyboard and phonetic typing.
- Unicode preview and character encoding converter.
- Tamil spelling and sandhi correction.
- Tamil word reference and Tamil-English dictionary.
- Alphabetical sorting and word indexing.
- Bibliography generation.
- Number-to-words and words-to-number conversion.
- Correction suggestions with user approval before applying changes.

### Optional AI Features

- Gemini AI enhancement is available when a Gemini API Key is configured.
- Basic application features continue to work without an API Key.
- Gemini API usage is subject to Google's model-specific quotas and rate limits.
- AI-generated corrections are suggestions and should be reviewed before acceptance.

## Local Installation

### 1. Create a virtual environment

```bash
python -m venv .venv
```

### 2. Activate the environment

**Windows PowerShell:**

```powershell
.venv\Scripts\activate
```

**Linux / macOS:**

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Optional AI and retrieval dependencies

```bash
pip install -r requirements-ai.txt
```

### 5. Run the application

```bash
streamlit run app.py
```

## Gemini API Configuration

Create an API Key using Google AI Studio:

https://aistudio.google.com/api-keys

Create a `.streamlit/secrets.toml` file in the project directory:

```toml
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
GEMINI_MODEL = "gemini-2.5-flash"
```

Never upload this secrets file to GitHub.

The Gemini model name should be checked against the currently available models in Google AI Studio.

## Streamlit Community Cloud Deployment

1. Push the updated project to GitHub.
2. Open the application settings in Streamlit Community Cloud.
3. Open the Secrets section.
4. Add the following configuration if AI features are required:

```toml
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
GEMINI_MODEL = "gemini-2.5-flash"
```

5. Save the configuration.
6. Reboot the application.

The application can continue to provide its basic features without a Gemini API Key.

## Official Document Generation

1. Open the Official Document tab.
2. Select the required document type.
3. Upload a sample DOCX, text-based PDF, or TXT file when required.
4. Enter the details for the new document.
5. Select the document generation option.
6. Review the generated draft.
7. Download the document in Word, TXT, or HTML format.

**Note:** OCR for scanned image-based PDFs is not included in this version. Text-selectable PDFs are required.

## Inam Official Stamp Configuration

The application displays the official Inam stamp in the header.

Default image path:

```text
Inam_Logos/
    இனம் முத்திரை.jpg
```

Place the image inside the `Inam_Logos` directory in the project root.

The application searches for the following images in order:

1. `Inam_Logos/இனம் முத்திரை.jpg`
2. `assets/inam_stamp.png` as a fallback.

To configure a custom image path, use the `INAM_STAMP_PATH` environment variable.

**Windows PowerShell:**

```powershell
$env:INAM_STAMP_PATH = "Inam_Logos/இனம் முத்திரை.jpg"
streamlit run app.py
```

The Marutham font should be installed on the user's computer. Noto Sans Tamil or Latha can be used as fallback fonts.

## Security and Limitations

- Never hardcode API Keys in `app.py` or other source files.
- Use Streamlit Secrets or environment variables for API configuration.
- Gemini API quotas and rate limits are controlled by Google and may change.
- Data submitted to the free API service is subject to the provider's data policies.
- Do not submit confidential government documents or sensitive personal information to external AI services.
- Rule-based Tamil correction is not a complete Tamil grammar validator.
- Context-dependent corrections should be presented as suggestions.
- Original text must remain unchanged until the user accepts a correction.
- Official document drafts must be reviewed by a human before publication or submission.
- Maximum uploaded file size: **10 MB**.

## Project Information

**Project:** Inam – Tamil Official Assistant  
**Version:** 3.6.0  
**Platform:** Python and Streamlit  
**Language:** Tamil  
**AI Integration:** Optional Gemini API  
**Application:** https://inam-tamil-official-assistant.streamlit.app/

