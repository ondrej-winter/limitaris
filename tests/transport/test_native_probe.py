from pathlib import Path

from scripts.native_probe import calendar_report, mail_report, probe_allowed


def test_native_probe_requires_an_explicit_vm_attestation(tmp_path: Path) -> None:
    marker = tmp_path / "synthetic-only"
    assert not probe_allowed(marker)
    marker.write_text("wrong\n")
    assert not probe_allowed(marker)
    marker.write_text("limitaris-utm-synthetic-only\n")
    assert probe_allowed(marker)


def test_mail_probe_never_forwards_unknown_helper_output() -> None:
    assert mail_report("ok:2:1:0:1:1\n") == {
        "status": "ok",
        "examined": 2,
        "body_matches": 1,
        "unavailable": 0,
        "read_state_unchanged": True,
        "flag_state_unchanged": True,
    }
    assert mail_report("permission\n") == {"status": "permission"}
    assert mail_report("ok:2:1:secret-body:1:1") == {"status": "failed"}
    assert mail_report("ok:999:0:0:1:1") == {"status": "failed"}


def test_calendar_probe_redacts_and_validates_scoped_counts() -> None:
    assert calendar_report("status:write-only") == {"status": "write-only"}
    assert calendar_report("ok:3:1:1:2:0:1") == {
        "status": "ok",
        "examined": 3,
        "all_day": 1,
        "detached": 1,
        "original_occurrence_date": 2,
        "wrong_calendar": 0,
        "capped": True,
    }
    assert calendar_report("ok:1:2:0:0:0:0") == {"status": "failed"}
    assert calendar_report("status:calendar-identifier-marker") == {"status": "failed"}
