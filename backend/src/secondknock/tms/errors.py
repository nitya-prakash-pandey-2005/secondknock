"""What can go wrong with a courier call.

Every message is a fixed sentence. Nothing from the request or the answer is put into an
error, so an error can be shown or logged without leaking a key, an address or a phone.

For a write, the type answers one question: may it have happened?

    TmsUnknownResult                   maybe. Read the shipment before telling anyone anything
    every other error in this file     no

That answer covers one call of `TmsClient.write`. If an earlier call with the same key ended
in TmsUnknownResult, was cancelled or died with the process, that earlier doubt remains, even
if this call is refused.
"""

from enum import StrEnum
from typing import Self


class RejectCode(StrEnum):
    BAD_ADDRESS = "BAD_ADDRESS"
    BAD_PINCODE = "BAD_PINCODE"
    NOT_SERVICEABLE = "NOT_SERVICEABLE"
    BAD_DATE = "BAD_DATE"
    SUNDAY = "SUNDAY"
    BAD_SLOT = "BAD_SLOT"
    BAD_MODE = "BAD_MODE"
    OPTED_OUT = "OPTED_OUT"
    OTHER = "OTHER"

    @classmethod
    def parse(cls, value: str) -> Self:
        """Unknown codes become OTHER: server text never enters an error or a log."""
        try:
            return cls(value)
        except ValueError:
            return cls("OTHER")


class TmsError(Exception):
    message = "the courier call failed"

    def __init__(self) -> None:
        super().__init__(self.message)


class TmsUnavailable(TmsError):
    """No usable answer in time. A write that ends like this did not happen."""

    message = "the courier did not answer; nothing was written"


class TmsUnauthorized(TmsError):
    message = "the courier refused the API key"


class TmsNotFound(TmsError):
    message = "the courier does not know this shipment"


class TmsRejected(TmsError):
    """The courier understood the request and said no. Sending it again will not help."""

    message = "the courier refused the request"

    def __init__(self, code: RejectCode) -> None:
        super().__init__()
        self.code = code

    def __repr__(self) -> str:
        return f"TmsRejected({self.code.value})"


class TmsUnknownResult(TmsError):
    """The write may or may not have happened. It is never right to call this "failed"."""

    message = "the courier may or may not have done this"


class TmsWrongShipment(TmsUnknownResult):
    """The answer was about another shipment, so this key was used before for that one.

    Unlike other unknown results, sending the same key again can never help.
    """

    message = "the courier answered about another shipment"
