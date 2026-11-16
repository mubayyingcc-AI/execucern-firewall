from execucern.dlp import DLPScanner


def test_custom_regex_finds_nested_secret_and_redacts_sample():
    scanner = DLPScanner(patterns=[r"(?i)corp-[a-z0-9]{8}"])
    findings = scanner.scan({"payload": {"items": ["safe", "corp-ab12cd34"]}})
    assert findings[0].path == "$.payload.items[1]"
    assert findings[0].reason == "custom_regex"
    assert "ab12cd34" not in findings[0].sample


def test_entropy_finds_high_entropy_token_and_ignores_normal_text():
    scanner = DLPScanner(patterns=[], entropy_threshold=3.5, min_entropy_length=16)
    findings = scanner.scan({"token": "a8F2kL9pQ4xR7mN3zT6vY1"})
    assert any(f.reason == "high_entropy" for f in findings)
    assert scanner.scan({"message": "this is an ordinary sentence with repetition"}) == []


def test_invalid_entropy_configuration_fails_fast():
    try:
        DLPScanner(entropy_threshold=0)
    except ValueError as exc:
        assert "entropy_threshold" in str(exc)
    else:
        raise AssertionError("invalid configuration should fail")
