"""The way from the web chat into Telegram: a link that opens our bot, good for one use.

What happens there is the worker's business. See channels/telegram.py.
"""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from secondknock.api.calls import looks_like_an_id
from secondknock.api.chat import Conversations, Limits, from_our_page, json_only, show, take
from secondknock.api.errors import ApiError
from secondknock.channels import telegram_links as links
from secondknock.channels.telegram_bot import Bot, NoAnswer, NotReached, Refused
from secondknock.db.models import Conversation

router = APIRouter(
    prefix="/api/chat/{conversation_id}/telegram",
    dependencies=[Depends(from_our_page), Depends(json_only), Depends(looks_like_an_id)],
)


class TelegramDoor(BaseModel):
    """Whoever opens this address first goes on with the conversation in Telegram."""

    url: str


@router.post("")
async def open_telegram(
    conversation_id: str, request: Request, engine: Conversations, limits: Limits
) -> TelegramDoor:
    take(limits.messages, request, engine)
    bot: Bot | None = request.app.state.bot
    if bot is None:
        raise ApiError(404, "no_telegram", "Telegram is not switched on here.")
    # Raises if there is no such conversation, or if it is not one of the web chat.
    if (await show(request, conversation_id)).ended:
        raise ApiError(409, "conversation_ended", "This conversation has ended.")
    try:
        name = await bot.name()
    except (Refused, NotReached, NoAnswer):
        raise ApiError(
            503, "telegram_unavailable", "Telegram does not answer. Please try again."
        ) from None
    async with request.app.state.sessions.begin() as session:
        row = await session.get_one(Conversation, conversation_id)
        code = await links.new_code(session, row, engine.couriers.times.clock.now())
    return TelegramDoor(url=f"https://t.me/{name}?start={code}")
