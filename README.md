# CloudPloy templates

The build recipes, one-click app templates and base images CloudPloy uses to run apps on your
servers, in the open.

- **Stacks**: `stacks.json` lists every language and framework CloudPloy deploys from a plain
  repository (PHP, Laravel, Symfony, Rails, Ruby, Go, Rust, Node.js, Next.js, Nuxt, Astro,
  Deno, Bun, Python, Django, FastAPI, Flask, Java, Spring Boot, ASP.NET Core, Elixir, Phoenix,
  static sites): how each is detected, its port, the database it needs, the variables a new
  app gets and the release step (migrations).
- **Recipes**: one folder per framework or runtime. Each holds the `Dockerfile` CloudPloy
  generates for that stack and a `template.json` describing it (frameworks, how they are
  detected, default port, start command, placeholders).
- **App templates**: `apps/<id>/template.json`, one folder per one-click app (WordPress,
  Ghost, n8n, Uptime Kuma, Umami, Metabase, Directus, NocoDB, Grafana, Gitea, SearXNG, Memos,
  DocuSeal, Listmonk, Linkding, Actual Budget, Mealie, Paperless-ngx, Excalidraw). An app
  from a template runs a pinned image with no build, an optional database and lasting
  volume, and an optional one-time setup.
- **Images**: `images.txt` pins every third-party image CloudPloy runs (the PHP base,
  Composer, Traefik, Postgres, MySQL, Valkey and the one-click app images). A daily workflow
  copies each one, every architecture and the same digest, to
  `ghcr.io/cloudployhq/<name>:<tag>`. Servers pull from there, so builds never wait on
  Docker Hub's pull limit or on one cloud's registry.

This repo holds no secrets. The mirror workflow logs in to GHCR with the workflow's own
`GITHUB_TOKEN` and nothing else.

## Layout

```
stacks.json                  language and framework stacks: detection, port, database, env, release
images.txt                   pinned image list: <name>:<tag> <source>@sha256:<digest>
scripts/mirror.sh            copies images.txt to the registry and checks each digest
.github/workflows/mirror.yml runs mirror.sh daily, on a push to images.txt and by hand
scripts/bump.py              finds newer upstream releases and opens one PR per image
.github/workflows/bump.yml   runs bump.py every Monday and by hand
.github/workflows/check.yml  images.txt and the template files agree, every source digest exists
php/Dockerfile               Laravel, Symfony and plain PHP apps
php/template.json            frameworks, detect rules, port, start command, placeholders
apps/<id>/template.json      one-click app: image, port, volume, database, env, setup
apps/<id>/README.md          what the app gets and how its owner signs in (optional)
```

Stacks other than PHP build with Railpack (Nixpacks when Railpack finds nothing), so they have
no recipe folder. A stack gets a folder only when Railpack's result is not ready for
production. Railpack's frontend, builder and runtime images are in `images.txt`. Nixpacks still
builds from this registry: its build image is `nixpacks:ubuntu-1745885067` in `images.txt`,
and the Go, Rust and Scala run images (`ubuntu:noble`, `eclipse-temurin:*-jre-jammy`) are there too.

## How CloudPloy uses it

Brain (the CloudPloy API) does not fetch from this repo while it deploys. It vendors a copy of
the recipe folders and `apps/` at one commit (`src/recipes/` in brain, with the commit in
`src/recipes/COMMIT`) and compiles them in. Brain's CI fails when the vendored copy differs
from this repo at that commit. A change here reaches customers only when brain is moved to
the new commit and released.

A stack with `"database": "postgres"` (Laravel, Rails, Django, Phoenix, Symfony with Doctrine)
needs a database to run its first deploy. When CloudPloy detects it, the new-app form offers to create that
database on the same server and link it, and the first deploy waits for it.

Placeholders such as `{PHP_IMAGE}` are filled by brain with images from
`ghcr.io/cloudployhq`, pinned by digest.

## Language stacks (`stacks.json`)

The order of `stacks` is the detection order: the first stack whose rule holds wins, and
`custom` is last. A repository's own Dockerfile is used before any of this. Each stack has:

| Field | Meaning |
|---|---|
| `id`, `name`, `language` | The app `type` and how the console names it |
| `runtime`, `confidence` | Copied into the detection result |
| `detect` | Rules, any one may match. Within a rule every key must hold: `files` (all present), `any_files` (one present), `package` (a package.json dependency), `composer` (a composer.json require), `gem` (a Gemfile gem), `python` (a package in requirements.txt, pyproject.toml or Pipfile), `text` (a file contains one of the strings) |
| `builder` | `php`: the recipe in `php/`. `auto`: Railpack, Nixpacks as fallback |
| `port`, `health_path` | The port the app gets in `PORT`, and the path to check |
| `database`, `database_when` | The engine CloudPloy offers to create and link, when the rule holds (always, without a rule) |
| `database_url_query` | Added to the linked database's URL, `{version}` being the engine version (Doctrine's `serverVersion`) |
| `env_from` | PHP recipe only: the repository file the app's `.env` starts from (Symfony's committed `.env`; default `.env.example`) |
| `env` | Variables a new app starts with: a string, or `{"generate": n}` for n random bytes as hex, made once per app and stored encrypted |
| `release`, `release_when` | A shell command run in a one-off container from the new image, with the app's environment, before the new version goes live (migrations) |
| `from_git`, `note` | `false` when the stack deploys another way (WordPress); a line for the docs |

