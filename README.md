# EDUPREDICT-AI

EDUPREDICT-AI is an AI-powered CampusMind ECAP platform that helps students and faculty monitor academic performance, identify students who may need support, and streamline campus workflows. The Flask application combines database-backed dashboards with machine-learning risk insights and optional AI-assisted study and academic support tools.

## Key features

- Student and faculty role-based dashboards
- Academic risk prediction and explainable support indicators
- Student profile, assessment, attendance, assignment, and progress views
- Timetable, learning-path, intervention, and study-plan support
- Faculty assignment, submission evaluation, feedback, and question-paper workflows
- AI-assisted PDF quiz generation, mock interview, and AI coach features
- PDF and text document processing
- Local SQLite database support
- Optional Cloudflare Tunnel exposure through `cloudflared.exe`

## Tech stack

- **Backend:** Python, Flask, Flask-SQLAlchemy
- **Database:** SQLite
- **Machine learning:** scikit-learn, pandas, NumPy, joblib
- **Frontend:** HTML, CSS, JavaScript
- **Document processing:** pypdf, python-docx, ReportLab
- **Optional deployment:** Cloudflare Tunnel

## Project structure

```text
EDUPREDICT-AI/
├── app.py                    # Main Flask application entry point
├── config.py                 # Environment and application configuration
├── models.py                 # SQLAlchemy database models
├── requirements.txt          # Python dependencies
├── cloudflared.exe           # Optional Cloudflare Tunnel executable
├── data/
│   ├── raw/                  # Source datasets
│   └── processed/            # Processed datasets
├── instance/
│   └── edupredict.db         # SQLite database
├── ml/
│   ├── train_model.py        # Model training
│   ├── predict.py            # Risk prediction/inference
│   └── preprocessing.py      # Data preparation
├── saved_models/             # Trained model and pipeline files
├── services/                 # Business logic and feature services
├── templates/                # Jinja HTML templates
├── static/
│   ├── css/                  # Stylesheets
│   └── js/                   # Browser scripts and interactions
└── tests/                    # Automated tests
```

## Getting started

### Prerequisites

- Python 3.10 or newer
- A virtual environment (recommended)

### Installation

From the project root:

```bash
python -m venv .venv
```

Activate the environment on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### Run the application

```bash
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

> The project uses Flask's development server by default. Use a production WSGI server and HTTPS for deployment.

### Optional environment variables

Configure sensitive or deployment-specific settings before starting the application:

```text
SECRET_KEY=
DATABASE_URL=
SESSION_COOKIE_SECURE=true

PDF_QUIZ_LLM_API_URL=
PDF_QUIZ_LLM_API_KEY=
PDF_QUIZ_LLM_MODEL=

ASSIGNMENT_LLM_API_URL=
ASSIGNMENT_LLM_API_KEY=
ASSIGNMENT_LLM_MODEL=

QUESTION_PAPER_LLM_API_URL=
QUESTION_PAPER_LLM_API_KEY=
QUESTION_PAPER_LLM_MODEL=

COACH_LLM_API_URL=
COACH_LLM_API_KEY=
COACH_LLM_MODEL=

INTERVIEW_LLM_API_URL=
INTERVIEW_LLM_API_KEY=
INTERVIEW_LLM_MODEL=

FEEDBACK_LLM_API_URL=
FEEDBACK_LLM_API_KEY=
FEEDBACK_LLM_MODEL=
```

Do not commit API keys or secrets to source control.

## Testing

Run the existing test suite from the project root:

```bash
python -m unittest discover -s tests -v
```

## Cloudflare Tunnel (optional)

With a tunnel configured for your Cloudflare account:

```bash
cloudflared.exe tunnel run <tunnel-name>
```

Use this only with the appropriate local and Cloudflare configuration.

## Notes

- Demo and synthetic model results should be presented as support indicators, not calibrated real-world probabilities.
- AI features require valid provider configuration to use live AI responses; fallback behavior may vary by feature.
- Database migrations and seed behavior are handled by the application startup configuration. Review changes before deploying or migrating a populated database.

## License

License details are not provided in the project information. Add the appropriate license text or a `LICENSE` file before publishing.
