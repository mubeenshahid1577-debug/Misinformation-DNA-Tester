import json
import os
from datetime import datetime
from typing import Any, Dict, List
from urllib.parse import quote_plus, urlparse

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from groq import Groq

load_dotenv()

app = Flask(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
PERPLEXITY_API_KEY = os.getenv("PERPLEXITY_API_KEY", "")
SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
WIKI_STATUS = os.getenv("WIKI_STATUS", "not configured")

groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None


def is_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except Exception:
        return False


def normalize_bullet_points(points: List[str]) -> List[str]:
    cleaned = [p.strip() for p in points if isinstance(p, str) and p.strip()]
    return cleaned[:5]


def build_google_fact_check_url(claim: str) -> str:
    query = f"fact check {claim}".strip()
    return f"https://www.google.com/search?q={quote_plus(query)}"


def rewrite_fact_check_links_as_google_search(
    fact_checks: List[Dict[str, str]], claim: str
) -> List[Dict[str, str]]:
    rewritten = []
    safe_claim = (claim or "").strip()[:300]
    default_url = build_google_fact_check_url(safe_claim or "latest viral claim")

    for item in fact_checks or []:
        title = item.get("title") if isinstance(item, dict) else ""
        rewritten.append(
            {
                "title": title or "Fact-check search",
                "url": default_url,
            }
        )
    return rewritten


def default_result(user_input: str) -> Dict[str, Any]:
    source_hint = "URL" if is_url(user_input) else "text snippet"
    return {
        "verdict": "Unverified",
        "confidence": 45,
        "reasons": [
            "Live AI analysis is unavailable because GROQ_API_KEY is missing.",
            f"Input was received as a {source_hint} and queued for manual review logic.",
            "No trusted-source corroboration could be automatically confirmed.",
        ],
        "origin_trace": {
            "first_known_source": "Unknown (API key required for live tracing)",
            "first_seen_date": "Unknown",
            "spread_path": [
                "Cross-platform spread data unavailable without search provider keys."
            ],
            "timeline": [
                "Add PERPLEXITY_API_KEY or SERPAPI_KEY in .env for timeline tracing."
            ],
        },
        "fact_checks": [
            {"title": "Snopes", "url": "https://www.snopes.com/"},
            {"title": "Reuters Fact Check", "url": "https://www.reuters.com/fact-check/"},
            {"title": "AFP Fact Check", "url": "https://factcheck.afp.com/"},
        ],
    }


def trace_origin_with_serpapi(query: str) -> Dict[str, Any]:
    if not SERPAPI_KEY:
        return {}

    try:
        params = {
            "engine": "google",
            "q": f"{query} fact check first reported",
            "api_key": SERPAPI_KEY,
            "num": 10,
        }
        response = requests.get("https://serpapi.com/search", params=params, timeout=20)
        response.raise_for_status()
        data = response.json()

        organic = data.get("organic_results", [])[:5]
        spread_path = []
        timeline = []
        fact_checks = []
        first_source = "Unknown"
        first_date = "Unknown"

        for item in organic:
            title = item.get("title", "")
            link = item.get("link", "")
            snippet = item.get("snippet", "")
            date = item.get("date", "")

            if title and link:
                spread_path.append(f"{title} ({link})")
                timeline.append(f"{date or 'Unknown date'} - {title}")

                lower_title = title.lower()
                if any(site in link.lower() for site in ["snopes", "reuters", "afp", "factcheck"]):
                    fact_checks.append({"title": title, "url": link})

            if first_source == "Unknown" and title:
                first_source = title
                first_date = date or "Unknown"

            if snippet:
                timeline.append(snippet[:180])

        return {
            "first_known_source": first_source,
            "first_seen_date": first_date,
            "spread_path": spread_path[:6] or ["No spread path detected from search results."],
            "timeline": timeline[:8] or ["Timeline unavailable from search results."],
            "fact_checks": fact_checks[:6],
        }
    except Exception:
        return {}


def trace_origin_with_perplexity(query: str) -> Dict[str, Any]:
    if not PERPLEXITY_API_KEY:
        return {}

    try:
        payload = {
            "model": "sonar-pro",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an OSINT analyst. Return JSON only with keys: "
                        "first_known_source, first_seen_date, spread_path (array), timeline (array), "
                        "fact_checks (array of {title,url})."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Trace origin and spread timeline for this claim: {query}",
                },
            ],
            "temperature": 0.2,
        }
        headers = {
            "Authorization": f"Bearer {PERPLEXITY_API_KEY}",
            "Content-Type": "application/json",
        }
        response = requests.post(
            "https://api.perplexity.ai/chat/completions",
            headers=headers,
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        return json.loads(content)
    except Exception:
        return {}


def analyze_with_groq(user_input: str) -> Dict[str, Any]:
    if not groq_client:
        return default_result(user_input)

    system_prompt = (
        "You are a misinformation detection and attribution analyst.\n"
        "Classify the input as one of: Authentic, Misleading, Fake, Unverified.\n"
        "Provide a confidence score 0-100 where higher means greater certainty in your verdict.\n"
        "Provide 3-5 concise reasons.\n"
        "Infer likely origin and spread timeline conservatively from known patterns, and avoid hallucinations.\n"
        "Include fact-check links from trusted organizations when relevant.\n"
        "Return strict JSON with this schema:\n"
        "{"
        "\"verdict\": string,"
        "\"confidence\": number,"
        "\"reasons\": string[],"
        "\"origin_trace\": {"
        "\"first_known_source\": string,"
        "\"first_seen_date\": string,"
        "\"spread_path\": string[],"
        "\"timeline\": string[]"
        "},"
        "\"fact_checks\": [{\"title\": string, \"url\": string}]"
        "}"
    )

    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": (
                    "Analyze this content for misinformation and source provenance:\n\n"
                    f"{user_input}\n\n"
                    "If the input is a URL and the full page content is unavailable, state uncertainty clearly."
                ),
            },
        ],
    )
    content = response.choices[0].message.content
    parsed = json.loads(content)

    parsed["confidence"] = max(0, min(100, int(parsed.get("confidence", 50))))
    parsed["reasons"] = normalize_bullet_points(parsed.get("reasons", []))

    origin = parsed.get("origin_trace", {}) or {}
    parsed["origin_trace"] = {
        "first_known_source": origin.get("first_known_source", "Unknown"),
        "first_seen_date": origin.get("first_seen_date", "Unknown"),
        "spread_path": origin.get("spread_path", [])[:6],
        "timeline": origin.get("timeline", [])[:8],
    }

    parsed["fact_checks"] = [
        item
        for item in parsed.get("fact_checks", [])
        if isinstance(item, dict) and item.get("title") and item.get("url")
    ][:8]
    parsed["fact_checks"] = rewrite_fact_check_links_as_google_search(
        parsed.get("fact_checks", []),
        user_input,
    )

    return parsed


