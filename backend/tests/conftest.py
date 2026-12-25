"""The keys of whoever runs the tests change nothing that a test sees, and no test spends them."""

import os

for name in ("LLM_PROVIDER", "SARVAM_API_KEY", "GROQ_API_KEY"):
    os.environ.pop(name, None)
