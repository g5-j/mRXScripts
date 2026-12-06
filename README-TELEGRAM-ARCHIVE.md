# Telegram → encrypted ZIP → Internet Archive

This repository runs one GitHub Actions job for Telegram post
https://t.me/com_hoi4_mickey/177?single

The job downloads the two files in the Telegram album, creates two separate
AES-256 encrypted ZIP files, uploads them to separate Internet Archive items,
and removes each local source/archive after its upload completes.

Output names:
- `strategy game.zip`
- `strategy game lite.zip`

ZIP password: `hoi4` (stored as a GitHub Actions secret).

## A. Telegram session

Install Python and run these commands on a trusted device:

```bash
python -m pip install "telethon>=1.36,<2"
```

Get your Telegram API ID and API hash from https://my.telegram.org.
Set them as environment variables `TG_API_ID` and `TG_API_HASH`, then run:

```bash
python scripts/create_session.py
```

Complete Telegram login. Copy the printed session string into the repository
Actions secret named `TG_SESSION`. This string grants account access. Never
publish it; revoke the session in Telegram if it is exposed.

## B. GitHub secrets

Repository → Settings → Secrets and variables → Actions → New repository secret:

| Secret | Value |
|---|---|
| `TG_API_ID` | Telegram API ID |
| `TG_API_HASH` | Telegram API hash |
| `TG_SESSION` | Session string from section A |
| `IA_ACCESS_KEY` | Internet Archive S3 access key |
| `IA_SECRET_KEY` | Internet Archive S3 secret key |
| `ZIP_PASSWORD` | `hoi4` |

Create or use an Internet Archive account and obtain its S3 keys from account
settings. Do not commit credentials to this repository.

## C. Run the job

Open Actions → **Telegram to Internet Archive** → Run workflow.

Enter two different, unused Internet Archive identifiers, for example:

- `strategy-game-archive-2026`
- `strategy-game-lite-archive-2026`

Identifiers must be unique and use lowercase letters, numbers, dots,
underscores, or hyphens. Successful links appear in the run summary.

## Important behavior

- The Telegram message must belong to an album containing exactly two files.
  The job checks this before it starts downloading or uploading.
- If one original filename contains `lite`, that file is assigned the Lite
  name. Otherwise album order is used: first standard, second Lite.
- Files are downloaded, zipped, and uploaded one at a time to reduce disk use.
- The runner checks that there is enough temporary disk space for the current
  source and its ZIP.
- ZIP entry names are not hidden by ZIP encryption; only file contents are
  encrypted. Internet Archive item pages and filenames are public if uploaded
  publicly.
- Use only files you own or are authorized to redistribute, and follow
  Internet Archive policies.
