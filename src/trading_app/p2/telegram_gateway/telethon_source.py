"""Telethon 1.44 user-client adapter. No send/join/download/read-receipt methods.

Updates are untrusted input. Only allowlisted channel fields enter our queue.
Telegram/Telethon update offsets cannot be committed atomically with our spool;
bounded history reconciliation helps recovery but cannot restore missed revisions.
"""

import asyncio
import logging
from datetime import UTC, datetime
from getpass import getpass, GetPassWarning
import warnings

from trading_app.p2.schemas import CaptureMode, MessageEventKind, MessageObservation
from trading_app.p2.telegram_gateway.recorder_source import HistoryPage, RetryableSourceError, SourceError


def private_prompt(label):
    # getpass normally falls back to echoed input; fail instead on unsafe terminals.
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        return getpass(label)


def normalize_message(message, chat, mode, received, kind=None):
    native_channel = getattr(getattr(message, "peer_id", None), "channel_id", None)
    if native_channel is None or -(1000000000000 + native_channel) != chat:
        raise SourceError("P2_MESSAGE_CHANNEL_MISMATCH")
    edited = getattr(message, "edit_date", None)
    media = getattr(message, "media", None)
    media_kind = type(media).__name__ if media else None
    # Do not retain protected/self-destructing content or attempt OCR/downloads.
    restricted = bool(getattr(message, "noforwards", False)
                      or getattr(message, "ttl_period", None)
                      or getattr(media, "ttl_seconds", None))
    if restricted:
        kind = MessageEventKind.REDACT
    body = getattr(message, "message", None) if not restricted else None
    is_caption = media_kind not in (None, "MessageMediaWebPage", "MessageMediaEmpty")
    reply = getattr(message, "reply_to", None)
    reply_peer = getattr(reply, "reply_to_peer_id", None)
    reply_channel = getattr(reply_peer, "channel_id", None)
    reply_id = getattr(reply, "reply_to_msg_id", None)
    if reply_peer is not None and reply_channel is None:
        reply_id = None
    return MessageObservation(
        transport="telegram-mtproto", chat_id=chat, message_id=message.id,
        kind=kind or (MessageEventKind.EDIT if edited else MessageEventKind.NEW),
        capture_mode=mode, observed_at=received,
        published_at=getattr(message, "date", None), edited_at=edited,
        text=body if not is_caption else None, caption=body if is_caption else None,
        reply_to_message_id=reply_id, media_kind="PRIVACY_RESTRICTED" if restricted else media_kind,
        delivery_context="HISTORY_RETRIEVAL" if mode == CaptureMode.BACKFILL else "TIMELINESS_UNVERIFIED",
        adapter_version="telethon-1.44.0/p2-1",
        reply_to_chat_id=-(1000000000000 + reply_channel) if reply_channel else None,
        grouped_id=getattr(message, "grouped_id", None),
    )


