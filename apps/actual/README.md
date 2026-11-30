# Actual Budget

The official Actual server image (`actualbudget/actual-server:26.11.0`, MIT) with its files on the volume at `/data`.

- Actual has one server password and no user accounts. Until it is set, the first visitor sets it. Setup sets it with the generated password through `/account/bootstrap` on localhost (a rerun only signs in), so Traefik routes nothing to the app until the ready file exists.
- Setup runs in a one-off `curl` container (`curlimages/curl:8.23.0`, MIT) on the app's network; the password reaches curl on stdin, never on a command line. The Actual image has no curl.
- Open the app's address and sign in with the password shown in the console.
- Actual has no separate database here, so CloudPloy database backups do not cover it. Each budget file can also be exported from Actual's settings.
