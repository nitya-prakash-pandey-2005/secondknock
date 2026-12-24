"""The two endpoints that the client's own tests call. Their shapes come from the brief.

There is no login, because the brief fixes the requests. A valid courier key opens a
conversation, and only somebody who knows its random ID can write in it.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, SecretStr

from secondknock.api.errors import ApiError
from secondknock.conversation.engine import ConversationEnded, Engine
from secondknock.conversation.store import UnknownConversation
from secondknock.db.models import Channel, NdrSource
from secondknock.tms.errors import TmsError, TmsNotFound, TmsUnauthorized

router = APIRouter(prefix="/api/eval/conversations")


# Fields that we do not know are ignored: a test tool may add its own.
class StartRequest(BaseModel):
    awb: str
    # Secret, so that no error and no log can show it.
    tms_api_key: SecretStr


class MessageRequest(BaseModel):
    text: str


class Text(BaseModel):
    text: str


class Messages(BaseModel):
    messages: list[Text]


class Started(Messages):
    conversation_id: str


def _engine(request: Request) -> Engine:
    engine: Engine = request.app.state.conversations
    return engine


def _seconds(request: Request) -> float:
    seconds: float = request.app.state.settings.eval_deadline_seconds
    return seconds


Conversations = Annotated[Engine, Depends(_engine)]
Seconds = Annotated[float, Depends(_seconds)]


@router.post("")
async def start(body: StartRequest, engine: Conversations, seconds: Seconds) -> Started:
    couriers = engine.couriers
    end = couriers.times.timer() + seconds
    try:
        visitor = await couriers.visitor(body.tms_api_key.get_secret_value().strip())
        event = await visitor.client.get_ndr(body.awb.strip(), deadline=end)
        started = await engine.start(
            await couriers.admit(visitor),
            event,
            channel=Channel.EVALUATION,
            source=NdrSource.EVALUATION,
            seconds=end - couriers.times.timer(),
        )
    except TmsUnauthorized:
        raise ApiError(401, "bad_tms_key", "The courier does not accept this key.") from None
    except TmsNotFound:
        raise ApiError(
            404, "unknown_shipment", "The courier has no failed delivery with this number."
        ) from None
    except TmsError:
        raise ApiError(
            503,
            "courier_unavailable",
            "The courier does not answer. Please try again.",
            headers={"Retry-After": "10"},
        ) from None
    return Started(conversation_id=started.conversation_id, messages=_texts(started.messages))


@router.post("/{conversation_id}/messages")
async def receive(
    conversation_id: str, body: MessageRequest, engine: Conversations, seconds: Seconds
) -> Messages:
    try:
        replies = await engine.receive(
            conversation_id, body.text, channel=Channel.EVALUATION, seconds=seconds
        )
    except UnknownConversation:
        raise ApiError(404, "unknown_conversation", "There is no such conversation.") from None
    except ConversationEnded:
        raise ApiError(
            409, "conversation_ended", "A newer conversation has replaced this one."
        ) from None
    return Messages(messages=_texts(replies))


def _texts(messages: tuple[str, ...]) -> list[Text]:
    return [Text(text=message) for message in messages]
