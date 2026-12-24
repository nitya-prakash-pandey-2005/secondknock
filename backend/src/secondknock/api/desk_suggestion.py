"""An approved sentence that a person can start from after taking over.

It never holds anything about the customer, so every reader may see it.
"""

from secondknock.contracts import Language, Lifecycle, TemplateRef
from secondknock.db.models import Conversation, Holder, Shipment
from secondknock.decisions.state import HandoverReason
from secondknock.replies.render import render

# A reason that is missing here needs a look at the courier's record first. No ready sentence
# would be true for all of those cases.
_SENTENCES = {
    HandoverReason.ASKED_FOR_HUMAN: "ask_problem",
    HandoverReason.NOT_UNDERSTOOD: "ask_problem",
    HandoverReason.NO_REPLY: "reminder",
    HandoverReason.FIX_SAVED_NO_SLOT: "reminder_slot",
    HandoverReason.PINCODE_FAILURES: "ask_address",
    HandoverReason.TOO_MANY_CHANGES: "ask_day_slot",
}


def suggested_reply(row: Conversation, shipment: Shipment) -> str | None:
    needs_a_person = row.lifecycle == Lifecycle.HANDED_OVER or row.holder == Holder.HUMAN
    stopped = row.lifecycle == Lifecycle.OPTED_OUT or shipment.opted_out
    if not needs_a_person or stopped or row.handover_reason not in _SENTENCES:
        return None
    key = _SENTENCES[HandoverReason(row.handover_reason)]
    return render(TemplateRef(key), Language(row.language))
