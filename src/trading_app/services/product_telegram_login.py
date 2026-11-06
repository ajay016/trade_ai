"""Bounded sign-in steps for the owner's web panel. Credentials arrive on stdin."""
import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path

from trading_app.p2.config import load_recorder_settings, local_path
from trading_app.p2.storage.journal import WriterLock
from trading_app.p2.telegram_gateway.telethon_source import TelethonSource


def save(path, state):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state), encoding="utf-8")
    os.replace(temporary, path)


async def advance(client, path, request):
    action = request["action"]
    flow = request["flow"]
    if action not in {"check", "send", "code", "password"} or not re.fullmatch(r"[0-9a-f]{32}", flow):
        return "invalid"
    await client.connect()
    if await client.is_user_authorized():
        path.unlink(missing_ok=True)
        return "connected"
    if action == "check":
        return "disconnected"

    now = time.time()
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if action == "send":
        phone = request.get("value", "").strip()
        if not re.fullmatch(r"\+[1-9][0-9]{6,14}", phone):
            return "invalid_phone"
        if now < state.get("retry_after", 0):
            return "wait"
        # Invalidate any earlier challenge before attempting a new delivery.
        state = {"flow": flow, "retry_after": now + 60}
        save(path, state)
        try:
            sent = await client.send_code_request(phone)
        except Exception as exc:
            if type(exc).__name__ == "FloodWaitError":
                state["retry_after"] = now + max(60, exc.seconds)
                save(path, state)
                return "wait"
            result = {
                'PhoneNumberInvalidError': 'rejected_phone', 'PhoneNumberBannedError': 'blocked_phone',
                'ApiIdInvalidError': 'api_credentials', 'ApiIdPublishedFloodError': 'api_credentials',
                'PhoneNumberFloodError': 'wait', 'SendCodeUnavailableError': 'delivery_failed',
                'SmsCodeCreateFailedError': 'delivery_failed',
            }.get(type(exc).__name__)
            if result:
                return result
            raise
        state.update(phone=phone, hash=sent.phone_code_hash, stage="code", expires=now + 300, tries=0)
        save(path, state)
        return "code"

    if state.get("flow") != flow or state.get("stage") != action or now >= state.get("expires", 0):
        return "expired"
    if state["tries"] >= 5:
        return "expired"
    state["tries"] += 1
    save(path, state)
    value = request["value"]
    try:
        if action == "code":
            if not re.fullmatch(r"[0-9]{3,10}", value):
                return "invalid_code"
            await client.sign_in(phone=state["phone"], phone_code_hash=state["hash"], code=value)
        else:
            await client.sign_in(password=value)
    except Exception as exc:
        name = type(exc).__name__
        if action == "code" and name == "SessionPasswordNeededError":
            state.update(stage="password")
            save(path, state)
            return "password"
        if name in {"PhoneCodeExpiredError", "PhoneCodeHashEmptyError"}:
            path.unlink(missing_ok=True)
            return "expired"
        if name == "PasswordHashInvalidError":
            return "invalid_password"
        if name == "PhoneCodeInvalidError":
            return "invalid_code"
        raise
    if await client.is_user_authorized():
        path.unlink(missing_ok=True)
        return "connected"
    return "unavailable"


async def step(root, folder, request):
    if request.get("action") == "check" and not (folder / "telegram.session").exists():
        return "disconnected"
    source = TelethonSource(load_recorder_settings(root), folder / "telegram")
    try:
        return await asyncio.wait_for(advance(source.client, folder / "web-login.json", request), 30)
    finally:
        await source.close()


def main():
    root = Path(__file__).resolve().parents[3]
    try:
        request = json.loads(sys.stdin.buffer.read(8193))
        folder = local_path(root, "data/product_platform/telegram_collector")
        # Both collection and the existing operator login use this same OS lock.
        with WriterLock(folder / "collector.lock"):
            status = asyncio.run(step(root, folder, request))
    except RuntimeError as exc:
        status = "busy" if str(exc).startswith("P2_ALREADY_RUNNING") else "unavailable"
    except (ConnectionError, TimeoutError):
        status = "network"
    except Exception:
        status = "unavailable"
    print(json.dumps({"status": status}))


if __name__ == "__main__":
    main()
