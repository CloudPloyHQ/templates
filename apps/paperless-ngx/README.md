# Paperless-ngx

The official Paperless-ngx image (`ghcr.io/paperless-ngx/paperless-ngx:3.5.1`, GPL-3.0) with a Valkey database as its task queue, and its SQLite data, documents and consume folder on the volume at `/usr/src/paperless/data`.

- Setup creates (or, on a rerun, updates) the `admin` superuser with the creator's email and the generated password through `manage.py shell`, as the `paperless` user. The password reaches setup on stdin and the Django shell as an env value of that one process, never on a command line. Traefik routes nothing to the app until the ready file exists.
- Sign-up stays closed (Paperless' default). `PAPERLESS_URL` is the app's address; `PAPERLESS_SECRET_KEY` is generated once.
- One task worker, one thread and one web worker keep it near 600 MB idle; OCR of large scans needs more, so the template asks for 1 GB of free memory besides its database.
- Sign in at `/accounts/login/` with the `admin` user and the password shown in the console.
- Its CloudPloy backups hold the Valkey database and the documents on the volume.
