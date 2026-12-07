# BarangayCare

**A Patient Visit and Medicine Inventory System for a Barangay Health Center**

BarangayCare is a Django web application for authorized staff at a single barangay health center. It centralizes patient and visit records, medicine inventory by batch, medicine dispensing, and operational reports in a PostgreSQL database.

## Live Deployment

**Application URL:** https://barangaycare-gustilo-giancarlo-g02.onrender.com/

## Test Accounts

Use these dedicated test accounts to explore the application's role-based features.

| Role | Email | Password |
|---|---|---|
| Admin | `giancarlo.gustilo@cit.edu` | `Champagne2004` |
| Health Worker | `phoenixvalo@gmail.com` | `bogart2004` |

*These accounts are intended for testing only. Do not use personal or production account credentials.*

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

## Local Setup (Windows)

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

## Production Deployment

BarangayCare is deployed using **Render** with **Supabase PostgreSQL** and Supabase Storage.

Deployment steps:

1. Prepare the production PostgreSQL database using Supabase.
2. Configure the required production environment variables in Render, including database, Django security, allowed-host, and Supabase Storage settings.
3. Connect the GitHub repository to the Render web service.
4. Configure the production build and start commands and static file handling.
5. Deploy the application through Render.
6. Apply database migrations and prepare static files as required by the deployment configuration.
7. Open the deployed application and verify that login, role-based access, and the system's main features work correctly.

**Live application:** https://barangaycare-gustilo-giancarlo-g02.onrender.com/

Never commit `.env` files, database credentials, secret keys, or other private configuration values to the repository.

## Tests and Checks

Run the automated suite and Django checks with:

```cmd
py manage.py check
py manage.py test --keepdb
```

For the production security checklist, set deployment environment values in the host and run:

```cmd
py manage.py check --deploy
```

## Documentation

Project design and completion documents are maintained separately in the `docs/` directory.
