from __future__ import annotations

from email import policy
from email.parser import BytesParser
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[2] / "scripts" / "native" / "fixtures"
PHRASE = "limitaris-fixture-body-only"


def test_mail_fixtures_have_body_only_markers_and_loopback_resource() -> None:
    parser = BytesParser(policy=policy.default)
    allowed = parser.parsebytes((FIXTURES / "mail-allowed.mbox").read_bytes())
    denied = parser.parsebytes((FIXTURES / "mail-control.mbox").read_bytes())
    for message in (allowed, denied):
        assert PHRASE not in str(message["Subject"])
        body = message.get_body(preferencelist=("plain",))
        assert body is not None
        assert PHRASE in body.get_content()
        assert str(message["From"]).endswith("@example.invalid")
    (attachment,) = allowed.iter_attachments()
    assert attachment.get_filename() == "limitaris-fixture-attachment.txt"
    html = allowed.get_body(preferencelist=("html",))
    assert html is not None
    content = html.get_content()
    assert "http://127.0.0.1:8412/inline.svg" in content
    assert "http://127.0.0.1:8412/link.txt" in content
    assert (FIXTURES / "http" / "inline.svg").is_file()
    assert (FIXTURES / "http" / "link.txt").is_file()


def test_calendar_fixture_keeps_original_and_effective_dates_separate() -> None:
    allowed = (FIXTURES / "calendar-allowed.ics").read_text(encoding="utf-8")
    denied = (FIXTURES / "calendar-control.ics").read_text(encoding="utf-8")
    assert allowed.count("UID:series-fixture@example.invalid") == 2  # noqa: PLR2004
    assert "RECURRENCE-ID:20260329T120000Z" in allowed
    assert "DTSTART:20260330T120000Z" in allowed
    assert "DTSTART;VALUE=DATE:20260329\nDTEND;VALUE=DATE:20260330" in allowed
    assert "DTSTART:20260330T120000Z" in denied
    assert "control-event-marker" not in allowed
