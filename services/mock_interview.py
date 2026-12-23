"""Transparent mock-interview question and fallback evaluation helpers."""

import json
import urllib.request
from urllib.error import HTTPError, URLError


QUESTION_BANK = {
    "Technical": [
        "Explain the difference between a list and a tuple.",
        "What is the time complexity of binary search?",
        "Describe how a primary key differs from a foreign key.",
        "Explain encapsulation in object-oriented programming.",
        "How does an index improve database query performance?",
    ],
    "Behavioral": [
        "Tell me about a difficult academic or project situation and how you handled it.",
        "Describe a time you worked effectively in a team.",
        "How do you handle constructive feedback?",
    ],
    "System Design": [
        "How would you design a simple student attendance system?",
        "What components would you include in a scalable learning portal?",
        "Explain trade-offs in caching frequently used application data.",
    ],
    "HR": [
        "Why are you interested in this role?",
        "What are your strongest skills?",
        "Where do you see yourself improving professionally?",
    ],
    "Coding": [
        "Explain how you would solve a problem using an algorithm.",
        "Describe one way to detect duplicates in a collection.",
        "How would you test a function that processes student scores?",
    ],
}


KEYWORDS = {
    "technical": ["data", "complexity", "time", "key", "index", "object", "class", "database", "algorithm", "function"],
    "behavioral": ["team", "handled", "situation", "feedback", "communicate", "result", "learned"],
    "system": ["component", "database", "service", "scale", "cache", "api", "trade"],
}


def generate_questions(target_role, interview_type, difficulty, count, language, adaptive=False, api_config=None, context=None):
    api_url = (api_config or {}).get("INTERVIEW_LLM_API_URL")
    api_key = (api_config or {}).get("INTERVIEW_LLM_API_KEY")
    model = (api_config or {}).get("INTERVIEW_LLM_MODEL")
    if api_url and api_key:
        prompt = (
            "Generate a JSON array of interview questions only. "
            f"Target role: {target_role}. Type: {interview_type}. Difficulty: {difficulty}. "
            f"Language: {language}. Count: {count}. "
            f"Student context: {json.dumps(context or {})}. "
            "Each item should be a string."
        )
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "Return only valid JSON array strings, with no markdown."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4,
        }
        request = urllib.request.Request(
            api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                body = json.loads(response.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            generated = json.loads(content)
            if isinstance(generated, list) and generated:
                return [str(question) for question in generated[:count]]
        except (HTTPError, URLError, KeyError, json.JSONDecodeError, TimeoutError):
            pass
    pool = QUESTION_BANK.get(interview_type, QUESTION_BANK["Technical"])
    questions = []
    if not pool:
        pool = QUESTION_BANK["Technical"]
    for index in range(count):
        base = pool[index % len(pool)]
        prefix = f"{difficulty} difficulty · {language}: "
        questions.append(prefix + base)
    return questions


def optional_ai_evaluate(question, answer, config):
    url = config.get("INTERVIEW_LLM_API_URL")
    key = config.get("INTERVIEW_LLM_API_KEY")
    model = config.get("INTERVIEW_LLM_MODEL")
    if not url or not key:
        return None
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Evaluate this interview answer objectively. Return JSON with score (0-100), category_scores (technical_correctness,relevance,conceptual_understanding,completeness,clarity), strong_areas, weak_areas, feedback."},
            {"role": "user", "content": json.dumps({"question": question, "answer": answer})},
        ],
        "temperature": 0.2,
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = json.loads(response.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
        return json.loads(content)
    except (HTTPError, URLError, KeyError, json.JSONDecodeError, TimeoutError):
        return None


def evaluate_answer(question, answer, interview_type="Technical", config=None):
    ai_result = optional_ai_evaluate(question, answer, config or {}) if config else None
    if ai_result:
        return ai_result
    words = (answer or "").strip().split()
    lowered = (answer or "").lower()
    base = 20
    if len(words) >= 20:
        base += 35
    elif len(words) >= 8:
        base += 20
    relevant = KEYWORDS.get(interview_type.lower(), KEYWORDS["technical"])
    hits = sum(word in lowered for word in relevant)
    base += min(30, hits * 6)
    if len(words) >= 40:
        base += 15
    score = min(100, base)
    if score >= 75:
        feedback = "Good coverage and relevant detail. Strengthen it with a concrete example."
    elif score >= 45:
        feedback = "Relevant ideas are present, but add structure and clearer technical examples."
    else:
        feedback = "Answer is too brief or lacks relevant concepts. Review the topic and provide a structured explanation."
    return {
        "score": score,
        "category_scores": {
            "technical_correctness": min(100, score),
            "relevance": min(100, score),
            "conceptual_understanding": min(100, score),
            "completeness": min(100, score),
            "clarity": min(100, score),
        },
        "strong_areas": ["Relevant terms used"] if hits else [],
        "weak_areas": ["Detail", "Examples"] if score < 75 else ["Concrete example"],
        "feedback": feedback,
        "source": "transparent_template",
    }


def build_report(responses, mode):
    scores = [response.get("score", 0) for response in responses]
    overall = round(sum(scores) / len(scores), 1) if scores else 0
    categories = {}
    for response in responses:
        for category, value in response.get("category_scores", {}).items():
            categories.setdefault(category, []).append(value)
    category_scores = {
        category: round(sum(values) / len(values), 1)
        for category, values in categories.items()
    }
    strong = [category.replace("_", " ").title() for category, value in category_scores.items() if value >= 70]
    weak = [category.replace("_", " ").title() for category, value in category_scores.items() if value < 50]
    return {
        "overall": overall,
        "category_scores": category_scores,
        "strong_areas": strong,
        "weak_areas": weak,
        "feedback": "Assessment mode report completed." if mode == "Assessment" else "Practice mode report completed.",
        "recommendations": [
            "Review weak categories with concise examples.",
            "Use spaced practice and explain answers aloud in structured points.",
        ],
        "suggested_topics": weak or ["Continue core subject revision"],
    }
