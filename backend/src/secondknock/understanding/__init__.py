"""Understanding customer messages: plain rules first, and an LLM only for what they cannot read.

Only `llm.py` calls a network. `pipeline.py` decides when, and masks the message first.
"""
