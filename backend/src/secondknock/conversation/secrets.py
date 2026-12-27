"""Everything made from SECRET_KEY: the boxes for submitted courier keys and for the numbers of
Telegram and WhatsApp chats, and the hashes by which we know a phone or a chat again."""

import base64
import hashlib
import hmac
import re

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import SecretStr

# In front of every locked WhatsApp number. It says which messenger a box belongs to, and no more.
WHATSAPP_MARK = b"whatsapp:"


def _new_box(secret: bytes, use: bytes) -> Fernet:
    """A key of its own, so that a mistake in one use of SECRET_KEY does not open another."""
    derived = HKDF(SHA256(), length=32, salt=None, info=use).derive(secret)
    return Fernet(base64.urlsafe_b64encode(derived))


class WhatsAppKeys:
    """For chats in WhatsApp. There a chat is known by the customer's phone number, so the number
    is only ever stored as a locked box and as a hash that needs SECRET_KEY."""

    def __init__(self, secret: bytes) -> None:
        self._secret = secret
        self._box = _new_box(secret, b"whatsapp-chat")

    def lock_chat(self, chat_id: int) -> bytes:
        return WHATSAPP_MARK + self._box.encrypt(str(chat_id).encode())

    def unlock_chat(self, box: bytes) -> int | None:
        """None as in `Secrets.unlock`, and for a chat in Telegram."""
        if not box.startswith(WHATSAPP_MARK):
            return None
        try:
            return int(self._box.decrypt(box.removeprefix(WHATSAPP_MARK)))
        except InvalidToken:
            return None

    def chat_hash(self, chat_id: int) -> str:
        return hmac.new(self._secret, b"whatsapp:%d" % chat_id, hashlib.sha256).hexdigest()


class Secrets:
    def __init__(self, secret_key: SecretStr) -> None:
        self._secret = secret_key.get_secret_value().encode()
        self._box = _new_box(self._secret, b"submitted-tms-key")
        self._chat_box = _new_box(self._secret, b"telegram-chat")
        self.whatsapp = WhatsAppKeys(self._secret)

    def lock(self, api_key: SecretStr) -> bytes:
        return self._box.encrypt(api_key.get_secret_value().encode())

    def unlock(self, box: bytes) -> SecretStr | None:
        """None if SECRET_KEY has changed since, or if somebody changed the bytes."""
        try:
            return SecretStr(self._box.decrypt(box).decode())
        except InvalidToken:
            return None

    def lock_chat(self, chat_id: int) -> bytes:
        return self._chat_box.encrypt(str(chat_id).encode())

    def unlock_chat(self, box: bytes) -> int | None:
        """None as in `unlock`."""
        try:
            return int(self._chat_box.decrypt(box))
        except InvalidToken:
            return None

    def chat_hash(self, chat_id: int) -> str:
        return hmac.new(self._secret, b"telegram:%d" % chat_id, hashlib.sha256).hexdigest()

    def phone_hash(self, phone: str | None) -> str | None:
        """The same person gives the same hash, however the number is written."""
        digits = re.sub(r"\D", "", phone or "")[-10:]
        if len(digits) < 10:
            return None
        return hmac.new(self._secret, b"phone:" + digits.encode(), hashlib.sha256).hexdigest()
