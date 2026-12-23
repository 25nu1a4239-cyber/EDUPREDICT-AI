"""Small transparent practice banks for demo and general syllabus practice."""


PRACTICE_BANK = {
    "PY": [
        {"id": "py1", "type": "MCQ", "prompt": "Which data structure does Python use for key/value pairs?", "options": ["List", "Dictionary", "Tuple", "Set"], "answer": "Dictionary", "explanation": "Dictionaries store key/value pairs."},
        {"id": "py2", "type": "Short answer", "prompt": "Name the Python keyword used to define a function.", "answer": "def", "explanation": "Python functions are defined with the def keyword."},
        {"id": "py3", "type": "Coding", "prompt": "Write a Python expression that returns the sum of 3 and 4.", "accepted": ["3+4", "3 + 4", "sum([3,4])"], "explanation": "The expression 3 + 4 evaluates to 7."},
    ],
    "DS": [
        {"id": "ds1", "type": "MCQ", "prompt": "Which structure follows Last-In, First-Out?", "options": ["Queue", "Stack", "Graph", "Hash table"], "answer": "Stack", "explanation": "A stack removes the most recently added item first."},
        {"id": "ds2", "type": "Short answer", "prompt": "Name the linear structure that uses FIFO.", "answer": "queue", "explanation": "Queues use First-In, First-Out."},
        {"id": "ds3", "type": "Coding", "prompt": "Give pseudocode for adding an item to a stack.", "accepted": ["push", "stack.push", "append"], "explanation": "Stack insertion is commonly called push."},
    ],
    "DBMS": [
        {"id": "db1", "type": "MCQ", "prompt": "Which SQL clause filters grouped rows?", "options": ["WHERE", "HAVING", "ORDER BY", "JOIN"], "answer": "HAVING", "explanation": "HAVING filters groups after aggregation."},
        {"id": "db2", "type": "Short answer", "prompt": "What SQL keyword combines rows from tables?", "answer": "join", "explanation": "JOIN combines related rows from tables."},
        {"id": "db3", "type": "Coding", "prompt": "Write the SQL keyword used to retrieve rows.", "accepted": ["select"], "explanation": "SELECT retrieves rows and columns."},
    ],
    "MATH": [
        {"id": "ma1", "type": "MCQ", "prompt": "What is the derivative of x^2?", "options": ["x", "2x", "x^2", "2"], "answer": "2x", "explanation": "The power rule gives d/dx(x^2)=2x."},
        {"id": "ma2", "type": "Short answer", "prompt": "What is 15% of 200?", "answer": "30", "explanation": "0.15 * 200 = 30."},
        {"id": "ma3", "type": "Coding", "prompt": "Write the expression for one half of 100.", "accepted": ["100/2", "100 / 2", "50"], "explanation": "100 divided by 2 is 50."},
    ],
    "CN": [
        {"id": "cn1", "type": "MCQ", "prompt": "Which protocol resolves domain names?", "options": ["DNS", "FTP", "HTTP", "TCP"], "answer": "DNS", "explanation": "DNS resolves names to network addresses."},
        {"id": "cn2", "type": "Short answer", "prompt": "Name the transport protocol commonly used for reliable delivery.", "answer": "tcp", "explanation": "TCP provides reliable ordered delivery."},
        {"id": "cn3", "type": "Coding", "prompt": "Write the short protocol name used for web pages.", "accepted": ["http", "https"], "explanation": "HTTP/HTTPS are used for web communication."},
    ],
}


def questions_for_subject(subject):
    code = (subject.code or "").upper()
    if code in PRACTICE_BANK:
        return PRACTICE_BANK[code]
    return [
        {
            "id": "gen1",
            "type": "Short answer",
            "prompt": f"Write one key concept you should review in {subject.name}.",
            "answer": None,
            "explanation": "This general prompt has no fixed answer; faculty or self-review should assess the response.",
        }
    ]


def score_answer(question, answer):
    answer = (answer or "").strip().lower()
    expected = question.get("answer")
    accepted = [str(value).lower() for value in question.get("accepted", [])]
    if expected is not None:
        accepted.append(str(expected).lower())
    correct = bool(answer and answer in accepted)
    if not accepted:
        correct = None
    return correct