class TelethonSource:
    def __init__(self, settings, session_path, *, client=None, types=None):
        self.settings = settings
        self.queue = asyncio.Queue(maxsize=1000)
        self.fatal = None
        self.entities = {}
        if client is None:
            try:
                from telethon import TelegramClient, types
            except ImportError:
                raise SourceError("P2_ADAPTER_MISSING: install the p2 extra") from None
            # Third-party RPC logs may contain user/entity details. Never propagate them.
            logger = logging.getLogger("p2.telegram.private")
            logger.handlers = [logging.NullHandler()]
            logger.propagate = False
            logger.setLevel(logging.CRITICAL + 1)
            client = TelegramClient(str(session_path), settings.api_id, settings.api_hash,
                                    sequential_updates=True, auto_reconnect=False,
                                    connection_retries=0, request_retries=0,
                                    flood_sleep_threshold=0, catch_up=False,
                                    base_logger=logger, device_model="trade_ai P2 local recorder")
            client.session.save_entities = False
        self.client, self.types = client, types
        self.live_since = None
        self.client.add_event_handler(self.on_update)

    async def _call(self, awaitable):
        try:
            return await asyncio.wait_for(awaitable, timeout=30)
        except (OSError, asyncio.TimeoutError):
            raise RetryableSourceError("DISCONNECTED", 1) from None
        except Exception as exc:
            name = type(exc).__name__
            if name in ("FloodWaitError", "FloodPremiumWaitError", "SlowModeWaitError"):
                raise RetryableSourceError("RATE_LIMITED", max(1, int(exc.seconds))) from None
            if name in ("ServerError", "RpcCallFailError", "TimedOutError"):
                raise RetryableSourceError("SERVER_UNAVAILABLE", 5) from None
            if name in ("AuthKeyUnregisteredError", "SessionRevokedError", "UserDeactivatedError"):
                raise SourceError("P2_LOGIN_REQUIRED") from None
            if name in ("ChannelPrivateError", "ChatAdminRequiredError", "UserBannedInChannelError"):
                raise SourceError("P2_ACCESS_LOST") from None
            raise SourceError("P2_SOURCE_REQUEST_FAILED") from None

    async def login(self):
        await self._call(self.client.connect())
        if await self._call(self.client.is_user_authorized()):
            return
        phone = private_prompt("Phone (local hidden input): ")
        try:
            await self._call(self.client.send_code_request(phone))
            code = private_prompt("Login code (local hidden input): ")
            try:
                await asyncio.wait_for(self.client.sign_in(phone=phone, code=code), timeout=30)
            except Exception as exc:
                if type(exc).__name__ != "SessionPasswordNeededError":
                    raise SourceError("P2_LOGIN_FAILED") from None
                password = private_prompt("Two-step password (local hidden input): ")
                try:
                    await self._call(self.client.sign_in(password=password))
                finally:
                    password = None
        finally:
            phone = code = None
        if not await self._call(self.client.is_user_authorized()):
            raise SourceError("P2_LOGIN_FAILED")

    async def channels(self, limit):
        await self._call(self.client.connect())
        if not await self._call(self.client.is_user_authorized()):
            raise SourceError("P2_LOGIN_REQUIRED")
        dialogs = await self._call(self.client.get_dialogs(limit=limit))
        return [(d.id, d.name) for d in dialogs if getattr(d.entity, "broadcast", False)]

    async def connect(self):
        self.live_since = None
        await self._call(self.client.connect())
        if not await self._call(self.client.is_user_authorized()):
            raise SourceError("P2_LOGIN_REQUIRED")
        # Resolve only exact joined broadcast IDs. No username lookup or joining.
        dialogs = await self._call(self.client.get_dialogs(limit=500))
        self.entities = {d.id: d.entity for d in dialogs
                         if d.id in self.settings.providers and getattr(d.entity, "broadcast", False)
                         and not getattr(d.entity, "left", False)}
        if set(self.entities) != set(self.settings.providers):
            raise SourceError("P2_CHANNEL_NOT_ACCESSIBLE_IN_BOUNDED_DIALOG_LIST")
        if any(getattr(entity, "noforwards", False) for entity in self.entities.values()):
            raise SourceError("P2_CHANNEL_PROTECTED")
        await self._call(self.client.catch_up())
        self.live_since = datetime.now(UTC)

    async def close(self):
        await self.client.disconnect()

    async def health(self):
        if self.fatal:
            raise SourceError(self.fatal)
        if not self.client.is_connected():
            raise RetryableSourceError()
        # Explicit round trip distinguishes a quiet channel from a dead transport.
        from telethon.tl.functions.updates import GetStateRequest
        await self._call(self.client(GetStateRequest()))
        for chat, entity in self.entities.items():
            current = await self._call(self.client.get_entity(entity))
            if getattr(current, "noforwards", False) or getattr(current, "left", False):
                raise SourceError("P2_ACCESS_OR_PROTECTION_CHANGED")

    async def history(self, chat, before, limit):
        if chat not in self.entities or not 1 <= limit <= 100 or before < 0:
            raise SourceError("P2_HISTORY_REQUEST_REJECTED")
        messages = await self._call(self.client.get_messages(
            self.entities[chat], limit=limit, offset_id=before))
        received = datetime.now(UTC)
        # Service messages still advance pagination, even though we retain no body.
        next_before = min((m.id for m in messages), default=before)
        if messages and (next_before <= 0 or (before and next_before >= before)):
            raise SourceError("P2_HISTORY_CURSOR_INVALID")
        return HistoryPage(tuple(normalize_message(m, chat, CaptureMode.BACKFILL, received)
                                 for m in messages if isinstance(m, self.types.Message)),
                           next_before, not messages)

    async def verify(self, chat, ids):
        if chat not in self.entities or not 1 <= len(ids) <= 100:
            raise SourceError("P2_VERIFY_REQUEST_REJECTED")
        messages = await self._call(self.client.get_messages(self.entities[chat], ids=ids))
        received = datetime.now(UTC)
        available = [m for m in messages if isinstance(m, self.types.Message)]
        found = {m.id for m in available}
        # Exact retained IDs were queried. Unavailable is NOT proof of deletion.
        return (tuple(normalize_message(m, chat, CaptureMode.BACKFILL, received) for m in available),
                [message_id for message_id in ids if message_id not in found])

    async def on_update(self, update):
        received = datetime.now(UTC)
        try:
            types = self.types
            if isinstance(update, (types.UpdateNewChannelMessage, types.UpdateEditChannelMessage)):
                message = update.message
                if not isinstance(message, types.Message):
                    return
                peer = message.peer_id
                if not isinstance(peer, types.PeerChannel):
                    return
                chat = -(1000000000000 + peer.channel_id)
                if chat not in self.settings.providers:
                    return
                kind = (MessageEventKind.EDIT if isinstance(update, types.UpdateEditChannelMessage)
                        else MessageEventKind.NEW)
                source_at = (getattr(message, 'edit_date', None) if kind == MessageEventKind.EDIT else None) or message.date
                # catch_up can dispatch through the same handler after reconnect.
                # Receipt NOW is not proof the signal was posted while connected.
                mode = (CaptureMode.LIVE if self.live_since is not None and
                        source_at.astimezone(UTC) >= self.live_since else CaptureMode.BACKFILL)
                event = normalize_message(message, chat, mode, received, kind)
                self.queue.put_nowait(event)
            elif isinstance(update, types.UpdateDeleteChannelMessages):
                chat = -(1000000000000 + update.channel_id)
                if chat not in self.settings.providers:
                    return
                for message_id in update.messages:
                    self.queue.put_nowait(MessageObservation(
                        transport="telegram-mtproto", chat_id=chat, message_id=message_id,
                        kind=MessageEventKind.DELETE, capture_mode=CaptureMode.LIVE,
                        observed_at=received, adapter_version="telethon-1.44.0/p2-1"))
            # Chat-less deletion IDs are ambiguous: never apply to arbitrary channels.
        except asyncio.QueueFull:
            self.fatal = "P2_QUEUE_OVERFLOW_RECOVERY_REQUIRED"
        except Exception:
            self.fatal = "P2_UPDATE_INVALID"

    async def poll(self, timeout):
        if self.fatal:
            raise SourceError(self.fatal)
        try:
            event = await asyncio.wait_for(self.queue.get(), timeout)
        except asyncio.TimeoutError:
            return ()
        batch = [event]
        while not self.queue.empty() and len(batch) < 100:
            batch.append(self.queue.get_nowait())
        return tuple(batch)
