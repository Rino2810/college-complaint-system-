# 🏫 CampusCare — College Complaint Management System

> A modern, role-based web platform designed to digitize and centralize campus grievance reporting, triage, department routing, and lifecycle resolution.

![CampusCare Dashboard](https://img.shields.io/badge/FastAPI-0.110.0-009688.svg?style=flat-square&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB.svg?style=flat-square&logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite-003B57.svg?style=flat-square&logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)

---

## ✨ Features

- 🛡️ **Role-Based Access Control (RBAC)**:
  - **Student**: File complaints with priority, location, and photo evidence; track lifecycle progress; comment on updates; validate fixes and close tickets.
  - **Staff**: View department queue, accept assigned tickets, transition status to *In Progress*, and submit resolution fix summaries.
  - **Administrator**: Comprehensive dashboard with live analytics, category distribution charts, staff assignment, priority overrides, and full lifecycle controls.
- ⚡ **1-Click Demo Switcher**: Instant switching between Student, IT Staff, Infrastructure Staff, and Administrator accounts for live demonstration.
- 🔄 **6-Stage Status Workflow Engine**:
  $$\text{Submitted} \longrightarrow \text{Under Review} \longrightarrow \text{Assigned} \longrightarrow \text{In Progress} \longrightarrow \text{Resolved} \longrightarrow \text{Closed}$$
- 💬 **Live Activity & Audit Stream**: Real-time comment threads and audit tracking on every ticket.
- 📊 **Analytics Dashboard**: Live KPI cards, category breakdown meters, and urgent priority badges.

---

## 🏗️ Project Architecture

```
college_complaint_system/
├── backend/
│   ├── main.py            # FastAPI entry point & route mounting
│   ├── database.py        # SQLite schema & seed data generator
│   ├── auth.py            # JWT tokens & RBAC middleware
│   ├── models.py          # Pydantic schemas & validation
│   └── routes/
│       ├── auth.py        # /api/auth (login, register, me)
│       ├── complaints.py  # /api/complaints (CRUD, comments, file uploads)
│       ├── admin.py       # /api/admin (routing, status engine, stats)
│       └── categories.py  # /api/categories
├── frontend/
│   ├── index.html         # Responsive semantic SPA UI
│   ├── styles.css         # Modern dark glassmorphism design system
│   └── app.js             # Vanilla JS client & API integration
├── uploads/               # Complaint image attachments storage
├── test_app.py            # Automated integration test suite
├── run.py                 # Easy local server runner
└── requirements.txt       # Python dependencies
```

---

## 🚀 Getting Started

### 1. Clone the Repository
```bash
git clone https://github.com/<your-username>/college-complaint-system.git
cd college-complaint-system
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the Server
```bash
python run.py
```

- **Web Portal**: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive Swagger Docs**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc API Reference**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

---

## 👥 Pre-Configured Demo Accounts

All accounts use the password: `password123`

| Role | Name | Email | Department / Description |
| :--- | :--- | :--- | :--- |
| **Student** | Alex Rivera | `alex.student@campus.edu` | Student account |
| **Student** | Elena Rostova | `elena.student@campus.edu` | Student account |
| **IT Staff** | Dr. Marcus Vance | `dr.vance@campus.edu` | IT & Network Services |
| **Infra Staff**| Eng. Sarah Jenkins | `sarah.j@campus.edu` | Hostel & Infrastructure |
| **Admin** | Campus Admin | `admin@campus.edu` | Full administrative control |

---

## 🧪 Running Tests

```bash
python test_app.py
```

---

## 📄 License

This project is licensed under the MIT License.
