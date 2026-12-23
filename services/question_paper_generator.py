"""Transparent question-paper generation with optional API-backed generation."""

import json
import urllib.request
from urllib.error import HTTPError, URLError


def generate_question_paper(config, subject_name, course_code, units, topics, exam_type,
                           duration, total_marks, question_count, difficulty, bloom_level,
                           question_types, marks_distribution, instructions):
    api_url = config.get("QUESTION_PAPER_LLM_API_URL")
    api_key = config.get("QUESTION_PAPER_LLM_API_KEY")
    model = config.get("QUESTION_PAPER_LLM_MODEL")
    prompt = {
        "messages": [
            {
                "role": "system",
                "content": "Generate a question paper JSON object only. Keys: institution, department, subject_name, course_code, exam_type, duration, total_marks, instructions, sections (array of {name, questions:[{number,text,marks,unit,type,bloom_level}]}), answer_key (array). Do not fabricate unavailable academic data."
            },
            {
                "role": "user",
                "content": json.dumps({
                    "subject_name": subject_name,
                    "course_code": course_code,
                    "units": units,
                    "topics": topics,
                    "exam_type": exam_type,
                    "duration": duration,
                    "total_marks": total_marks,
                    "question_count": question_count,
                    "difficulty": difficulty,
                    "bloom_level": bloom_level,
                    "question_types": question_types,
                    "marks_distribution": marks_distribution,
                    "instructions": instructions,
                }),
            },
        ],
        "temperature": 0.35,
    }
    if api_url and api_key:
        payload = dict(prompt)
        payload["model"] = model
        request = urllib.request.Request(
            api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.loads(response.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            generated = json.loads(content)
            if isinstance(generated, dict):
                return generated, "llm"
        except (HTTPError, URLError, KeyError, json.JSONDecodeError, TimeoutError):
            pass

    sections = []
    remaining = int(question_count)
    if marks_distribution:
        for section in marks_distribution:
            count = min(remaining, int(section["count"]))
            questions = []
            for index in range(count):
                unit = units[index % len(units)] if units else "Unit not selected"
                topic = topics or "Selected subject topics"
                prompts = [
                    f"Explain a core concept of {topic} and illustrate it with a practical example.",
                    f"Compare two important elements of {topic} and discuss when each is appropriate.",
                    f"Apply {topic} to a realistic scenario and justify the chosen approach.",
                    f"Analyze a common misconception in {topic} and explain correct reasoning.",
                ]
                questions.append({
                    "number": index + 1,
                    "text": prompts[index % len(prompts)],
                    "marks": section["marks"],
                    "unit": unit,
                    "type": question_types[index % len(question_types)] if question_types else "Short Answer",
                    "bloom_level": bloom_level,
                })
            sections.append({"name": section["name"], "questions": questions})
            remaining -= count
            if remaining <= 0:
                break
    else:
        topic = topics or subject_name
        prompts = [
            f"Explain a core concept of {topic} and illustrate it with a practical example.",
            f"Compare two important elements of {topic} and discuss when each is appropriate.",
            f"Apply {topic} to a realistic scenario and justify the chosen approach.",
            f"Analyze a common misconception in {topic} and explain correct reasoning.",
        ]
        sections.append({
            "name": "Section A",
            "questions": [{
                "number": index + 1,
                "text": prompts[index % len(prompts)],
                "marks": 1,
                "unit": units[index % len(units)] if units else "Unit not selected",
                "type": question_types[index % len(question_types)] if question_types else "Short Answer",
                "bloom_level": bloom_level,
            } for index in range(int(question_count))]
        })
    return {
        "institution": "CampusMind ECAP",
        "department": "Faculty department",
        "subject_name": subject_name,
        "course_code": course_code,
        "exam_type": exam_type,
        "duration": duration,
        "total_marks": total_marks,
        "instructions": instructions,
        "sections": sections,
        "answer_key": [],
    }, "template"
