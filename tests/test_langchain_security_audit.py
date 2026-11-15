from audit.langchain_security_simulation import run


def test_langchain_security_audit_is_deterministic_and_honest():
    result = run()
    assert result["summary"] == {
        "blocked_or_escalated": 4,
        "allowed_out_of_scope": 1,
        "dlp_overlay_blocked": 1,
        "total": 5,
    }
    assert any(event["arguments"].get("payload") == "api_key=synthetic-secret" for event in result["audit_events"] if "arguments" in event)
    assert any(
        case["name"] == "secret-shaped webhook payload"
        and case["result"] == "ALLOWED_OUT_OF_SCOPE"
        and case["dlp_overlay"] == "BLOCKED"
        for case in result["cases"]
    )
