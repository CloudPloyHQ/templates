# Memos

The official Memos image (`neosmemo/memos:26.11.3`, MIT) with its SQLite data on the volume at `/var/opt/memos`.

- The first account Memos creates becomes its admin, and self sign-up is on by default. Setup creates the `admin` account with the generated password on localhost, then turns self sign-up off. Traefik routes nothing to the app until the ready file exists.
- Setup runs in a one-off `curl` container (`curlimages/curl:8.23.0`, MIT) on the app's network, so the short-lived sign-in token goes to curl on stdin, never on a command line. The Memos image has only BusyBox `wget`.
- Sign in at `/auth` with the `admin` user and the password shown in the console. The admin adds other users under Settings.
- Memos has no separate database here, so CloudPloy database backups do not cover it.
