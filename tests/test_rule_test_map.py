"""P31.4: every rule and guideline new or changed in rule set v2 names its synthetic tests.

``RULE_TESTS`` gives a positive and a negative test per id, and a boundary test where the rule
has an equality case. ``UNCHANGED`` pins the text of the bullets Faz 31 left alone: when one is
edited later (or a new id appears), the test fails until the id moves to ``RULE_TESTS``.
"""

from __future__ import annotations

import ast
import hashlib
import re
from functools import cache
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
RULES_DOC = TESTS.parent / "docs" / "elliott_rules.md"
# An optional lowercase suffix names a sub-rule (R-DEC-2a, P38).
DEFINITION_RE = re.compile(r"^-\s+\*\*([RG]-[A-Z]+-\d+[a-z]?)\*\*\s+\S")
DIGEST_LENGTH = 16

V = "test_rules_p31_validators"
C = "test_validator_complex"
S = "test_scoring_p31"
B = "test_ratio_boundaries"
DIA = "test_validator_diagonal"
IMP = "test_validator_impulse"
ZZ = "test_validator_zigzag"
TRI = "test_validator_triangle"
MERGE = "test_diagonal_merge_wxyxz"
ROLE = "test_possible_role"
UNV = "test_unverified_counts"

# id -> {"positive" | "negative" | "boundary": "module::function"}. One parametrized function
# may hold both sides of a rule.
RULE_TESTS: dict[str, dict[str, str]] = {
    "R-MEAS-2": {
        "positive": f"{V}::test_r_meas_2_an_interior_extreme_is_no_violation",
        "negative": f"{V}::test_r_meas_2_own_leg_check_reads_the_direct_end_pivots_only",
    },
    "R-IMP-1": {
        "positive": f"{IMP}::test_valid_bullish_and_bearish_impulse",
        "negative": f"{IMP}::test_r_imp_1_wave2_cannot_exceed_wave1_start",
        "boundary": f"{IMP}::test_r_imp_1_wave2_cannot_exceed_wave1_start",
    },
    "R-IMP-2": {
        "positive": f"{IMP}::test_valid_bullish_and_bearish_impulse",
        "negative": f"{IMP}::test_r_imp_2_wave3_cannot_be_shortest",
    },
    "R-IMP-3": {
        "positive": f"{IMP}::test_valid_bullish_and_bearish_impulse",
        "negative": f"{IMP}::test_r_imp_3_wave4_cannot_overlap_wave1_territory",
        "boundary": f"{B}::test_parser_exact_touch_of_wave_1_allows_impulse_and_diagonal",
    },
    "R-IMP-4": {
        "positive": f"{V}::test_r_imp_4_allowed_wave_2",
        "negative": f"{V}::test_r_imp_4_wave_2_is_no_triangle_or_triangle_ended_combo",
    },
    "R-DIA-1": {
        "positive": f"{DIA}::test_r_dia_1_overlap_allowed_and_wave3_not_shortest",
        "negative": f"{DIA}::test_r_dia_1_overlap_allowed_and_wave3_not_shortest",
    },
    "R-DIA-2": {
        "positive": f"{V}::test_r_dia_2_parallel_lines_are_no_violation",
        "negative": f"{MERGE}::test_single_diagonal_structure_kind",
    },
    "R-DIA-3": {
        "positive": f"{MERGE}::test_diagonal_internal_structure_535_or_333",
        "negative": f"{MERGE}::test_diagonal_mixed_internal_structure_is_rejected",
    },
    "R-DIA-4": {
        "positive": f"{V}::test_r_dia_4_allowed_waves_2_and_4",
        "negative": f"{V}::test_r_dia_4_forbidden_waves_2_and_4",
    },
    "R-DIA-5": {
        "positive": f"{V}::test_r_dia_5_waves_1_and_5_of_a_535_may_be_diagonal",
        "negative": f"{V}::test_r_dia_5_wave_3_of_a_535_is_an_impulse",
    },
    "R-DIA-6": {
        "positive": f"{DIA}::test_r_dia_6_wave2_cannot_exceed_wave1_start",
        "negative": f"{DIA}::test_r_dia_6_wave2_cannot_exceed_wave1_start",
    },
    "R-DIA-7": {
        "positive": f"{V}::test_r_dia_7_wave_4_must_enter_wave_1",
        "negative": f"{B}::test_validator_touch_carries_the_rule_id_only_above_wave_1",
        "boundary": f"{B}::test_parser_exact_touch_of_wave_1_allows_impulse_and_diagonal",
    },
    "R-DIA-8": {
        "positive": f"{ROLE}::test_r_dia_8_passed_end_after_an_opposite_pivot",
        "negative": f"{ROLE}::test_r_dia_8_without_an_opposite_pivot_the_end_is_provisional",
        "boundary": f"{ROLE}::test_r_dia_8_touching_the_end_does_not_pass_it",
    },
    "R-DIA-9": {
        "positive": f"{V}::test_r_dia_9_wave_3_passes_1_and_wave_4_holds_2",
        "negative": f"{V}::test_r_dia_9_wave_3_passes_1_and_wave_4_holds_2",
        "boundary": f"{V}::test_r_dia_9_wave_3_passes_1_and_wave_4_holds_2",
    },
    "R-ZZ-1": {
        "positive": f"{ZZ}::test_r_zz_1_valid_bullish_and_bearish_zigzag_and_bad_structures",
        "negative": f"{ZZ}::test_r_zz_1_valid_bullish_and_bearish_zigzag_and_bad_structures",
    },
    "R-ZZ-2": {
        "positive": f"{ZZ}::test_r_zz_2_wave_b_cannot_exceed_wave_a_start",
        "negative": f"{ZZ}::test_r_zz_2_wave_b_cannot_exceed_wave_a_start",
    },
    "R-ZZ-3": {
        "positive": f"{ZZ}::test_r_zz_3_wave_c_exceeds_a_or_truncated_only_with_verified_5_subwaves",
        "negative": f"{ZZ}::test_r_zz_3_wave_c_exceeds_a_or_truncated_only_with_verified_5_subwaves",
    },
    "R-FLT-1": {
        "positive": f"{V}::test_r_flt_1_allowed_a_and_b",
        "negative": f"{V}::test_r_flt_1_a_and_b_are_no_triangle",
    },
    "R-FLT-2": {
        "positive": f"{V}::test_r_flt_2_and_3_kind_is_named_by_b_over_a_alone",
        "negative": f"{B}::test_parser_finds_a_flat_from_the_exact_lower_limit_on",
        "boundary": f"{B}::test_flat_limits_are_exact_for_every_price_step",
    },
    "R-FLT-3": {
        "positive": f"{V}::test_r_flt_2_and_3_kind_is_named_by_b_over_a_alone",
        "negative": f"{V}::test_r_flt_3_claimed_kind_must_match_the_ratio",
        "boundary": f"{B}::test_flat_limits_are_exact_for_every_price_step",
    },
    "R-FLT-4": {
        "positive": f"{V}::test_r_flt_4_invalidation_is_the_more_extreme_of_a_start_and_b_end",
        "negative": f"{V}::test_r_flt_4_invalidation_is_the_more_extreme_of_a_start_and_b_end",
    },
    "R-TRI-1": {
        "positive": f"{TRI}::test_r_tri_1_valid_converging_triangles_both_directions",
        "negative": f"{V}::test_r_tri_1_legs_are_no_combo_or_triangle",
    },
    "R-TRI-2": {
        "positive": f"{TRI}::test_r_tri_2_only_allowed_in_wave_4_b_or_x",
        "negative": "test_wxy_constraints::test_r_tri_2_root_triangle_requires_known_position",
        "boundary": "test_rules_p36_text::test_root_triangle_needs_the_explicit_permission",
    },
    "R-PIV-2": {  # P38: equal-wick variant limit (1024); P52: the candle taken above it
        "positive": "test_variant_limit::"
        "test_above_the_limit_the_candle_with_more_verified_legs_is_taken",
        "negative": "test_variant_limit::test_above_the_limit_the_first_candle_is_taken_when_equal",
        "boundary": "test_variant_limit::test_exactly_the_limit_is_not_truncated_one_more_choice_is",
    },
    "R-PIV-5": {  # P36: range analysis exception
        "positive": "test_rules_p36_text::test_range_scale_follows_the_selection_length",
        "negative": "test_rules_p36_text::test_range_scale_rejects_an_empty_selection",
        "boundary": "test_rules_p36_text::test_range_scale_follows_the_selection_length",
    },
    "R-WXY-1": {
        "positive": f"{C}::test_r_wxy_1_x_may_be_any_correction",
        "negative": f"{C}::test_r_wxy_1_first_x_of_a_triple_is_no_triangle",
    },
    "R-WXY-2": {
        "positive": f"{C}::test_valid_sequences_and_their_type",
        "negative": f"{C}::test_r_wxy_2_components_are_single_patterns",
    },
    "R-WXY-3": {
        "positive": f"{C}::test_r_wxy_3_w_y_and_z_share_one_direction",
        "negative": f"{C}::test_r_wxy_3_w_y_and_z_share_one_direction",
    },
    "R-WXY-4": {
        "positive": f"{ROLE}::test_r_wxy_4_level_is_w_start_for_all_four_types",
        "negative": "test_wxy_constraints::test_r_mzz_2_parser_rejects_x_beyond_w_start",
    },
    "R-WXY-6": {
        "positive": f"{C}::test_r_wxy_6_xx_may_not_pass_the_end_of_x",
        "negative": f"{C}::test_r_wxy_6_xx_may_not_pass_the_end_of_x",
        "boundary": f"{C}::test_r_wxy_6_xx_may_not_pass_the_end_of_x",
    },
    "R-WXY-7": {
        "positive": f"{C}::test_r_wxy_7_at_most_one_triangle_among_direct_components",
        "negative": f"{C}::test_r_wxy_7_at_most_one_triangle_among_direct_components",
    },
    "R-MZZ-1": {
        "positive": f"{C}::test_valid_sequences_and_their_type",
        "negative": f"{C}::test_claimed_type_must_match_the_components",
    },
    "R-MZZ-2": {
        "positive": f"{C}::test_r_mzz_2_x_of_a_zigzag_type_stays_inside_w_start",
        "negative": f"{C}::test_r_mzz_2_x_of_a_zigzag_type_stays_inside_w_start",
        "boundary": f"{C}::test_r_mzz_2_x_of_a_zigzag_type_stays_inside_w_start",
    },
    "R-CMB-1": {
        "positive": f"{C}::test_valid_sequences_and_their_type",
        "negative": f"{C}::test_claimed_type_must_match_the_components",
    },
    "R-CMB-2": {
        "positive": f"{C}::test_valid_sequences_and_their_type",
        "negative": f"{C}::test_r_cmb_2_middle_y_is_no_triangle",
    },
    "R-CMB-3": {
        "positive": f"{C}::test_r_cmb_3_x_of_a_double_combo_stays_inside_w_start",
        "negative": f"{C}::test_r_cmb_3_x_and_xx_of_a_triple_combo_stay_inside_w_start",
        "boundary": f"{C}::test_r_cmb_3_x_of_a_double_combo_stays_inside_w_start",
    },
    "R-CMB-4": {
        "positive": f"{C}::test_r_cmb_4_positions_of_other_combos",
        "negative": f"{C}::test_r_cmb_4_positions_of_a_triangle_ended_combo",
    },
    "R-DEC-1": {
        "positive": f"{S}::test_g_alt_1_classes_in_an_impulse",
        "negative": f"{S}::test_alternation_is_not_applied_outside_the_impulse",
    },
    "R-DEC-2a": {  # P38: unverified list (P37.1 search, P38.3 grouping and top 10)
        "positive": f"{UNV}::test_only_r_frc_3_candidates_with_unverified_legs_are_listed",
        "negative": f"{UNV}::test_a_leg_verified_as_the_other_kind_keeps_the_candidate_out",
        "boundary": f"{UNV}::test_list_keeps_the_best_per_ends_and_structure_then_ten",
    },
    "R-DEC-5": {
        "positive": f"{ROLE}::test_r_dia_8_without_an_opposite_pivot_the_end_is_provisional",
        "negative": f"{ROLE}::test_r_dia_8_passed_end_after_an_opposite_pivot",
        "boundary": f"{ROLE}::test_r_dia_8_touching_the_end_does_not_pass_it",
    },
    "G-ALT-1": {
        "positive": f"{S}::test_g_alt_1_classes_in_an_impulse",
        "negative": f"{S}::test_g_alt_1_same_class_is_no_alternation",
    },
    "G-FIB-1": {
        "positive": "test_scoring_fibonacci::"
        "test_ideal_fibonacci_impulse_scores_higher_than_non_fibonacci_impulse",
        "negative": f"{S}::test_fibonacci_targets_are_not_applied_to_a_diagonal",
    },
    "G-FIB-2": {
        "positive": "test_scoring_fibonacci::"
        "test_ideal_fibonacci_impulse_scores_higher_than_non_fibonacci_impulse",
        "negative": f"{S}::test_fibonacci_targets_are_not_applied_to_a_diagonal",
    },
    "G-TIME-1": {
        "positive": "test_scoring_time_ratio::test_corrective_zigzag_time_symmetry_scores_high",
        "negative": "test_scoring_time_ratio::"
        "test_balanced_fibonacci_durations_score_higher_than_extreme_skew",
    },
    "G-DIA-2": {
        "positive": f"{S}::test_g_dia_2_expanding_needs_all_three_comparisons",
        "negative": f"{S}::test_g_dia_2_lowers_the_score_by_its_weight",
        "boundary": f"{S}::test_g_dia_2_expanding_needs_all_three_comparisons",
    },
    "G-FLT-1": {
        "positive": f"{S}::test_short_c_of_a_regular_flat_is_not_lowered",
        "negative": f"{S}::test_long_c_of_a_regular_flat_is_lowered",
    },
    "G-FLT-2": {
        "positive": f"{S}::test_expanded_flat_scores_b_and_c",
        "negative": f"{S}::test_b_over_1382_penalty_boundary",
        "boundary": f"{B}::test_1382_penalty_limit_is_exact_for_every_price_step",
    },
    "G-FLT-3": {
        "positive": f"{S}::test_triple_structure_outside_a_flat_is_not_penalized",
        "negative": f"{S}::test_triple_structure_in_a_flats_a_or_b",
    },
    "G-FLT-4": {  # P34
        "positive": f"{B}::test_shallow_b_limits_are_exact_for_every_price_step",
        "negative": f"{B}::test_shallow_b_limits_are_exact_for_every_price_step",
        "boundary": f"{B}::test_shallow_b_limits_are_exact_for_every_price_step",
    },
    "R-UC-5": {  # P47
        "positive": "test_wave_ends::"
        "test_the_b_wave_of_a_flat_fourth_may_pass_the_end_of_the_fifth",
        "negative": "test_wave_ends::test_a_short_fifth_wave_is_invalid",
        "boundary": "test_wave_ends::test_a_leg_in_order_has_no_breach",
    },
    "R-DEC-8": {  # P48
        "positive": "test_fallback_count::"
        "test_the_fallback_names_the_candle_and_the_price_of_the_real_extreme",
        "negative": "test_fallback_count::"
        "test_a_count_that_breaks_another_rule_too_is_no_fallback",
    },
    "G-HRM-1": {  # P47: information only
        "positive": "test_range_nine_harmony::"
        "test_equal_corrections_score_higher_than_uneven_ones",
        "negative": "test_range_nine_harmony::test_the_ratio_does_not_change_the_answer",
    },
}

