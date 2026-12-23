"""Assignment generation and evaluation helpers."""

import json
import urllib.request
from urllib.error import HTTPError, URLError


def _api_request(payload, config):
    url = config.get("ASSIGNMENT_LLM_API_URL")
    key = config.get("ASSIGNMENT_LLM_API_KEY")
    model = config.get("ASSIGNMENT_LLM_MODEL")
    if not url or not key:
        return None
    payload["model"] = model
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
        return json.loads(content)
    except (HTTPError, URLError, KeyError, json.JSONDecodeError, TimeoutError):
        return None


def generate_assignment_content(subject, difficulty, assignment_type, semester, language, config):
    prompt = {
        "messages": [
            {
                "role": "system",
                "content": "Generate assignment JSON only. Use keys title, description, questions (array), instructions, learning_outcomes (array), reference_answer.",
            },
            {
                "role": "user",
                "content": json.dumps({
                    "subject": subject,
                    "difficulty": difficulty,
                    "assignment_type": assignment_type,
                    "semester": semester,
                    "language": language,
                }),
            },
        ],
        "temperature": 0.4,
    }
    generated = _api_request(prompt, config)
    if generated:
        return generated, "llm"

    return {
        "title": f"{subject} - {assignment_type} Assignment",
        "description": f"Complete a {difficulty.lower()}-level {assignment_type.lower()} assignment for {subject}.",
        "questions": [
            f"Explain one core concept from {subject}.",
            f"Apply a {subject} concept to a practical example.",
            f"Identify a common misconception and explain the correct approach.",
        ],
        "instructions": "Answer in clear steps, show reasoning, and include examples where appropriate.",
        "learning_outcomes": [
            f"Explain core {subject} concepts.",
            "Apply concepts to a practical problem.",
            "Communicate the solution clearly.",
        ],
        "reference_answer": "Faculty should add a reference answer or model solution.",
    }, "template"


def evaluate_submission(assignment, answer, rubric, config):
    prompt = {
        "messages": [
            {
                "role": "system",
                "content": "Evaluate a student answer JSON only. Use keys suggested_marks, criterion_marks (object), correctness, concept_understanding, missing_concepts, strengths, improvement_suggestions, personalized_remarks.",
            },
            {
                "role": "user",
                "content": json.dumps({
                    "questions": assignment.questions,
                    "reference_answer": assignment.reference_answer,
                    "rubric": rubric,
                    "max_marks": assignment.max_marks,
                    "student_answer": answer,
                }),
            },
        ],
        "temperature": 0.2,
    }
    generated = _api_request(prompt, config)
    if generated:
        return generated, "llm"

    answer_text = (answer or "").strip()
    reference = (assignment.reference_answer or "").strip()
    reference_terms = [term.lower() for term in reference.split() if len(term) > 4][:8]
    matched = sum(term in answer_text.lower() for term in reference_terms)
    coverage = matched / len(reference_terms) if reference_terms else 0
    length_score = min(1, len(answer_text.split()) / 80)
    base = round((coverage * 0.65 + length_score * 0.35) * assignment.max_marks, 1)
    criterion_marks = {}
    for criterion in rubric:
        weight = float(criterion.get("weight", 0))
        criterion_marks[criterion["name"]] = round(base * weight / 100, 1)
    return {
        "suggested_marks": base,
        "criterion_marks": criterion_marks,
        "correctness": "Template scoring is based only on answer length and reference-term coverage.",
        "concept_understanding": "No verified conceptual evaluation is available without an AI API.",
        "missing_concepts": "Missing concepts cannot be verified from the available evidence.",
        "strengths": "Answer was submitted." if answer_text else "No answer evidence.",
        "improvement_suggestions": "Add specific concepts, examples and reasoning.",
        "personalized_remarks": "Review the answer against the reference and rubric before approving.",
    }, "template"
