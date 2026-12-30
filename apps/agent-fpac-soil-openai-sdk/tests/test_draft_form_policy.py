"""Offline tests for the draft-form system policy."""

from agent_server import config


def _draft_form_policy() -> str:
    prompt = config.load_system_prompt().lower()
    return prompt.split("draft-form preparation behavior:", 1)[1].split(
        "site assessment interview behavior:", 1
    )[0]


def test_draft_form_requires_explicit_confirmation_and_discloses_attestation():
    policy = _draft_form_policy()

    assert "explicit confirmation" in policy
    assert "before asserting `inputs_confirmed`" in policy
    assert "the server records the assertion and does not verify its truth" in policy


def test_draft_form_policy_forbids_invented_template_mappings_and_values():
    policy = _draft_form_policy()

    assert "actual typed pdf template and its versioned mapping record" in policy
    assert "never invent or reconstruct template bytes, mappings, or values" in policy


def test_draft_form_policy_explains_missing_fields_and_preserves_form_boundary():
    policy = _draft_form_policy()

    assert "explain missing fields truthfully" in policy
    assert "never fill protected or signature fields" in policy
    assert "incomplete, watermarked review draft only" in policy
    assert "not an official or completed form ad-1006 or nrcs-cpa-106" in policy


def test_draft_form_policy_does_not_request_base64_or_fabricate_unavailable_ui_calls():
    policy = _draft_form_policy()

    assert "never ask the user to paste base64 into chat" in policy
    assert "if this chat path cannot supply the typed pdf bytes" in policy
    assert "explain that the ui flow is not yet available" in policy
    assert "do not attempt a fabricated draft-form call" in policy
