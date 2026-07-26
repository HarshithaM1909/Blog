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

## How it works

### Data model

```
User (Django auth)
 └── Post  (author FK, one category, many tags)
      ├── Category   (FK, nullable — set null if the category is deleted)
      ├── Tag        (M2M, free-text tags parsed from a comma-separated field)
      ├── Comment    (FK back to Post, one per submission)
      └── Like       (FK to Post + User, unique together — one like per user per post)
```

- **`Post.description`** is stored as raw Markdown text. It's only converted
  to sanitized HTML at render time (see below) — the database never stores HTML.
- **`Like`** has a `UniqueConstraint(post, user)`, so "toggling" a like is just
  a get-or-create-or-delete on that one row — there's no boolean flag to keep in sync.

### Request flow for the core user journeys

1. **Auth** — `sign_up` creates a `User` and logs them in immediately;
   `logout_view` ends the session. Every other view is `@login_required`,
   redirecting anonymous visitors to `/login/`.
2. **Browse the feed** (`home` view) — builds one annotated queryset
   (`Count` for likes/comments, `Exists` for "did I like this") off `Post`,
   then narrows it with whatever's in the query string (`?q=`, `?category=`,
   `?tag=`), and paginates the result. All filtering happens in the database,
   not in Python.
3. **Write / edit a post** (`create_post` / `edit_post`) — `PostForm` handles
   title, description, category, image, and a `tags_input` text field
   (`"django, tutorial"` → parsed and `get_or_create`'d into real `Tag` rows
   after the post itself is saved). Editing reuses the exact same form and
   template as creating, just pre-filled from an existing instance.
4. **Read a post** (`post_detail`) — the raw Markdown in `description` is
   piped through a custom template filter (`markdownify`): rendered to HTML
   via `python-markdown`, then sanitized with `bleach` against an allow-list
   of tags/attributes before it ever reaches the page. This is what stops a
   post body from being able to inject a `<script>` tag.
5. **Like a post, live** (`toggle_like`) — the heart button `POST`s to
   `/post/<id>/like/`. If the request came from htmx (`HX-Request` header),
   the view returns just the small `like_button_inner.html` partial
   (icon + count), which htmx swaps in place — no page reload, no full
   template re-render.
6. **Comment on a post, live** — the comment form `POST`s back to the same
   detail page. On success, htmx swaps the form area with a fresh empty form
   *and* out-of-band-swaps the comments list, so the new comment appears
   immediately above the (now-cleared) form. A validation error (e.g. empty
   comment) re-renders the same partial with the form's error message, still
   with no full page reload.

```mermaid
sequenceDiagram
    participant Browser
    participant Django
    participant Postgres

    Browser->>Django: POST /post/12/like/  (HX-Request: true)
    Django->>Postgres: get_or_create(Like, post=12, user=me)
    Postgres-->>Django: created or deleted
    Django-->>Browser: like_button_inner.html (icon + count)
    Browser->>Browser: htmx swaps #like-inner-12 in place
```

### Deployment flow

Local dev runs against the same Supabase Postgres instance as production
(via `DATABASE_URL`), so there's no separate "dev database" to keep in sync.
Pushing to GitHub and pointing Render at `render.yaml` is the only deploy
step — see [Deploying to Render](#deploying-to-render) below for the
build/start commands Render runs automatically.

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
