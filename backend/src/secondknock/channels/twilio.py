"""What we need of Twilio, for WhatsApp: its signature, and sending one message.

    https://www.twilio.com/docs/usage/webhooks/webhooks-security
    https://www.twilio.com/docs/whatsapp/sandbox, both read 27 Dec 2026

No error from here carries the customer's number, the text or the key on.
"""

import asyncio
import base64
import hashlib
import hmac
import re
from collections.abc import Iterable

import httpx
from pydantic import SecretStr

from secondknock.channels.telegram_bot import (
    CONNECT_SECONDS,
    SEND_SECONDS,
    NoAnswer,
    NotReached,
    Refused,
)
from secondknock.config import Settings

URL = "https://api.twilio.com/2010-04-01/Accounts"
WEBHOOK_PATH = "/api/webhooks/whatsapp"
# Twilio refuses a longer one.
LONGEST_TEXT = 1600
_ACCOUNT = re.compile(r"AC[0-9a-fA-F]{32}")


class Twilio:
    def __init__(
        self, account: str, token: SecretStr, number: str, join_words: str, webhook: str
    ) -> None:
        self._account = account
        self._token = token.get_secret_value()
        self._webhook = webhook
        # Digits only, as in the address wa.me/<number>.
        self.number = number
        self.join = f"join {join_words}"

    def has_signed(self, fields: Iterable[tuple[str, str]], signature: str) -> bool:
        """Twilio signs the address that it calls and every field, in the order of their names.
        The address is our own setting: a header could say anything."""
        signed = self._webhook + "".join(name + value for name, value in sorted(set(fields)))
        # SHA-1 is Twilio's choice. As a part of HMAC it is still safe.
        ours = hmac.new(self._token.encode(), signed.encode(), hashlib.sha1).digest()
        return hmac.compare_digest(base64.b64encode(ours), signature.encode())

    async def send(self, client: httpx.AsyncClient, to: int, text: str) -> None:
        """Raises Refused, NotReached or NoAnswer, with the same meaning as for Telegram."""
        body = {
            "From": f"whatsapp:+{self.number}",
            "To": f"whatsapp:+{to}",
            "Body": text[:LONGEST_TEXT],
        }
        try:
            # httpx limits each step. This limits the whole call.
            async with asyncio.timeout(SEND_SECONDS + CONNECT_SECONDS):
                response = await client.post(
                    f"{URL}/{self._account}/Messages.json",
                    data=body,
                    auth=(self._account, self._token),
                    timeout=httpx.Timeout(SEND_SECONDS, connect=CONNECT_SECONDS),
                    follow_redirects=False,
                )
        except (TimeoutError, httpx.ReadTimeout):
            raise NoAnswer from None
        except httpx.HTTPError:
            raise NotReached from None
        if response.status_code >= 500:
            raise NotReached
        if not response.is_success:
            raise Refused(response.status_code)


def make_twilio(settings: Settings) -> Twilio | None:
    """None if a setting is missing or cannot be right. Then nobody is offered WhatsApp."""
    account = settings.twilio_account_sid.strip()
    token = settings.twilio_auth_token.get_secret_value().strip()
    number = re.sub(r"\D", "", settings.twilio_whatsapp_number)
    # Some copy the whole sentence.
    words = " ".join(settings.twilio_join_words.lower().split()).removeprefix("join ")
    site = settings.site_address.strip().rstrip("/")
    if not (_ACCOUNT.fullmatch(account) and token and len(number) >= 8 and words and site):
        return None
    if "://" not in site:
        site = f"https://{site}"
    return Twilio(account, SecretStr(token), number, words, site + WEBHOOK_PATH)
