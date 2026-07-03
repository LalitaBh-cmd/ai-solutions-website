# AI-Solutions Flask Website

A complete Flask and SQLite website for a UK-based AI solutions business. It includes public pages, a modern AI-themed interface, a floating chatbot, feedback/contact forms, a password-protected admin panel, CRUD management and dashboard analytics.

## Features

- Public pages: Home, About, Services, Portfolio, Events, Gallery & Blog, Feedback and Contact
- Modern blue AI design with responsive layouts, animated background grid and compact wave footer
- Active navigation highlighting on every public page
- Floating AI assistant with API support and a strong local fallback knowledge base
- Admin login, logout, sessions, flash messages and CSRF checks
- Admin dashboard analytics cards and local canvas pie charts
- CRUD management for services, events, content, enquiries, feedback and settings
- Admin image uploads for Gallery & Blog items from your device
- SQLite database with seed data
- British English content and Sunderland/UK contact information

## Run locally

```bash
pip install -r requirements.txt
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

## Initialise the database

The database is created automatically when `app.py` starts. You can also run:

```bash
python init_db.py
```

## Admin login

```text
URL: /admin/login
Username: admin
Password: admin123
```

Change the password from the admin panel before using the site beyond a local demonstration.

## Chat assistant

The assistant works without any paid API by using a broad local knowledge base for greetings, services, pricing, contact, events, hosting, security, AI, coding, writing, study and general technology questions. For advanced open-ended chat, set `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`; the `/api/assistant` endpoint will use the live AI API first and fall back locally if the request fails.

## Forgot password

The forgot-password flow uses the recovery email saved in **Admin > Settings**. The default recovery email is:

```text
admin@ai-solutions.co.uk
```

Because this prototype has no email server connected, it shows a six-digit verification code on the login page after the correct recovery email is entered. In production, connect an email provider and send that code by email instead.

## Gallery & Blog uploads

Log in to `/admin/login`, open **Content**, and use **Upload Image from Device** when adding or editing a Blog/Gallery item. Supported formats are JPG, PNG, WebP and GIF up to 5 MB. Uploaded files are saved in `static/uploads` and shown automatically on the public Gallery & Blog page.

## Recommended free hosting

Use Render for this project. GitHub Pages and Netlify are mainly for static websites, while this project needs a Python Flask server and SQLite database access.

Basic Render settings:

```text
Build Command: pip install -r requirements.txt
Start Command: gunicorn app:app
```

This repo includes `render.yaml` for easier setup.

Optional environment variables for advanced chatbot answers:

```text
OPENAI_API_KEY=<optional>
ANTHROPIC_API_KEY=<optional>
```
