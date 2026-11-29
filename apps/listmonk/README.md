# Listmonk

The official Listmonk image (`listmonk/listmonk:v6.2.0`, AGPL-3.0) with a Postgres 17 database and its media uploads on the volume at `/listmonk/uploads`.

- Listmonk needs `--install` once before its first start. The template's `init` runs `./listmonk --install --idempotent --yes` and `--upgrade --yes` before every start: the install does nothing once the tables exist, so a restart or redeploy keeps every list and subscriber. The `command` then starts Listmonk with its settings from env only (`--config ''`).
- With no user, Listmonk's admin page asks the first visitor to create the super admin. Setup creates the `admin` user with the creator's email and the generated password on localhost first, and Traefik routes nothing to the app until the ready file exists.
- Setup runs in a one-off `curl` container (`curlimages/curl:8.23.0`, MIT) on the app's network. The password reaches curl as a config on stdin (`-K -`), never on a command line. A rerun signs in with the same password and changes nothing.
- Sign in at `/admin/login` with the `admin` user and the password shown in the console.
- Set the root URL (Settings, General) to the app's address and add an SMTP server (Settings, SMTP) before sending a campaign; the template sets neither.
- Its CloudPloy backups hold the database and the uploads on the volume.
