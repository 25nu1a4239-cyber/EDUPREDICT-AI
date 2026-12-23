"""Generate transparent learning-path recommendations from stored records."""


SUBJECT_GENERAL_TOPICS = {
    "Python": ["Python fundamentals", "Control flow", "Functions", "Collections", "Practice: small Python program"],
    "Data Structures": ["Arrays and strings", "Linked structures", "Stacks and queues", "Trees", "Practice: data-structure problems"],
    "DBMS": ["Relational concepts", "SQL fundamentals", "Joins", "Normalization", "Practice: SQL queries"],
    "Mathematics": ["Core concepts review", "Worked examples", "Problem patterns", "Timed practice", "Practice: mixed problem set"],
    "Computer Networks": ["Network fundamentals", "Protocols", "Routing concepts", "TCP/IP", "Practice: network scenarios"],
}


def build_learning_path(student):
    career_goal = (getattr(student, "career_goal", None) or "").strip()
    goal_context = f" Connect examples and practice where appropriate to the student's career goal: {career_goal}." if career_goal else ""
    marks = {mark.subject.name: mark.marks for mark in student.marks if mark.subject}
    ordered = sorted(marks.items(), key=lambda item: item[1])
    weak_subjects = [name for name, value in ordered if value < 75][:3]
    if not weak_subjects:
        weak_subjects = [ordered[0][0]] if ordered else []

    assessments = {}
    for assessment in student.assessments:
        if assessment.subject is None:
            continue
        assessments.setdefault(assessment.subject.name, []).append({
            "title": assessment.title,
            "score": assessment.score / assessment.max_score * 100 if assessment.max_score else None,
        })

    items = []
    for subject in weak_subjects:
        topic_names = SUBJECT_GENERAL_TOPICS.get(subject, ["Fundamentals review", "Worked examples", "Practice tasks"])
        assessment_titles = [
            item["title"] for item in assessments.get(subject, [])
            if item["title"] and (item["score"] is None or item["score"] < 75)
        ]
        if assessment_titles:
            topic_names = list(dict.fromkeys(assessment_titles + topic_names))
            source = "recorded assessment label"
        else:
            source = "general recommendation"

        stages = ["Beginner", "Intermediate", "Advanced"]
        for index, topic in enumerate(topic_names[:5]):
            stage = stages[min(index // 2, 2)]
            items.append({
                "subject": subject,
                "stage": stage,
                "topic": topic,
                "source": source,
                "objective": f"Improve {subject} understanding and demonstrate progress through a focused {topic.lower()} task.{goal_context}",
                "resources": "Use course textbook/lecture notes and institution-approved practice materials." + (f" Include one career-context example for {career_goal}." if career_goal else ""),
                "practice": f"Complete one guided exercise and one mixed-practice exercise for {topic}." + (f" Apply the final exercise to a simple {career_goal} scenario." if career_goal else ""),
            })
    if not items:
        for subject in marks:
            topic_names = SUBJECT_GENERAL_TOPICS.get(subject, ["Fundamentals review", "Practice tasks"])
            for index, topic in enumerate(topic_names[:4]):
                items.append({
                    "subject": subject,
                    "stage": ["Beginner", "Intermediate", "Advanced"][min(index // 2, 2)],
                    "topic": topic,
                    "source": "general recommendation",
                    "objective": f"Review and strengthen {subject}: {topic}.{goal_context}",
                    "resources": "Use course textbook/lecture notes and institution-approved practice materials." + (f" Include one career-context example for {career_goal}." if career_goal else ""),
                    "practice": f"Complete a guided exercise for {topic}." + (f" Apply it to a simple {career_goal} scenario." if career_goal else ""),
                })
    return items