To add a framework, add its entry above the more general one it would otherwise match
(Django above Python), then vendor the commit in brain. CloudPloy's public API lists the
vendored stacks at `GET https://brain.cloudploy.com/v1/stacks`.

## Add or change a build recipe

1. Add a folder `<stack>/` with a `Dockerfile` and a `template.json` like `php/`.
2. Add every image the Dockerfile pulls to `images.txt`, pinned by its multi-arch index
   digest. Prefer the `public.ecr.aws/docker/library` copy of an official image as the source.
3. Merge to `main`. The mirror workflow copies new images; check its run is green.
4. In brain, run `scripts/sync-templates.sh <commit>` and open a PR.

## Upstream bumps

The Bump images workflow runs every Monday (and by hand). For each image in `images.txt` it
asks the source registry for newer tags and opens one PR per image. It never merges anything.

| Image tag | What it proposes |
|---|---|
| 3 or more numbers (`2.49.6`, `v3.7.19`, `2026.11.0`) | the newest tag with the same first number as a PR `bump`; the newest with a higher first number as a draft PR `major`, for review |
| fewer numbers or none (`postgres:17`, `mysql:8.4`, `ubuntu:noble`) | the new digest behind the same tag (upstream patches). A newer series is never proposed |
| `nixpacks`, `eclipse-temurin`, `railpack-*`, `excalidraw`, `searxng` | nothing (`SKIP` in `scripts/bump.py` says why) |

Only tags shaped like the current one count (same text before and after the number), so betas,
`-rc` and other variants are ignored. A bump is skipped when the new image lost a linux/amd64
or linux/arm64 build the old one had. Close a PR you do not want; its branch stays, so that
version is not proposed again. A PR that conflicts after a neighbouring line of `images.txt` was
bumped is closed with its branch deleted (`gh pr close -d`); the next run proposes it again. PRs opened with the workflow's token start no workflow, so the
workflow dispatches `check.yml` on each branch. Its result shows in the PR's checks.

To take a bump:

1. Run the new image (a template deploy on a test team, or `docker run`), then merge the PR.
2. The mirror run on `main` copies the image to `ghcr.io/cloudployhq`. Wait for it to succeed.
3. In brain, the Bump image pins workflow (Wednesdays, or `gh workflow run bump-pins.yml -R CloudPloyHQ/brain`)
   vendors templates main with `scripts/sync-templates.sh`, moves the Rust pins (Traefik, Postgres,
   MySQL, Valkey, the PHP base, Composer, the Ubuntu run image) with `scripts/sync-pins.py` and
   opens a brain PR. It is a draft for a major version or a database engine that moved by more than
   a patch. It waits when the mirror run has not finished. Nixpacks, Railpack and Temurin pins move
   with their version constants by hand. Run the new image, wait for CI, merge.

Moving a tag keeps the old digest in the package, so servers pinned to it can still pull it.

## Add an app template

1. Add `apps/<id>/template.json`. The id is lowercase letters, digits and `-`, and starts the
   app's address. Copy a folder that is close (`uptime-kuma/` has no database, `n8n/` has
   Postgres, `ghost/` and `wordpress/` have MySQL). Fields:

   | Field | Required | Meaning |
   |---|---|---|
   | `id`, `name`, `description` | yes | shown in the console and to MCP clients |
   | `image` | yes | `{{registry}}/<name>:<tag>@sha256:<digest>`, a line in `images.txt` |
   | `port` | yes | the container port Traefik routes |
   | `memory_mb` | yes | the app's own free-memory minimum (at least 64); the database's cap comes on top |
   | `volume` | no | absolute path of one lasting volume; the app then runs one copy |
   | `database` | no | `postgres`, `mysql` or `redis`: made with the app, linked, deleted with it |
   | `env` | no | variables CloudPloy owns for the app |
   | `command` | no | the container's command as a list of words (exec form; the image's entrypoint stays). Static text: no placeholders and never a secret. CloudPloy offers a template with a command only to teams with the `brain_template_command` flag |
   | `init` | no | a `sh` script run before `command` at every start of the container, so it must be idempotent: install on the first boot, do nothing after (Listmonk: `--install --idempotent`). A failure stops the start. Needs `command` |
   | `setup` | no | `command` (sh, the admin secret on stdin), optional pinned `image` and `user`, optional `ready` file on the volume that the command creates last. The secret never goes in a command's arguments, where `ps` shows it: hand it on stdin (`--password-from-stdin`, `--prompt`, `process.stdin`), as a `printf` argument piped on (curl `-K -` reads a config from stdin), or as an env assignment in front of one command. Brain's tests refuse anything else |
   | `admin` | no | `user` and `path` of the admin account; needs a `setup` |

   Env values may use `{{secret}}` (generated once, stored encrypted), `{{app.url}}` and
   `{{database.host}}`, `.port`, `.user`, `.password`, `.name`, `.url`. Anything else is
   literal text. Never put a real secret in a template.
2. If the app has a first-visit sign-up page, claim it in `setup` and set `setup.ready`, so
   the app is never public before the setup ran.
3. Add the image (and the setup image) to `images.txt`, merge, and check the mirror run is
   green.
4. Optionally add `apps/<id>/README.md` with what the app gets and its limits.
5. In brain, run `scripts/sync-templates.sh <commit>`, add the id to the list test, and open a
   PR. Brain's tests check every template file.
