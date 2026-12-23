import json
import re
import urllib.request
from urllib.error import HTTPError, URLError

from pypdf import PdfReader


def extract_pdf(path):
    reader = PdfReader(path)
    pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(pages).strip()
    chapters = []
    topics = []
    chapter_pattern = re.compile(
        r"(?im)^\s*(?:chapter\s+\d+|unit\s+\d+|section\s+\d+)[\s:.:-]*(.+?)\s*$"
    )
    heading_pattern = re.compile(r"(?m)^\s*(.{3,80})\s*$")
    for match in chapter_pattern.finditer(text):
        label = re.sub(r"\s+", " ", match.group(1)).strip(" :.-")
        if label and label not in chapters:
            chapters.append(label[:120])
    for line in text.splitlines():
        cleaned = re.sub(r"\s+", " ", line).strip(" :-")
        if (
            3 <= len(cleaned) <= 72
            and cleaned.lower() not in topics
            and (cleaned[:1].isupper() or cleaned.isupper())
            and not cleaned.endswith((".", "?", "!"))
        ):
            topics.append(cleaned)
            if len(topics) >= 20:
                break
    if not chapters:
        chapters = ["Entire document"]
    if not topics:
        topics = []
        for block in re.split(r"\n{2,}", text):
            words = " ".join(block.split())
            if 12 <= len(words) <= 90:
                topics.append(words[:90])
            if len(topics) >= 12:
                break
    return text, chapters[:30], topics[:30]


def _parse_json(content):
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?", "", content, flags=re.I).strip()
        content = re.sub(r"```$", "", content).strip()
    start = content.find("[")
    end = content.rfind("]")
    if start >= 0 and end > start:
        content = content[start:end + 1]
    parsed = json.loads(content)
    return parsed if isinstance(parsed, list) else []


def generate_with_llm(pdf_text, count, difficulty, types, config):
    api_url = config.get("PDF_QUIZ_LLM_API_URL") or config.get("COACH_LLM_API_URL") or config.get("ASSIGNMENT_LLM_API_URL")
    api_key = config.get("PDF_QUIZ_LLM_API_KEY") or config.get("COACH_LLM_API_KEY") or config.get("ASSIGNMENT_LLM_API_KEY")
    model = config.get("PDF_QUIZ_LLM_MODEL") or config.get("COACH_LLM_MODEL") or config.get("ASSIGNMENT_LLM_MODEL") or "gpt-4o-mini"
    if not api_url or not api_key:
        return None
    prompt = (
        "Create an assessment from the PDF text below. "
        f"Generate exactly {count} questions. Difficulty: {difficulty}. "
        f"Allowed question types: {', '.join(types)}. "
        "Distribute questions across the allowed types. "
        "Return JSON array only. Each item: question, type, options (array for choice types, otherwise []), "
        "answer (string), explanation (string). Questions must be supported only by the PDF text.\n\n"
        f"PDF TEXT:\n{pdf_text[:18000]}"
    )
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Generate valid JSON only. Do not invent facts outside the provided PDF."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
    }
    request = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            body = json.loads(response.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
        questions = _parse_json(content)
        return questions[:count] if questions else None
    except (HTTPError, URLError, KeyError, json.JSONDecodeError, TimeoutError):
        return None


def extractive_fallback(pdf_text, count, types):
    sentences = [
        re.sub(r"\s+", " ", sentence).strip()
        for sentence in re.split(r"(?<=[.!?])\s+", pdf_text)
        if len(sentence.strip()) >= 35
    ]
    questions = []
    for index in range(count):
        sentence = sentences[index % len(sentences)] if sentences else "The uploaded PDF contains study material."
        question_type = types[index % len(types)] if types else "Very Short Answer"
        if question_type in ("Multiple Choice Questions (MCQ)", "Multiple Select Questions"):
            words = [word.strip(".,;:") for word in re.findall(r"\b[A-Za-z][A-Za-z-]{4,}\b", sentence)]
            unique = list(dict.fromkeys(words))
            answer = unique[0] if unique else "Document concept"
            distractors = unique[1:4] or ["Not stated", "No relationship", "Outside PDF"]
            options = (unique[:1] + distractors)[:4]
            questions.append({
                "question": f"Based on the PDF, which concept is associated with: {sentence[:180]}?",
                "type": question_type,
                "options": options,
                "answer": answer,
                "explanation": sentence,
            })
        elif question_type == "True or False":
            questions.append({
                "question": f"True or false: {sentence}",
                "type": question_type,
                "options": ["True", "False"],
                "answer": "True",
                "explanation": sentence,
            })
        elif question_type == "Fill in the Blanks":
            words = sentence.split()
            blank = words[len(words) // 2] if words else "concept"
            stem = sentence.replace(blank, "__________", 1)
            questions.append({
                "question": stem,
                "type": question_type,
                "options": [],
                "answer": blank,
                "explanation": sentence,
            })
        else:
            questions.append({
                "question": f"In your own words, explain or identify the key idea in: {sentence[:220]}",
                "type": question_type,
                "options": [],
                "answer": "",
                "explanation": sentence,
            })
    return questions
