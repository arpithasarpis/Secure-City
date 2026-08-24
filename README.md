# Secure City — Smart Civic & Law-and-Order Complaint Management System

Secure City is an intelligent full-stack complaint management platform designed to automate the lifecycle of civic issues and law-and-order reports. It features automated AI/NLP classification, geodistance routing using the Haversine formula to local Police Stations and Grama Panchayats, role-based dashboards, and strong identity protection with PII encryption.

---

## 🏛️ System Overview & Architecture

- **Backend**: Python 3.10+ / FastAPI / SQLAlchemy ORM / Pydantic
- **AI/ML Categorization**: Scikit-Learn / TF-IDF / Keyword NLP Pipeline
- **Routing Engine**: Python Haversine Geographic Distance Calculator
- **Security & Privacy**: AES-256 Fernet Encryption for citizen PII, JWT RBAC
- **Frontend**: Clean, responsive modern HTML5/CSS/JavaScript with glassmorphism UI & Kannada localization readiness
- **Database**: SQLite (Development) / PostgreSQL (Production-ready)

---

## 📁 Project Structure

```text
Secure-City/
│
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI application entry point & health check
│   │   ├── config.py            # Pydantic Settings & environment config
│   │   ├── database.py          # SQLAlchemy session & Base engine
│   │   ├── models/              # Database entities (User, Complaint, Authority, etc.)
│   │   ├── schemas/             # Pydantic validation schemas
│   │   ├── routes/              # Modular REST API endpoints
│   │   ├── services/            # Business & routing logic
│   │   ├── auth/                # JWT authentication & security dependencies
│   │   ├── ml/                  # NLP classification & Haversine router
│   │   └── utils/               # PII Encryption & ID generators
│   │
│   ├── requirements.txt         # Python dependencies
│   ├── seed.py                  # Seed sample authorities and demo accounts
│   └── run.py                   # Server startup runner script
│
├── frontend/                    # Web interface
│   ├── index.html
│   ├── css/styles.css
│   ├── js/
│   └── locales/                 # English and Kannada localization files
│
├── data/                        # SQLite storage & datasets
├── tests/                       # Automated test suite
├── README.md                    # Project documentation
└── .env.example                 # Environment configuration template
```

---

## 🚀 Quickstart Guide

### 1. Install Dependencies

From the repository root:

```bash
pip install -r backend/requirements.txt
```

### 2. Configure Environment (Optional)

Copy the `.env.example` file to `.env`:

```bash
cp .env.example .env
```

### 3. Run the Backend Server

```bash
python backend/run.py
```

Or using Uvicorn directly from the `backend/` directory:

```bash
uvicorn app.main:app --reload --port 8000
```

### 4. Verify API

- **Interactive API Documentation (Swagger)**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Alternative ReDoc UI**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
- **Health Check Endpoint**: [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)
