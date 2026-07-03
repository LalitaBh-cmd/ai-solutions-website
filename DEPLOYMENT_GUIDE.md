# Free Hosting Deployment Guide

## Best beginner option: Render

Render is the best free hosting choice for this project because it supports Python web services directly. GitHub Pages, Netlify and basic Vercel deployments are better for static sites, but this website needs Flask routes, sessions, forms, SQLite and an admin panel.

## Step-by-step deployment

1. Create a GitHub account at https://github.com.
2. Create a new repository, for example `ai-solutions-website`.
3. Upload the contents of this `ai_solutions_website` folder to the repository.
4. Create a Render account at https://render.com.
5. Choose **New +** then **Web Service**.
6. Connect your GitHub repository.
7. Use these settings:

```text
Name: ai-solutions
Runtime: Python 3
Build Command: pip install -r requirements.txt
Start Command: gunicorn app:app
Plan: Free
```

8. Add environment variables in Render:

```text
FLASK_DEBUG=0
SECRET_KEY=<a long random secret>
OPENAI_API_KEY=<optional, best for advanced chatbot replies>
ANTHROPIC_API_KEY=<optional, only if you want live AI API answers>
```

9. Click **Create Web Service**.
10. Wait for the build to finish, then open the Render URL.

## Database notes

The SQLite database is created automatically on first start and seeded with sample data. Render's free services may restart and free storage is not ideal for permanent production data, so use PostgreSQL or a paid persistent disk for a real business deployment.

Uploaded Gallery & Blog images are saved in `static/uploads`. On free hosting, local uploaded files may be lost after restarts or redeploys unless you add persistent storage. For a real production site, use Render persistent disk or a cloud image service.

## After deployment

- Visit `/admin/login`.
- Log in with the demo credentials from `README.md`.
- Change the admin password immediately.
- Open Admin > Settings and set the Admin Recovery Email.
- Submit a test enquiry from the public Contact page.
- Confirm the enquiry appears in the admin dashboard and enquiry management page.