# sha256 prefix of each bullet line whose text is the same as before Faz 31.
UNCHANGED: dict[str, str] = {
    "R-MEAS-1": "3fa836ff04a36449",
    "R-PIV-1": "076b5df4d946d304",
    "R-PIV-3": "45dc7d78337a1c6e",
    "R-PIV-4": "0e7f915ff78b5038",
    "R-PIV-6": "4e3f2695184d7107",
    "R-FRC-1": "5f2af1f126d7f527",
    "R-FRC-2": "76ebd92eb2433be6",
    "R-FRC-3": "ad930340f146621e",
    "R-FRC-4": "8551ba1f3be88bed",
    "R-FRC-5": "bca33933d9950e21",
    "R-DEC-2": "87d7ff0067f5aa42",
    "R-DEC-3": "4f0c4e2f9651ec3a",
    "R-DEC-4": "6b30bc60c68a7962",
    "R-DEC-6": "c0cbf95eda24aa68",
    "R-DEC-7": "b639ce8f77df4f83",
}

# Rules whose text names an equality or an exact limit.
NEEDS_BOUNDARY = frozenset(
    {
        "R-PIV-2", "R-DIA-7", "R-DIA-9", "R-FLT-2", "R-FLT-3", "R-WXY-6", "R-MZZ-2", "R-CMB-3",
        "G-FLT-2", "G-FLT-4", "R-DEC-2a", "R-UC-5",
    }
)


