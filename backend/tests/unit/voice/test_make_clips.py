"""The audio files of the approved sentences: made once, and never for an old sentence."""

import base64
import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from secondknock.contracts import Language
from secondknock.replies import speech
from secondknock.replies.speech import every_part
from secondknock.voice import make_clips
from secondknock.voice.make_clips import FOLDER, Clip, ClipError, main, make, price, wanted

KEY = "test-speech-key"
SOUND = b"ID3 a sound"


def voice(sound: bytes = SOUND) -> httpx.Response:
    audios = [base64.b64encode(sound).decode()]
    return httpx.Response(200, json={"request_id": "r-1", "audios": audios})


class FakeBulbul:
    """Answers in the shape of the documentation of POST /text-to-speech."""

    def __init__(self, *first: httpx.Response | Exception) -> None:
        self.first = list(first)
        self.bodies: list[dict[str, object]] = []

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._handle))

    def _handle(self, request: httpx.Request) -> httpx.Response:
        assert (request.method, str(request.url)) == ("POST", make_clips.URL)
        assert request.headers["api-subscription-key"] == KEY
        self.bodies.append(json.loads(request.content))
        answer = self.first.pop(0) if self.first else voice()
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "clips.json").write_text("[]")
    return tmp_path


@pytest.fixture
def few(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    """Only these sentences, so that a test does not write hundreds of files."""

    def choose(*texts: str) -> None:
        monkeypatch.setattr(
            make_clips, "every_part", lambda language: texts if language is Language.EN else ()
        )

    choose("Goodbye!", "Friday")
    return choose


def run(folder: Path, server: FakeBulbul) -> list[float]:
    waits: list[float] = []
    make(folder, KEY, server.client(), say=lambda _: None, wait=waits.append)
    return waits


def entries(folder: Path) -> list[Clip]:
    return [Clip(**entry) for entry in json.loads((folder / "clips.json").read_text("utf-8"))]


@pytest.mark.usefixtures("few")
def test_each_sentence_is_made_once(folder: Path) -> None:
    server = FakeBulbul()
    run(folder, server)
    run(folder, server)
    assert [body["text"] for body in server.bodies] == ["Goodbye!", "Friday"]
    assert server.bodies[0] == {
        "text": "Goodbye!",
        "language_code": "en-IN",
        "model": "bulbul:v3",
        "speaker": "priya",
        "output_audio_codec": "mp3",
        "speech_sample_rate": 24_000,
        "enable_preprocessing": True,
    }
    assert entries(folder) == wanted()
    assert {(folder / clip.file).read_bytes() for clip in entries(folder)} == {SOUND}


def test_a_number_that_the_voice_cannot_say_is_sent_as_a_word(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    said = {Language.HI: ("1", "2", "3"), Language.TA: ("1",)}
    monkeypatch.setattr(make_clips, "every_part", lambda language: said.get(language, ()))
    server = FakeBulbul()
    run(folder, server)
    assert [body["text"] for body in server.bodies] == ["एक", "2", "तीन", "1"]
    # The page looks for the number, so that is what the list says.
    assert [clip.text for clip in entries(folder)] == ["1", "2", "3", "1"]


def test_a_changed_sentence_is_made_again_and_its_old_file_goes(
    folder: Path, few: Callable[..., None]
) -> None:
    run(folder, FakeBulbul())
    old = wanted()[0].file
    few("Thank you, goodbye!", "Friday")
    server = FakeBulbul()
    run(folder, server)
    assert [body["text"] for body in server.bodies] == ["Thank you, goodbye!"]
    assert entries(folder) == wanted()
    assert not (folder / old).exists()


@pytest.mark.usefixtures("few")
def test_what_is_made_stays_when_the_service_stops(folder: Path) -> None:
    server = FakeBulbul(voice(), httpx.Response(402))
    with pytest.raises(ClipError, match="status 402"):
        run(folder, server)
    assert [clip.text for clip in entries(folder)] == ["Goodbye!"]
    again = FakeBulbul()
    run(folder, again)
    assert [body["text"] for body in again.bodies] == ["Friday"]


@pytest.mark.usefixtures("few")
def test_a_busy_service_is_asked_again_a_few_times(folder: Path) -> None:
    server = FakeBulbul(httpx.Response(429), httpx.ConnectError("down"), httpx.Response(500))
    assert run(folder, server) == [15, 15, 15]
    assert len(server.bodies) == 5
    busy = FakeBulbul(*[httpx.Response(429)] * 9)
    (folder / "clips.json").write_text("[]")
    with pytest.raises(ClipError, match="status 429"):
        run(folder, busy)
    assert len(busy.bodies) == 4


@pytest.mark.usefixtures("few")
@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json={"audios": []}),
        httpx.Response(200, json={"audios": ["%%%"]}),
        voice(b"RIFF is not what we asked for"),
        voice(b""),
    ],
)
def test_an_answer_that_is_no_sound_is_not_kept(folder: Path, answer: httpx.Response) -> None:
    with pytest.raises(ClipError):
        run(folder, FakeBulbul(answer))
    assert entries(folder) == []
    assert list(folder.glob("*.mp3")) == []


def test_without_a_yes_it_only_tells_the_price(
    folder: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    assert main(["--folder", str(folder)]) == 0
    told = capsys.readouterr().out
    assert f"{len(wanted())} files are missing" in told
    assert f"Rs {price(wanted())}" in told
    assert main(["--yes", "--folder", str(folder)]) == 1
    assert "SARVAM_API_KEY" in capsys.readouterr().err


# --- the files in the repository ----------------------------------------------------------


def test_no_file_in_the_repository_says_an_old_sentence() -> None:
    """If this fails, a sentence has changed. Run make_clips again."""
    clips = entries(FOLDER)
    for name in {clip.language for clip in clips}:
        texts = {clip.text for clip in clips if clip.language == name}
        assert texts == set(every_part(Language(name)))
    assert {clip.file for clip in clips} == {file.name for file in FOLDER.glob("*.mp3")}


def test_only_languages_with_a_voice_are_made() -> None:
    assert make_clips.VOICES == (Language.EN, Language.HI, Language.TA)
    assert {speech.voice_of(language) for language in Language} == set(make_clips.VOICES)
