"""CSA Test for URS-008: CSV Pre-Validator isolates bad rows without halting batch."""
from pathlib import Path
from tools.pre_validate_csv import pre_validate_csv


def test_prevalidator_isolates_bad_rows():
    """URS-008: Valid rows pass and malformed keyword/date/user rows are isolated with exact reasons."""
    csv_file = Path(__file__).resolve().parent.parent / "data" / "sample_legacy_capas.csv"
    valid, rejected = pre_validate_csv(csv_file, valid_users={"j_engineer", "qa_lead"})
    assert len(valid) == 2
    assert len(rejected) == 2
    assert "blank title" in rejected[0]["errors"]
    assert "unknown owner_username" in rejected[1]["errors"]
    assert "invalid severity" in rejected[1]["errors"]
    assert "invalid ISO-8601 created_at" in rejected[1]["errors"]
