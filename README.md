# Misinformation DNA Tester

A full-stack web app that analyzes text or URLs for potential misinformation, assigns a confidence score, explains key reasons, and traces likely origin/spread patterns.

## Features

- Paste a news headline, message, claim, or URL
- AI verdict: `Authentic`, `Misleading`, `Fake`, or `Unverified`
- Confidence score (0-100%) with visual indicator
- 3-5 reason breakdown points
- Origin trace:
  - first known source
  - first seen date
  - spread path
  - timeline
- Trusted fact-check links (Snopes, Reuters, AFP, etc.)
- Dark, responsive UI with loading spinner

## Tech Stack

- Frontend: HTML, CSS, JavaScript (single-page style)
- Backend: Flask (Python)
- AI analysis: OpenAI GPT-4o
- Origin tracing: Perplexity API or SerpAPI (optional; falls back if missing)

## Project Structure

```text
.
├── app.py
├── requirements.txt
├── .env
├── .gitignore
├── README.md
├── templates/
│   └── index.html
└── static/
    ├── style.css
    └── script.js
```

## Setup

1. Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Configure API keys in `.env`:

```env
OPENAI_API_KEY=your_openai_api_key_here
PERPLEXITY_API_KEY=your_perplexity_api_key_here
SERPAPI_KEY=your_serpapi_key_here
```

Notes:
- `OPENAI_API_KEY` enables GPT-4o misinformation analysis.
- Add either `PERPLEXITY_API_KEY` or `SERPAPI_KEY` to improve origin tracing.
- If tracing/search keys are missing, app still works with fallback output.

4. Run the app:

```bash
python app.py
```

5. Open browser:

```text
http://127.0.0.1:5000
```

## API Endpoint

### `POST /analyze`

Request:

```json
{
  "input": "Paste text or URL here"
}
```

Response (shape):

```json
{
  "verdict": "Fake",
  "confidence": 87,
  "reasons": ["...", "..."],
  "origin_trace": {
    "first_known_source": "...",
    "first_seen_date": "...",
    "spread_path": ["..."],
    "timeline": ["..."]
  },
  "fact_checks": [
    { "title": "Reuters Fact Check", "url": "https://www.reuters.com/fact-check/" }
  ]
}
```

## Important Caveat

This app provides probabilistic AI-assisted analysis, not definitive truth adjudication. For sensitive decisions, always verify with primary sources and professional fact-checking organizations.
