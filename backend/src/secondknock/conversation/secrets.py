"""Everything made from SECRET_KEY: the box for submitted courier keys, and hashes of phones."""

import base64
import hashlib
import hmac
import re

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import SecretStr


class Secrets:
    def __init__(self, secret_key: SecretStr) -> None:
        self._secret = secret_key.get_secret_value().encode()
        # A key of its own, so that a mistake in one use of SECRET_KEY does not open another.
        derived = HKDF(SHA256(), length=32, salt=None, info=b"submitted-tms-key").derive(
            self._secret
        )
        self._box = Fernet(base64.urlsafe_b64encode(derived))

    def lock(self, api_key: SecretStr) -> bytes:
        return self._box.encrypt(api_key.get_secret_value().encode())

    def unlock(self, box: bytes) -> SecretStr | None:
        """None if SECRET_KEY has changed since, or if somebody changed the bytes."""
        try:
            return SecretStr(self._box.decrypt(box).decode())
        except InvalidToken:
            return None

    def phone_hash(self, phone: str | None) -> str | None:
        """The same person gives the same hash, however the number is written."""
        digits = re.sub(r"\D", "", phone or "")[-10:]
        if len(digits) < 10:
            return None
        return hmac.new(self._secret, b"phone:" + digits.encode(), hashlib.sha256).hexdigest()
