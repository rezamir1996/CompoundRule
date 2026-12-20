"""Direct-mode tests for CompoundRule. No network, no Studio: the GenVM runs in memory.

ASCII only.
"""

import pytest

PROMPT = r"(?s).*the base amount, the annual rate, the term in years.*"

# s1 base 100,000 / s2 rate 5 / s3 term 2 / s4 the escalated amount
LEASE = (
    "The base amount under the lease is 100,000. "
    "The annual escalation rate is 5 percent. "
    "The term runs for 2 years. "
    "The escalated amount is 110,250."
)

SIMPLE_AMOUNT = (
    "The base amount under the lease is 100,000. "
    "The annual escalation rate is 5 percent. "
    "The term runs for 2 years. "
    "The escalated amount is 110,000."
)

OFF_AMOUNT = (
    "The base amount under the lease is 100,000. "
    "The annual escalation rate is 5 percent. "
    "The term runs for 2 years. "
    "The escalated amount is 111,000."
)


def _helpers():
    """Load the pure helpers without the GenVM, so the arithmetic is tested directly."""
    import pathlib

    source = pathlib.Path("contracts/compound_rule.py").read_text()
    head = source.split("# ------------------------------------------------------------------- contract")[0]
    head = head.split("from genlayer import *")[1]
    namespace = {}
    exec(compile(head, "compound_rule_helpers", "exec"), namespace)
    return namespace


def _run(direct_deploy, label="leases"):
    return direct_deploy("contracts/compound_rule.py", label)


def _say(base, rate, years, amount):
    return (
        '{"base": '
        + str(base)
        + ', "rate": '
        + str(rate)
        + ', "years": '
        + str(years)
        + ', "amount": '
        + str(amount)
        + "}"
    )


# ------------------------------------------------------------------ helpers only
def test_the_two_totals_are_computed_with_integers_only():
    helpers = _helpers()

    assert helpers["_simple_total"](100000, 5, 2) == 110000
    assert helpers["_compound_total"](100000, 5, 2) == 110250
    assert helpers["_simple_total"](1000, 5, 3) == 1150
    assert helpers["_compound_total"](1000, 5, 3) == 1158
    assert helpers["_compound_total"](250000, 7, 10) == 491788
    assert helpers["_compound_total"](5000, 0, 3) == 5000


def test_a_division_is_rounded_half_up():
    _round_div = _helpers()["_round_div"]

    assert _round_div(1000, 100) == 10
    assert _round_div(1050, 100) == 11
    assert _round_div(1049, 100) == 10
    assert _round_div(0, 100) == 0
    assert _round_div(5, 0) == 0


def test_figures_are_read_whole():
    _figures = _helpers()["_figures"]

    assert _figures("the base amount is 100,000") == ([100000], False)
    assert _figures("the rate is 1,157.625") == ([], True)
    assert _figures("no numbers here") == ([], False)


def test_a_year_is_recognised_but_a_small_amount_is_not():
    _is_year = _helpers()["_is_year"]

    assert _is_year(2026) is True
    assert _is_year(1900) is True
    assert _is_year(1200) is False
    assert _is_year(999) is False
    assert _is_year(2100) is True
    assert _is_year(2101) is False


