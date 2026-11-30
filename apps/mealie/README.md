# Mealie

The official Mealie image (`ghcr.io/mealie-recipes/mealie:v3.31.0`, AGPL-3.0) with a Postgres database and its images and backups on the volume at `/app/data`. The image runs unchanged.

- Mealie starts with a well-known default admin (`admin`, `MyPassword`). Setup signs in with it on localhost and changes the password to the generated one through `/api/users/password` (a rerun only checks the new one). Traefik routes nothing to the app until the ready file exists, so the default password is never reachable from outside.
- The password and the short-lived token reach curl as a `-K -` config on stdin, never on a command line.
- `ALLOW_SIGNUP=false`: the admin invites users. `BASE_URL` is the app's address.
- Setup then sets the admin's email from `changeme@example.com` to the creator's, so Mealie's login page stops showing its first-login hint with the default credentials.
- Sign in at `/login` with the `admin` user (or the creator's email) and the password shown in the console. Mealie's own first-run wizard follows the first sign-in.
- Its CloudPloy backups hold the database and the files on the volume.
