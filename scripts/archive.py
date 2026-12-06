import asyncio
import os
import re
import shutil
import sys
from pathlib import Path

import internetarchive
import pyzipper
from telethon import TelegramClient
from telethon.sessions import StringSession

WORK = Path("/tmp/telegram-archive-work")
CHANNEL = os.environ.get("TELEGRAM_CHANNEL", "com_hoi4_mickey")
MESSAGE_ID = int(os.environ.get("TELEGRAM_MESSAGE_ID", "177"))
PASSWORD = os.environ["ZIP_PASSWORD"]
API_ID = int(os.environ["TG_API_ID"])
API_HASH = os.environ["TG_API_HASH"]
SESSION = os.environ["TG_SESSION"]
IA_ACCESS = os.environ["IA_ACCESS_KEY"]
IA_SECRET = os.environ["IA_SECRET_KEY"]


def log(message):
    print(message, flush=True)


def valid_identifier(value, label):
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,99}", value or ""):
        raise RuntimeError(
            f"{label} must be 3-100 characters: lowercase letters, numbers, dot, underscore, hyphen."
        )
    return value


def message_filename(message):
    if message.file and message.file.name:
        return Path(message.file.name).name
    ext = message.file.ext if message.file else ""
    return f"telegram_{message.id}{ext or '.bin'}"


async def get_two_files(client):
    entity = await client.get_entity(CHANNEL)
    anchor = await client.get_messages(entity, ids=MESSAGE_ID)
    if not anchor or not anchor.file:
        raise RuntimeError(f"Message {MESSAGE_ID} does not contain a downloadable file.")

    if anchor.grouped_id:
        nearby = await client.get_messages(
            entity,
            limit=40,
            min_id=max(0, MESSAGE_ID - 20),
            max_id=MESSAGE_ID + 20,
        )
        messages = [
            m for m in nearby
            if m and m.grouped_id == anchor.grouped_id and m.file
        ]
        messages.sort(key=lambda m: m.id)
    else:
        messages = [anchor]

    if len(messages) != 2:
        raise RuntimeError(
            f"Expected exactly two files in the Telegram post album; found {len(messages)}. "
            "Stopped before uploading anything."
        )
    return messages


def name_jobs(messages):
    lite = [m for m in messages if "lite" in message_filename(m).lower()]
    standard = [m for m in messages if "lite" not in message_filename(m).lower()]
    if len(lite) == 1 and len(standard) == 1:
        return [("strategy game", standard[0]), ("strategy game lite", lite[0])]
    return [("strategy game", messages[0]), ("strategy game lite", messages[1])]


def make_zip(source, destination):
    destination.unlink(missing_ok=True)
    with pyzipper.AESZipFile(
        destination,
        mode="w",
        compression=pyzipper.ZIP_DEFLATED,
        compresslevel=1,
        encryption=pyzipper.WZ_AES,
    ) as archive:
        archive.setpassword(PASSWORD.encode("utf-8"))
        archive.setencryption(pyzipper.WZ_AES, nbits=256)
        archive.write(source, arcname=source.name)

    with pyzipper.AESZipFile(destination, mode="r") as archive:
        archive.setpassword(PASSWORD.encode("utf-8"))
        bad_file = archive.testzip()
        if bad_file is not None:
            raise RuntimeError(f"ZIP integrity test failed at entry: {bad_file}")

    if not destination.is_file() or destination.stat().st_size == 0:
        raise RuntimeError(f"ZIP creation failed: {destination.name}")


def upload(identifier, title, archive_path):
    log(f"Uploading {archive_path.name} to https://archive.org/details/{identifier}")
    responses = internetarchive.upload(
        identifier,
        [str(archive_path)],
        metadata={
            "mediatype": "data",
            "title": title,
            "description": "Password-protected ZIP archive.",
            "subject": ["archive", "zip"],
        },
        access_key=IA_ACCESS,
        secret_key=IA_SECRET,
        retries=8,
        retries_sleep=30,
        queue_derive=False,
        verify=True,
        verbose=True,
    )
    failures = [
        response for response in (responses or [])
        if getattr(response, "status_code", 500) >= 300
    ]
    if failures:
        raise RuntimeError(
            f"Internet Archive upload failed for {identifier}: "
            + ", ".join(str(x.status_code) for x in failures)
        )
    log(f"Upload request completed for {identifier}")


async def main():
    strategy_id = valid_identifier(os.environ["STRATEGY_IDENTIFIER"], "strategy_identifier")
    lite_id = valid_identifier(os.environ["LITE_IDENTIFIER"], "lite_identifier")
    if strategy_id == lite_id:
        raise RuntimeError("Internet Archive identifiers must be different.")

    WORK.mkdir(parents=True, exist_ok=True)
    client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)

    try:
        log(f"Connecting to Telegram: {CHANNEL}/{MESSAGE_ID}")
        await client.connect()
        if not await client.is_user_authorized():
            raise RuntimeError("Telegram session expired or invalid. Generate TG_SESSION again.")

        messages = await get_two_files(client)
        jobs = name_jobs(messages)

        for index, (base_name, message) in enumerate(jobs, start=1):
            original = message_filename(message)
            source = WORK / f"source_{index}_{original}"
            archive = WORK / f"{base_name}.zip"
            expected_size = int(message.file.size or 0)

            free = shutil.disk_usage(WORK).free
            required = expected_size * 2 + 512 * 1024 * 1024
            if expected_size and free < required:
                raise RuntimeError(
                    f"Insufficient runner disk space for {original}: "
                    f"need about {required / 1024**3:.2f} GiB; "
                    f"available {free / 1024**3:.2f} GiB."
                )

            log(f"[{index}/2] Downloading {original} ({expected_size / 1024**3:.2f} GiB)")
            result = await client.download_media(message, file=str(source))
            if not result or not source.is_file():
                raise RuntimeError(f"Download failed: {original}")
            if expected_size and source.stat().st_size != expected_size:
                raise RuntimeError(
                    f"Size mismatch for {original}: {source.stat().st_size} != {expected_size}"
                )

            log(f"[{index}/2] Creating {archive.name} with AES-256 ZIP encryption")
            make_zip(source, archive)

            identifier = strategy_id if index == 1 else lite_id
            title = "strategy game" if index == 1 else "strategy game lite"
            upload(identifier, title, archive)

            source.unlink(missing_ok=True)
            archive.unlink(missing_ok=True)
            log(f"[{index}/2] Temporary files deleted")

        log("Both ZIP files have been uploaded.")
    finally:
        await client.disconnect()
        shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print(f"::error::{exc}", file=sys.stderr, flush=True)
        raise