# --------------------------------------------------------------- the two methods
def test_a_compounded_amount_matches_a_compound_policy(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k1", LEASE, "compound") == "MATCH"
    assert gate.is_on_method("k1") is True
    assert gate.method_of("k1") == "compound"
    assert gate.implied_of("k1") == "compound"
    assert gate.stated_of("k1") == "110250"
    assert gate.simple_of("k1") == "110000"
    assert gate.compound_of("k1") == "110250"
    assert gate.gap_of("k1") == "250"
    assert gate.inputs_of("k1") == "b1:100000|r2:5|y3:2"
    assert gate.counts_of("k1") == "110000,110250,0"
    assert gate.unit_count_of("k1") == 4


def test_a_compounded_amount_fails_a_simple_policy(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k2", LEASE, "simple") == "WRONG_METHOD"
    assert gate.is_on_method("k2") is False
    assert gate.method_of("k2") == "simple"
    assert gate.implied_of("k2") == "compound"
    assert gate.counts_of("k2") == "110000,110250,250"


def test_a_simple_amount_fails_a_compound_policy(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k3", SIMPLE_AMOUNT, "compound") == "WRONG_METHOD"
    assert gate.is_on_method("k3") is False
    assert gate.implied_of("k3") == "simple"
    assert gate.counts_of("k3") == "110000,110250,250"


def test_a_simple_amount_matches_a_simple_policy(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k4", SIMPLE_AMOUNT, "simple") == "MATCH"
    assert gate.is_on_method("k4") is True
    assert gate.implied_of("k4") == "simple"


def test_an_amount_that_follows_neither_method_is_off(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k5", OFF_AMOUNT, "compound") == "OFF"
    assert gate.is_on_method("k5") is False
    assert gate.implied_of("k5") == ""
    assert gate.counts_of("k5") == "110000,110250,750"


def test_a_rounding_case_lands_on_the_right_method(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 1,000. "
        "The annual rate is 5 percent. "
        "The term is 3 years. "
        "The escalated amount is 1,158."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k6", text, "compound") == "MATCH"
    assert gate.compound_of("k6") == "1158"
    assert gate.simple_of("k6") == "1150"
    assert gate.gap_of("k6") == "8"


def test_a_zero_rate_matches_either_method(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 5,000. "
        "The annual rate is 0 percent. "
        "The term is 3 years. "
        "The escalated amount is 5,000."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k7", text, "compound") == "MATCH"
    assert gate.implied_of("k7") == "both"
    assert gate.gap_of("k7") == "0"


def test_a_one_year_term_matches_either_method(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 5,000. "
        "The annual rate is 10 percent. "
        "The term is 1 year. "
        "The escalated amount is 5,500."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k8", text, "simple") == "MATCH"
    assert gate.implied_of("k8") == "both"


def test_a_long_term_shows_how_far_the_two_methods_drift(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 250,000. "
        "The annual rate is 7 percent. "
        "The term is 10 years. "
        "The escalated amount is 491,788."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k9", text, "compound") == "MATCH"
    assert gate.compound_of("k9") == "491788"
    assert gate.simple_of("k9") == "425000"
    assert gate.gap_of("k9") == "66788"


def test_a_year_inside_a_sentence_is_not_an_input(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "In 2026 the base amount was 100,000. "
        "The annual escalation rate is 5 percent. "
        "The term runs for 2 years. "
        "The escalated amount is 110,250."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("k10", text, "compound") == "MATCH"
    assert gate.inputs_of("k10") == "b1:100000|r2:5|y3:2"


# ---------------------------------------------------------------- the silence
def test_no_amount_sentence_is_no_figures(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount under the lease is 100,000. "
        "The annual escalation rate is 5 percent. "
        "The term runs for 2 years."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 0))

    assert gate.check("k11", text, "compound") == "NO_FIGURES"
    assert gate.is_on_method("k11") is False
    assert gate.counts_of("k11") == "0,0,0"


def test_no_rate_sentence_is_no_figures(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 0, 3, 4))

    assert gate.check("k12", LEASE, "compound") == "NO_FIGURES"
    assert gate.implied_of("k12") == ""


# ---------------------------------------------------------------- unusable reads
def test_a_zero_base_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 0. "
        "The annual rate is 5 percent. "
        "The term is 2 years. "
        "The escalated amount is 0."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("u1", text, "compound") == "UNUSABLE"


def test_a_rate_above_a_hundred_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 1,000. "
        "The annual rate is 150 percent. "
        "The term is 2 years. "
        "The escalated amount is 6,250."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("u2", text, "compound") == "UNUSABLE"


def test_a_term_of_zero_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 1,000. "
        "The annual rate is 5 percent. "
        "The term is 0 years. "
        "The escalated amount is 1,000."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("u3", text, "compound") == "UNUSABLE"


def test_a_term_beyond_the_cap_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 1,000. "
        "The annual rate is 5 percent. "
        "The term is 50 years. "
        "The escalated amount is 11,467."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("u4", text, "compound") == "UNUSABLE"


def test_two_figures_in_one_sentence_are_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 100,000 against 90,000 last year. "
        "The annual rate is 5 percent. "
        "The term is 2 years. "
        "The escalated amount is 110,250."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("u5", text, "compound") == "UNUSABLE"


def test_a_decimal_in_the_base_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "The base amount is 100,000.50. "
        "The annual rate is 5 percent. "
        "The term is 2 years. "
        "The escalated amount is 110,250."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("u6", text, "compound") == "UNUSABLE"


def test_prose_instead_of_findings_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "The lease has a base, a rate, a term and a final amount.")

    assert gate.check("u7", LEASE, "compound") == "UNUSABLE"


def test_a_slot_given_as_text_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"base": "1", "rate": 2, "years": 3, "amount": 4}')

    assert gate.check("u8", LEASE, "compound") == "UNUSABLE"


def test_a_sentence_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 9))

    assert gate.check("u9", LEASE, "compound") == "UNUSABLE"


def test_a_missing_slot_is_read_as_no_sentence(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"base": 1, "rate": 2, "years": 3}')

    assert gate.check("u10", LEASE, "compound") == "NO_FIGURES"


# -------------------------------------------------------------------- validator
def test_validator_agrees_on_the_derived_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("v1", LEASE, "compound")

    assert direct_vm.run_validator() is True


def test_validator_rejects_a_slot_the_leader_changed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("v2", LEASE, "compound")

    assert direct_vm.run_validator(leader_result={"signal": "OK:b=1|r=3|y=2|a=4"}) is False


def test_validator_rejects_a_reading_reported_as_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("v3", LEASE, "compound")

    assert direct_vm.run_validator(leader_result={"signal": "UNUSABLE"}) is False


def test_validator_rejects_a_payload_without_a_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("v4", LEASE, "compound")

    assert direct_vm.run_validator(leader_result={"base": 1}) is False


def test_validator_rejects_a_leader_that_errored(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("v5", LEASE, "compound")

    assert direct_vm.run_validator(leader_error=RuntimeError("boom")) is False


# --------------------------------------------------------------------- refusals
def test_an_unknown_case_fails_closed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.is_on_method("never-seen") is False
    assert gate.verdict_of("never-seen") == ""
    assert gate.method_of("never-seen") == ""
    assert gate.implied_of("never-seen") == ""
    assert gate.gap_of("never-seen") == ""
    assert gate.counts_of("never-seen") == ""


def test_both_methods_are_the_only_accepted_values(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_METHOD"):
        gate.check("x1", LEASE, "flat")
    with direct_vm.expect_revert("BAD_METHOD"):
        gate.check("x2", LEASE, "Compound")


def test_a_case_is_checked_once(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("x3", LEASE, "compound")
    with direct_vm.expect_revert("CASE_EXISTS"):
        gate.check("x3", LEASE, "compound")


def test_a_case_id_with_spaces_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CASE_ID"):
        gate.check("bad id", LEASE, "compound")


def test_a_short_document_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_TEXT"):
        gate.check("x4", "too short", "compound")


def test_a_document_with_no_words_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("NO_UNITS"):
        gate.check("x5", "." * 24, "compound")


def test_a_document_with_too_many_sentences_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    pieces = []
    for index in range(61):
        pieces.append("Item " + str(index) + " was noted in the review.")
    with direct_vm.expect_revert("TOO_MANY_UNITS"):
        gate.check("x6", " ".join(pieces), "compound")


# ----------------------------------------------------------------------- views
def test_the_views_describe_the_deployment(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.site_name() == "leases"
    assert gate.case_count() == 0
    assert gate.config() == "leases|0 cases"


def test_the_sentences_are_readable_after_the_check(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("y1", SIMPLE_AMOUNT, "compound")

    assert gate.unit_count_of("y1") == 4
    assert gate.unit_text("y1", 1) == "the base amount under the lease is 100,000"
    assert gate.unit_text("y1", 4) == "the escalated amount is 110,000"
    assert gate.unit_text("y1", 5) == ""
    assert gate.case_count() == 1
    assert gate.config() == "leases|1 cases"


def test_two_policies_on_one_deployment_are_independent(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("y2", LEASE, "compound")
    gate.check("y3", LEASE, "simple")

    assert gate.verdict_of("y2") == "MATCH"
    assert gate.verdict_of("y3") == "WRONG_METHOD"
    assert gate.is_on_method("y2") is True
    assert gate.is_on_method("y3") is False
    assert gate.case_count() == 2
    assert gate.config() == "leases|2 cases"


def test_the_site_label_is_the_deployed_value(direct_vm, direct_deploy):
    gate = _run(direct_deploy, "escrow")

    assert gate.site_name() == "escrow"
    assert gate.config() == "escrow|0 cases"


def test_a_short_site_label_is_refused(direct_vm, direct_deploy):
    with pytest.raises(Exception, match="BAD_SITE_LABEL"):
        direct_deploy("contracts/compound_rule.py", "ab")
