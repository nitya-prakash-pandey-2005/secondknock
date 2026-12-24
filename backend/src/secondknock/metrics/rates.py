"""The prices behind "cost per rescue". They are assumptions, so they stand here in one place.

    cost per rescue = (LLM + messages + voice + hosting) / rescues booked

The LLM part is what each request really cost, from our own records. So is the voice part: the
published price of the speech service for the seconds that it heard (voice/recogniser.py). Our own
sentences are audio files made once, and the call rings in the browser. A real phone line would
cost extra for each minute.
"""

from decimal import Decimal

# What WhatsApp charges in India for a utility message, before tax (research/01-market.md). The
# web chat costs nothing, so this is what the same conversation would cost on WhatsApp.
MESSAGE_INR = Decimal("0.115")

# ASSUMED, not measured: a small server for about 1,500 rupees a month. One tenant carries all
# of it. Replace it with the real bill.
HOSTING_INR_PER_DAY = Decimal("50")
