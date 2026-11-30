# Linkding

The official Linkding image (`sissbruecker/linkding:1.47.0`, MIT) with its SQLite data on the volume at `/etc/linkding/data`.

- Linkding has no self sign-up. Setup creates (or, on a rerun, updates) the `admin` superuser with the creator's email and the generated password through `manage.py shell`, as the `www-data` user. The password reaches setup on stdin and the Django shell as an env value of that one process, never on a command line. Traefik routes nothing to the app until the ready file exists.
- `LD_CSRF_TRUSTED_ORIGINS` is the app's address, so sign-in works behind the HTTPS proxy.
- Sign in at `/login` with the `admin` user and the password shown in the console. The admin adds other users in the Django admin at `/admin`.
- Linkding has no separate database here, so CloudPloy database backups do not cover it.
