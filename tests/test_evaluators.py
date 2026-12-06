"""Regression tests for StringEvaluator.must_include (issue #276).

A single-word reference must match a whole token of the prediction, not a
substring of a larger token: "16" must not pass on "160", "9.99" must not
pass on "$19.99", and "Yes" must not pass on "Yesterday". Multi-token
references (including currency forms such as "$346.00", which word_tokenize
splits) keep the substring behaviour.
"""
import json
import sys
import types


def _import_string_evaluator():
    try:
        from evaluation_harness.evaluators import StringEvaluator

        return StringEvaluator
    except ImportError:
        pass
    # Light environment: stub the browser-only modules so the evaluator
    # module imports. StringEvaluator itself runs unmodified.
    pw = types.ModuleType("playwright")
    pws = types.ModuleType("playwright.sync_api")
    pws.CDPSession = object
    pws.Page = object
    sys.modules.setdefault("playwright", pw)
    sys.modules.setdefault("playwright.sync_api", pws)
    bea = types.ModuleType("browser_env.actions")
    beu = types.ModuleType("browser_env.utils")
    bea.Action = dict
    beu.StateInfo = dict
    sys.modules.setdefault("browser_env.actions", bea)
    sys.modules.setdefault("browser_env.utils", beu)
    hf = types.ModuleType("evaluation_harness.helper_functions")
    hf.PseudoPage = object
    for name in (
        "gitlab_get_project_memeber_role",
        "llm_fuzzy_match",
        "llm_ua_match",
        "reddit_get_post_url",
        "shopping_get_latest_order_url",
        "shopping_get_sku_latest_review_author",
        "shopping_get_sku_latest_review_rating",
    ):
        setattr(hf, name, lambda *a, **k: None)
    sys.modules.setdefault("evaluation_harness.helper_functions", hf)
    from evaluation_harness.evaluators import StringEvaluator

    return StringEvaluator


StringEvaluator = _import_string_evaluator()
must_include = StringEvaluator.must_include


def test_single_word_ref_does_not_match_inside_a_larger_token():
    assert must_include(ref="16", pred="160 items in stock", tokenize=True) == 0.0
    assert must_include(ref="9.99", pred="The total is $19.99", tokenize=True) == 0.0
    assert must_include(ref="Yes", pred="Yesterday it rained", tokenize=True) == 0.0
    assert must_include(ref="0", pred="10", tokenize=True) == 0.0


def test_single_word_ref_matches_a_whole_token():
    assert must_include(ref="16", pred="There are 16 items", tokenize=True) == 1.0
    assert must_include(ref="9.99", pred="It costs $9.99", tokenize=True) == 1.0
    assert must_include(ref="Yes", pred="Yes, it is in stock", tokenize=True) == 1.0


def test_multi_token_ref_keeps_substring_behaviour():
    assert (
        must_include(ref="$346.00", pred="The total is $346.00 today", tokenize=True)
        == 1.0
    )
    assert (
        must_include(ref="New York", pred="I live in New York City", tokenize=True)
        == 1.0
    )


def test_multi_value_must_include_applies_the_guard_per_value(tmp_path):
    config = {
        "intent": "how many items",
        "eval": {"reference_answers": {"must_include": ["16", "160"]}},
    }
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(config))
    evaluator = StringEvaluator()
    score = evaluator(
        trajectory=[{"answer": "160 items"}], config_file=str(config_file)
    )
    assert score == 0.0
