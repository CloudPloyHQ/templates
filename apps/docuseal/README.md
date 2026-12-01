# DocuSeal

The official DocuSeal image (`docuseal/docuseal:3.4.1`) with a Postgres 17 database.

- Licence: AGPL-3.0 with an additional term under section 7(b): the DocuSeal attribution in the interface must stay. CloudPloy runs the image unchanged.
- DocuSeal shows a first-visit setup page that creates the first account. Setup creates that account on localhost with `rails runner` (the password reaches Ruby on stdin) with the creator's email address, the same records DocuSeal's own setup page writes. Traefik routes nothing to the app until the ready file exists. DocuSeal has no public sign-up; the admin invites users.
- Uploaded and signed documents are stored on the volume at `/data`. A backup of the app's database also holds an archive of that volume.
- Sign in at `/sign_in` with the creator's email address and the password shown in the console. Email (invites, signing requests) needs SMTP settings in DocuSeal's own settings.
