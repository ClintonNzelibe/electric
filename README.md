⚡ Electric

Production-Ready Python Web Application

📌 Overview

Electric is a Python-based web application developed to support the digital infrastructure of Ekenedilichukwu Global Concept Ltd (Powerhouse Tech & Decor).

The project demonstrates backend architecture design, application structuring, deployment configuration, and environment management for a production-ready web service.

🌍 Live Deployment:
https://ekenedilichukwuglobalconceptngltd.com/

This repository showcases my ability to:

Structure scalable Python web applications

Configure WSGI-compatible deployments

Manage dependencies and runtime environments

Prepare applications for cloud hosting

Organize database migrations and application modules

🏗 Architecture & Design

The project follows a modular structure separating:

Core application logic (elec/)

Runtime configuration (instance/)

Database migrations (migrations/)

Application entry point (starter.py)

Deployment configuration (Procfile)

High-Level Flow
Client Request
     ↓
WSGI Server
     ↓
starter.py (Application Entry)
     ↓
Core Modules (elec/)
     ↓
Database / Templates

The application is structured for maintainability, extensibility, and deployment portability.

📁 Project Structure
electric/
│
├── elec/              # Core application modules
├── instance/          # Environment-specific configs
├── migrations/        # Database schema migrations
├── starter.py         # Application entry point
├── requirements.txt   # Python dependency management
├── Procfile           # Cloud deployment configuration
└── .gitignore
🛠 Tech Stack

Python

HTML

WSGI-compatible server

Environment-based configuration

Dependency management via pip

Cloud-ready deployment setup

⚙️ Local Development Setup
Clone Repository
git clone https://github.com/ClintonNzelibe/electric.git
cd electric
Create Virtual Environment
python -m venv venv

Activate:

Windows

venv\Scripts\activate

Mac/Linux

source venv/bin/activate
Install Dependencies
pip install -r requirements.txt
Run Application
python starter.py
☁️ Deployment Readiness

The project includes a Procfile for cloud platforms:

web: python starter.py

This makes it compatible with:

Heroku

Render

Railway

VPS (Gunicorn + Nginx setup)

Production best practices implemented:

Environment-based configuration separation

Dependency pinning via requirements.txt

Structured application entry point

Migration handling

💡 Engineering Highlights

Modular project organization

Clear separation of runtime configuration

Cloud deployment compatibility

Maintainable file structure

Production-oriented setup

This repository demonstrates backend engineering fundamentals including deployment workflow, environment isolation, and application structure.

👨‍💻 Developer

Clinton Nzelibe
GitHub: https://github.com/ClintonNzelibe
