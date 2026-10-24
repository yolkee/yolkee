"""Asked who it is, Yolkee is the user's personal agent; the AI underneath is a setting, never its identity."""
from yolkee.identity import WHO_RULE, Identity


def test_identity_says_personal_agent(tmp_path):
    block = Identity(tmp_path).prompt_block()
    assert "personal agent" in block and "Don't name the AI model" in block


def test_rule_never_claims_to_be_a_person():
    assert "Never say you're a person" in WHO_RULE
