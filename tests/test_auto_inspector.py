import pytest

from src.auto_inspector import (
    InspectionResult,
    InspectionScores,
    calculate_overall_score,
    make_decision,
)


def make_result(**overrides):
    data = {
        "age_appearance": "18-19",
        "age_confidence": 0.9,
        "scores": {
            "age_fit": 9,
            "facial_harmony": 9,
            "expression": 9,
            "distinctiveness": 8,
            "outfit": 10,
            "photorealism": 9,
            "anatomy": 9,
        },
        "hard_fail_flags": [],
        "strengths": ["少年感自然", "服装符合设定"],
        "issues": [],
        "summary": "整体符合二师兄定妆标准。",
    }
    data.update(overrides)
    return InspectionResult.model_validate(data)


def test_weighted_score_is_calculated_locally():
    scores = InspectionScores(
        age_fit=10,
        facial_harmony=10,
        expression=10,
        distinctiveness=10,
        outfit=10,
        photorealism=10,
        anatomy=10,
    )
    assert calculate_overall_score(scores) == 100


def test_good_candidate_passes_first_filter_but_still_requires_human_review():
    decision = make_decision(make_result(), threshold=78)
    assert decision.passed_auto_filter is True
    assert decision.manual_review_required is True


def test_clear_over_22_appearance_is_rejected():
    result = make_result(age_appearance="23+", age_confidence=0.95)
    decision = make_decision(result, threshold=50)
    assert decision.passed_auto_filter is False
    assert "older_appearance" in decision.rejection_reasons


def test_20_to_22_appearance_is_not_an_age_only_hard_fail():
    result = make_result(age_appearance="20-22", age_confidence=0.95)
    decision = make_decision(result, threshold=78)
    assert decision.passed_auto_filter is True


def test_over_22_appearance_is_rejected_even_when_confidence_field_is_low():
    # 模型输出 23+ 就代表其已选择“明确超过 22 岁”，决策层直接一票否决。
    result = make_result(age_appearance="23+", age_confidence=0.4)
    decision = make_decision(result, threshold=50)
    assert decision.passed_auto_filter is False
    assert "older_appearance" in decision.rejection_reasons


def test_uncertain_age_is_not_automatically_rejected():
    result = make_result(age_appearance="uncertain", age_confidence=0.35)
    decision = make_decision(result, threshold=78)
    assert decision.passed_auto_filter is True
    assert decision.manual_review_required is True


@pytest.mark.parametrize(
    "flag",
    [
        "villain_expression",
        "upturned_brows",
        "squinting_eyes",
        "smirking_expression",
        "v_shaped_face",
        "square_face",
        "heavy_freckles",
        "plastic_skin",
        "ornate_cloud_embroidery",
        "ornate_embroidery",
        "sheer_fabric",
        "non_photorealistic_render",
        "hair_obscures_eyes",
    ],
)
def test_character_specific_red_lines_are_hard_fails(flag):
    result = make_result(hard_fail_flags=[flag])
    decision = make_decision(result, threshold=50)
    assert decision.passed_auto_filter is False
    assert flag in decision.rejection_reasons


def test_low_score_is_rejected():
    result = make_result(scores={
        "age_fit": 5,
        "facial_harmony": 5,
        "expression": 5,
        "distinctiveness": 5,
        "outfit": 5,
        "photorealism": 5,
        "anatomy": 5,
    })
    decision = make_decision(result, threshold=78)
    assert decision.passed_auto_filter is False
    assert "overall_score_below_threshold" in decision.rejection_reasons