def _doc_bullets() -> dict[str, str]:
    bullets: dict[str, str] = {}
    for line in RULES_DOC.read_text(encoding="utf-8").splitlines():
        match = DEFINITION_RE.match(line.strip())
        if match:
            digest = hashlib.sha256(line.strip().encode("utf-8")).hexdigest()
            bullets[match.group(1)] = digest[:DIGEST_LENGTH]
    return bullets


@cache
def _functions(module: str) -> frozenset[str]:
    tree = ast.parse((TESTS / f"{module}.py").read_text(encoding="utf-8"))
    return frozenset(n.name for n in tree.body if isinstance(n, ast.FunctionDef))


def test_every_doc_id_is_mapped_or_pinned_as_unchanged() -> None:
    """A missing, removed or newly edited id fails here."""
    bullets = _doc_bullets()
    assert set(RULE_TESTS) & set(UNCHANGED) == set()
    assert set(RULE_TESTS) | set(UNCHANGED) == set(bullets)
    edited = sorted(rid for rid, digest in UNCHANGED.items() if bullets[rid] != digest)
    assert edited == [], "text changed: give the id a positive and a negative test"


@pytest.mark.parametrize("rule_id", sorted(RULE_TESTS))
def test_mapped_tests_exist(rule_id: str) -> None:
    entry = RULE_TESTS[rule_id]
    assert {"positive", "negative"} <= set(entry) <= {"positive", "negative", "boundary"}
    if rule_id in NEEDS_BOUNDARY:
        assert "boundary" in entry
    for reference in entry.values():
        module, function = reference.split("::")
        assert function in _functions(module), reference