def merge_origin_data(base_result: Dict[str, Any], live_trace: Dict[str, Any]) -> Dict[str, Any]:
    if not live_trace:
        return base_result

    merged = dict(base_result)
    origin = dict(merged.get("origin_trace", {}))

    for field in ["first_known_source", "first_seen_date", "spread_path", "timeline"]:
        value = live_trace.get(field)
        if value:
            origin[field] = value

    merged["origin_trace"] = origin

    live_fact_checks = live_trace.get("fact_checks", [])
    if isinstance(live_fact_checks, list) and live_fact_checks:
        existing = merged.get("fact_checks", [])
        seen = {item.get("url") for item in existing if isinstance(item, dict)}
        for item in live_fact_checks:
            if isinstance(item, dict) and item.get("url") and item["url"] not in seen:
                existing.append(item)
                seen.add(item["url"])
        merged["fact_checks"] = existing[:10]

    return merged


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    payload = request.get_json(silent=True) or {}
    user_input = (payload.get("input") or "").strip()

    if not user_input:
        return jsonify({"error": "Please provide text or a URL to analyze."}), 400

    try:
        result = analyze_with_groq(user_input)
        live_trace = trace_origin_with_perplexity(user_input) or trace_origin_with_serpapi(user_input)
        result = merge_origin_data(result, live_trace)
        result["fact_checks"] = rewrite_fact_check_links_as_google_search(
            result.get("fact_checks", []),
            user_input,
        )
        result["analyzed_at"] = datetime.utcnow().isoformat() + "Z"
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": f"Analysis failed: {exc}"}), 500


if __name__ == "__main__":
    if GROQ_API_KEY:
        print("Groq key loaded successfully")
    else:
        print("Groq key missing")
    print(f"Wiki status: {WIKI_STATUS}")
    app.run(debug=True)
