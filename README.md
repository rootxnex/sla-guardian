# SLA Guardian 🛡️

**SLA Guardian** is an automated, real-time SLA (Service Level Agreement) monitoring, decision, and enforcement engine designed to maintain service reliability, predict violations, and orchestrate automated remediations.

---

## 📁 Repository Structure

```text
team39/
├── frontend/          # Web dashboard and UI components
├── backend/           # API platform and core server services
├── docs/              # Technical documentation and API specifications
├── tests/             # Automated test suites
├── sample-data/       # Mock SLA metrics, logs, and benchmark datasets
├── README.md          # Project overview & guidelines
├── .gitignore         # Secret protection & build exclusions
└── .env.example       # Template for required environment variables
```

---

## 🌿 Git Branching Workflow

To maintain code quality and ensure `main` remains stable throughout development, team members operate on dedicated component branches:

- **`main`**: Production-ready, stable codebase.
- **`frontend/member1`**: UI dashboard, visualizations, and user workflows.
- **`backend/member2`**: API service layer, database integrations, and middleware.
- **`ai/member3`**: AI predictive models, log analysis, and anomaly detection.
- **`decision-engine/member4`**: Automated SLA policy evaluation and action triggers.

### Branch Rules:
1. Never commit directly to `main` for major changes.
2. Develop features on your respective branch.
3. Test locally before creating a Pull Request to merge into `main`.

---

## 🚀 Quick Start Guide

### 1. Clone & Setup Environment
```bash
git clone <repository-url>
cd team39

# Create your local environment file from template
cp .env.example .env
```

> ⚠️ **IMPORTANT**: Never commit your `.env` file or any secret keys (Gemini, OpenAI, Supabase, etc.) to version control.

### 2. Frontend Development
```bash
cd frontend
# Install dependencies & start server
npm install
npm run dev
```

### 3. Backend Development
```bash
cd backend
# Setup environment & start API server
npm install
# or for python backend:
# pip install -r requirements.txt
```

---

## 🧪 Testing

Run test suites using the following command from the project root or inside `tests/`:

```bash
# Run tests
npm test
```

---

## 📄 License & Hackathon Compliance
Developed during the hackathon by Team 39. All source code is version-controlled with progressive commit history to verify originality.
## Frontend API layer

`frontend/src/lib/api.js` is the centralized API client. It reads `VITE_API_URL` (with `NEXT_PUBLIC_API_URL` as a migration fallback), URL-encodes complaint IDs, exposes dashboard, complaint, escalation, incident, department, and simulation methods, and trims submitted text before transport. Keep API keys and database credentials out of frontend environment variables.
