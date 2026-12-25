"""This repository becomes public. Nothing personal or secret may be tracked."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MOBILE = re.compile(r"(?<!\d)[6-9]\d{9}(?!\d)")
# Git and SHA-256 hashes can contain ten digits in a row by chance. So can the names of our sound
# files, which are the first 16 characters of one.
HASH = re.compile(r"\b(?:[0-9a-f]{40}|[0-9a-f]{64}|[0-9a-f]{16}(?=\.mp3\b))\b")
TEST_RANGE = range(9_000_000_000, 9_000_000_100)
PACK_FILES = {"ndr_events.jsonl", "sample_conversations.jsonl"}
SECRET_SUFFIXES = {".env", ".pem", ".key"}
SKIPPED_FILES = {"uv.lock", "package-lock.json"}


def files_git_would_publish() -> list[Path]:
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    listing = subprocess.run(command, cwd=ROOT, capture_output=True, check=True)
    return [ROOT / name for name in listing.stdout.decode().split("\0") if name]


def real_looking_mobiles(text: str) -> list[str]:
    return [m for m in MOBILE.findall(HASH.sub("", text)) if int(m) not in TEST_RANGE]


def is_private(path: Path) -> bool:
    return path.name in PACK_FILES or path.name == ".env" or path.suffix in SECRET_SUFFIXES


def test_the_detectors_work() -> None:
    outside_the_range = str(TEST_RANGE.stop)
    assert real_looking_mobiles(f"call {outside_the_range} now") == [outside_the_range]
    assert real_looking_mobiles("call 9000000001 now") == []
    inside_a_hash = f"ab{outside_the_range}".ljust(64, "c")
    assert real_looking_mobiles(f"sha256 {inside_a_hash}") == []
    assert real_looking_mobiles(inside_a_hash[:-1]) == [outside_the_range]
    sound_file = f"ab{outside_the_range}cdef"
    assert real_looking_mobiles(f"{sound_file}.mp3") == []
    assert real_looking_mobiles(sound_file) == [outside_the_range]
    assert real_looking_mobiles(f"{outside_the_range}.mp3") == [outside_the_range]
    assert is_private(Path("keys.env"))
    assert is_private(Path("ndr_events.jsonl"))
    assert not is_private(Path("README.md"))


def test_no_private_files_are_published() -> None:
    files = files_git_would_publish()
    assert files, "git listed no files, so this check would prove nothing"
    assert [f.name for f in files if is_private(f)] == []


def test_no_real_looking_mobile_numbers() -> None:
    found = {
        str(path.relative_to(ROOT)): numbers
        for path in files_git_would_publish()
        if path.is_file() and path.name not in SKIPPED_FILES
        if (numbers := real_looking_mobiles(path.read_text("utf-8", errors="ignore")))
    }
    assert found == {}
