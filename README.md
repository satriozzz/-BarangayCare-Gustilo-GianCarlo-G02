# BarangayCare
**A Patient Visit Management System for a Barangay Health Center**

## PROJECT DESCRIPTION

BarangayCare is a web-based system developed using Django and PostgreSQL to help manage patient records and patient visits in a barangay health center. It provides authorized health center personnel with a centralized platform for managing patient information and recording patient visits.

## CURRENT FEATURES

- Admin and Health Worker login and logout
- Role-based access for Admin and Health Workers
- User profile viewing and editing
- Staff account creation by Admin
- Patient registration and record management
- Patient search
- Patient visit recording and management
- Visit date validation
- Role-based access to patient and visit records
- Protection against unauthorized record access

## TECHNOLOGIES USED

- Python
- Django
- PostgreSQL
- Supabase
- HTML
- CSS
- Git and GitHub

## INSTALLATION AND SETUP

### 1. Clone the repository

```cmd
git clone https://github.com/satriozzz/-BarangayCare-Gustilo-GianCarlo-G02.git
```

### 2. Navigate to the project folder

```cmd
cd -BarangayCare-Gustilo-GianCarlo-G02
```

### 3. Create a virtual environment

```cmd
py -m venv venv
```

### 4. Activate the virtual environment

```cmd
venv\Scripts\activate
```

### 5. Install dependencies

```cmd
py -m pip install -r requirements.txt
```

### 6. Configure environment variables

Copy `.env.example` and rename the copy to `.env`.

```cmd
copy .env.example .env
```

Open `.env` and configure the following variables using your own values:

```env
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=your-supabase-postgresql-connection-string
```

**Important:** BarangayCare requires a PostgreSQL database. SQLite is not supported.

### 7. Apply database migrations

```cmd
py manage.py migrate
```

### 8. Start the development server

```cmd
py manage.py runserver
```

### 9. Open the application

Visit:

http://127.0.0.1:8000/

## RUNNING TESTS

To run the project's automated tests:

```cmd
py manage.py test
```

If the Supabase test database cleanup issue occurs, the following command can be used to preserve the test database:

```cmd
py manage.py test --keepdb
```

## PROJECT DOCUMENTATION

PD2 and PD3 completion reports are located in the `docs/` directory.

## PROJECT REPOSITORY

https://github.com/satriozzz/-BarangayCare-Gustilo-GianCarlo-G02

## DEVELOPER

Gian Carlo Gustilo  
BS Information Technology  
Cebu Institute of Technology–University
## Profile Picture Storage

Profile pictures use a private Supabase Storage bucket through its S3-compatible API. Django generates signed URLs for displaying images; those URLs expire after one hour.

1. In Supabase, create a private Storage bucket named `profile-pictures`.
2. In the Storage S3 configuration, enable the S3 protocol and generate a server-side access key and secret key. Copy the endpoint and region shown there.
3. Add the following variables to `.env` for local development and to your deployment environment for production. Use the values from your Supabase project's S3 configuration; do not commit real credentials.

   ```env
   SUPABASE_STORAGE_BUCKET=profile-pictures
   SUPABASE_S3_ENDPOINT_URL=https://your-project-ref.storage.supabase.co/storage/v1/s3
   SUPABASE_S3_REGION=your-project-region
   SUPABASE_S3_ACCESS_KEY_ID=your-server-side-access-key
   SUPABASE_S3_SECRET_ACCESS_KEY=your-server-side-secret-key
   ```

4. Install the updated requirements with `py -m pip install -r requirements.txt`.
5. Apply the profile picture database migration with `py manage.py migrate`.

Keep the bucket private. The S3 credentials are used only by the Django server and must never be placed in browser code.
