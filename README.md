# Artikate Studio Backend Assessment

## Setup Instructions

These instructions will guide you through setting up and running the project locally in under 5 minutes.

### Prerequisites
- Python 3.10+
- Redis Server (Ensure Redis is running on `localhost:6379`)

### 1. Environment Setup

Create a virtual environment and activate it:
```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate
```

Install the dependencies:
```bash
pip install -r requirements.txt
```
*(If `requirements.txt` is missing, you can install the necessary packages using: `pip install django djangorestframework celery redis pytest pytest-django django-silk`)*

### 2. Database Migration

Run the Django migrations to set up the SQLite database:
```bash
python manage.py makemigrations
python manage.py migrate
```

### 3. Running the Test Suite

To verify Section 2 (Job Queue) and Section 3 (Tenant Isolation), run the `pytest` suite:
```bash
pytest
```
This will automatically execute the tests demonstrating the Celery retry logic, rate limits, and ORM multi-tenant scoping.

### 4. Running the Application

Start the Redis server (if not already running). Then, start the Celery worker in one terminal:
```bash
# Ensure your virtual environment is active
celery -A artikate_assessment worker -l INFO
```

In another terminal, start the Django development server:
```bash
python manage.py runserver
```

You can now visit the endpoints or check the Django Silk profiler at `http://127.0.0.1:8000/silk/`.

---

## Documents
- **`ANSWERS.md`**: Contains the Incident Log (Section 1), SIGKILL explanation (Section 2), Async Thread-Local explanation (Section 3), and Architecture Reviews (Section 4).
- **`DESIGN.md`**: Contains the architectural decisions and rate limiter design for the job queue (Section 2).

## Optional Loom Recording
[Insert Loom Link Here]
