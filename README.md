# BarangayCare

**A Patient Visit and Medicine Inventory System for a Barangay Health Center**

BarangayCare is a Django web application for authorized staff at a single barangay health center. It centralizes patient and visit records, medicine inventory by batch, medicine dispensing, and operational reports in a PostgreSQL database.

## Users

- **Admin:** manages Health Worker accounts, patient and visit records, medicine categories and medicines, stock batches, dispensing records, and reports.
- **Health Worker:** manages records allowed by their role, records visits and dispensing, monitors shared medicine inventory, and views reports scoped to their accessible patient visits and dispensing activity.
- **Patients:** indirect beneficiaries. The system does not provide patient logins or online registration.

## Features

- Admin and Health Worker authentication with role-based access.
- Staff account creation, profile editing, and private Supabase profile picture storage using signed URLs.
- Patient registration, search, edit, soft deactivation/reactivation, and visit history.
- Patient visits with role-based record access.
- Medicine categories and medicine catalog, with active/deactivated status.
- Stock batches with batch number, quantity, received date, expiration date, and available balance.
- Medicine dispensing tied to a patient visit. Stock is allocated by earliest expiration date first (FEFO) and decremented in a database transaction.
- Reports for monthly visits and purposes, dispensing, unexpired stock, low stock, near-expiry batches, and expired batches.
- Responsive green healthcare interface with Light/Dark theme selection remembered in the browser.

## Technology

- Python and Django
- PostgreSQL (Supabase PostgreSQL supported)
- Supabase Storage through its private S3-compatible API for profile pictures
- HTML, CSS, JavaScript

## Local setup (Windows)

1. Create and activate a virtual environment:

   ```cmd
   py -m venv venv
   venv\Scripts\activate
   ```

2. Install dependencies:

   ```cmd
   py -m pip install -r requirements.txt
   ```

3. Create a local environment file and provide your own values:

   ```cmd
   copy .env.example .env
   ```

   Set `SECRET_KEY`, `DATABASE_URL`, and the five Supabase Storage values in `.env`. Keep `.env` private and out of version control. The Supabase bucket must remain private; Django uses server-side credentials to upload, delete, and generate expiring signed download URLs.

4. Apply database migrations and start the development server:

   ```cmd
   py manage.py migrate
   py manage.py runserver
   ```

5. Visit `http://127.0.0.1:8000/`.

The project requires PostgreSQL; SQLite is not supported by the current settings.

## Production deployment preparation

Hosting provider configuration differs, so configure the following as protected environment variables in the chosen host. Never copy real secrets into this README, source files, templates, or browser JavaScript.

- `SECRET_KEY`: a unique, strong production key.
- `DEBUG=False`.
- `ALLOWED_HOSTS`: comma-separated production hostnames, without schemes (for example, `care.example.org`).
- `CSRF_TRUSTED_ORIGINS`: comma-separated full origins including `https://` (for example, `https://care.example.org`).
- `DATABASE_URL`: production PostgreSQL connection URL with TLS support.
- `SUPABASE_STORAGE_BUCKET`, `SUPABASE_S3_ENDPOINT_URL`, `SUPABASE_S3_REGION`, `SUPABASE_S3_ACCESS_KEY_ID`, `SUPABASE_S3_SECRET_ACCESS_KEY`: server-side access to the existing private `profile-pictures` bucket.
- `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, and `CSRF_COOKIE_SECURE=True` when HTTPS is enabled. These default to enabled when `DEBUG=False`.
- `SECURE_PROXY_SSL_HEADER_ENABLED=True` only if the host's trusted reverse proxy sets `X-Forwarded-Proto` and prevents clients from spoofing it. Otherwise leave it `False`.
- Keep `SECURE_HSTS_SECONDS=0` until HTTPS is verified on every production route. Increase it only after deployment checks; enable subdomains or preload only if every affected domain is HTTPS-ready.

For a first deployment, configure environment variables and HTTPS at the host, then run these commands in the release environment:

```cmd
py manage.py check --deploy
py manage.py migrate --noinput
py manage.py collectstatic --noinput
```

Serve the collected files from `STATIC_ROOT` (`staticfiles`) using the hosting platform or a configured static file server. Configure persistent PostgreSQL and private Supabase Storage before accepting real records. Confirm backups, allowed hosts, CSRF origins, HTTPS redirects, static files, and signed profile image URLs on the selected host. This repository has not been deployed to a hosting provider.

## Tests and checks

Run the automated suite and Django checks with:

```cmd
py manage.py check
py manage.py test --keepdb
```

For the production security checklist, set deployment environment values in the host and run `py manage.py check --deploy` before release.

## Documentation

Project design and completion documents are maintained separately from application source files.
