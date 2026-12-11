from pathlib import Path

from scripts.native_probe import mail_report, probe_allowed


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
