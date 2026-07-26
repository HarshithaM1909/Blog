# Inkwell

A full-stack Django blogging platform: authentication, posts with images,
categories and tags, Markdown-formatted content, comments, and likes — with
htmx-powered live interactions (no page reloads) and a PostgreSQL (Supabase)
backend.

## Features

- Email/username signup & login (Django auth)
- Create, edit, and delete posts — with an image upload and Markdown-formatted body
- Category and tag filtering, full-text-ish search across title/description
- Comments and likes that update live via htmx, no page refresh
- Responsive, custom-themed UI (light/dark mode aware)

## Tech stack

Django 6, PostgreSQL (Supabase), htmx, Bootstrap 5 + django-crispy-forms,
Pillow (image uploads), Python-Markdown + bleach (sanitized Markdown
rendering), gunicorn + WhiteNoise (production serving).

## Local setup

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
cp .env.example .env          # then fill in DATABASE_URL, SECRET_KEY, etc.

python manage.py migrate
python manage.py runserver
```

### Environment variables

See `.env.example` for the full list. At minimum you need:

- `SECRET_KEY` — any long random string for local dev
- `DATABASE_URL` — a Postgres connection string (a free [Supabase](https://supabase.com) project works well)
- `DEBUG` — `True` for local development

## Running tests

```bash
python manage.py test main
```

## Deploying to Render

This repo includes a `render.yaml` blueprint.

1. Push this repo to GitHub.
2. In the Render dashboard: **New > Blueprint**, point it at the repo.
3. Render reads `render.yaml` and provisions a web service automatically —
   `SECRET_KEY` is generated for you.
4. When prompted, set `DATABASE_URL` to your Supabase connection string
   (**Settings > Environment** if you need to set it after the fact).
5. Deploy. Render runs the build command (`pip install`, `collectstatic`,
   `migrate`) and starts the app with gunicorn.

No manual server config needed — `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`
pick up Render's assigned hostname automatically via `RENDER_EXTERNAL_HOSTNAME`.

**Without the blueprint**, create a Web Service manually with:
- Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
- Start command: `gunicorn website.wsgi:application`
- Environment variables: `SECRET_KEY`, `DATABASE_URL`, `DEBUG=False`

### Known limitation: uploaded images on Render's free tier

Post images are stored on local disk (`MEDIA_ROOT`). Render's free-tier
filesystem is ephemeral — uploaded images will be lost on redeploy or
restart. For persistent image storage in production, wire up an external
object store (e.g. `django-storages` with Supabase Storage or S3) or add a
Render persistent disk (paid). Everything else (database, auth, posts,
comments, likes) is unaffected since that all lives in Postgres.
