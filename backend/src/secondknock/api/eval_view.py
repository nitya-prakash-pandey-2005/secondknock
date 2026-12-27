"""A tester's own conversation from the test hooks, as the desk shows one to a guest.

It belongs to the tester's courier key, so no login leads to it. Whoever knows the random ID that
the hook returned may read that one conversation here, and can do nothing else. Any other
conversation gets the same answer as one that does not exist.
"""

import re
import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from secondknock.api.access import SignedIn
from secondknock.api.chat import Conversations, Limits, from_our_page, take
from secondknock.api.console import _detail, _not_found, _sessions
from secondknock.api.desk_models import Detail
from secondknock.db.models import (
    CONVERSATION_ID_PATTERN,
    Channel,
    Conversation,
    Role,
    Tenant,
    TenantKind,
)

# Nobody is signed in, and no user has this ID.
_NOBODY = uuid.UUID(int=0)

router = APIRouter(prefix="/api/eval/conversations", dependencies=[Depends(from_our_page)])


@router.get("/{conversation_id}")
async def read(
    conversation_id: str, request: Request, engine: Conversations, limits: Limits
) -> Detail:
    take(limits.reads, request, engine)
    if re.fullmatch(CONVERSATION_ID_PATTERN, conversation_id) is None:
        raise _not_found()
    # The secret ID takes the place of the session's tenant. The channel alone is not enough:
    # only the hooks make conversations for a tenant of this kind.
    query = (
        select(Conversation.tenant_id, Conversation.ref)
        .join(Tenant, Tenant.id == Conversation.tenant_id)
        .where(
            Conversation.id == conversation_id,
            Conversation.channel == Channel.EVALUATION,
            Tenant.kind == TenantKind.EVALUATION,
        )
    )
    async with _sessions(request)() as db:
        found = (await db.execute(query)).one_or_none()
    if found is None:
        raise _not_found()
    return await _detail(request, SignedIn(_NOBODY, found.tenant_id, Role.VIEWER, True), found.ref)
