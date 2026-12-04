"""Tests the combination of LT05 and LT09.

LT05: no long lines
LT09: single selects should be on SELECT line
"""

import pytest

import sqlfluff
from sqlfluff.core import FluffConfig


def test__rules__std_LT05_LT09_long_line_lint():
    """Verify a long line that causes a clash between LT05 and LT09 is not changed."""
    sql = (
        "SELECT\n1000000000000000000000000000000000000000000000000000000000000000000000"
        "000000000000000000000000000000\n"
    )
    result = sqlfluff.lint(sql)
    assert "LT05" in [r["code"] for r in result]
    assert "LT09" in [r["code"] for r in result]


def test__rules__std_LT05_LT09_long_line_fix():
    """Verify clash between LT05 & LT09 does not add multiple newlines (see #1424)."""
    sql = (
        "SELECT 10000000000000000000000000000000000000000000000000000000000000000000000"
        "00000000000000000000000000000\n"
    )
    result = sqlfluff.fix(sql)
    assert result == (
        "SELECT\n    100000000000000000000000000000000000000000000000000000000000000000"
        "0000000000000000000000000000000000\n"
    )


def test__rules__std_LT05_LT09_long_line_fix2():
    """Verify LT09 does not rejoin an overlong single select target."""
    sql = (
        "SELECT\n    100000000000000000000000000000000000000000000000000000000000000000"
        "0000000000000000000000000000000000\n"
    )
    result = sqlfluff.fix(sql)
    assert result == (
        "SELECT\n    100000000000000000000000000000000000000000000000000000000000000000"
        "0000000000000000000000000000000000\n"
    )


def test__rules__std_LT05_LT09_long_single_target_converges():
    """Verify LT09 does not undo LT05 for a long single select target."""
    sql = "SELECT a_really_long_column_name_that_goes_past_the_limit_okay AS alias_padding_x;\n"
    expected = (
        "SELECT\n"
        "    a_really_long_column_name_that_goes_past_the_limit_okay AS alias_padding_x;\n"
    )
    config = FluffConfig(overrides={"dialect": "postgres", "rules": "LT05,LT09"})

    result = sqlfluff.fix(sql, config=config)
    assert result == expected
    assert sqlfluff.fix(result, config=config) == expected


def test__rules__std_LT05_LT09_target_with_terminator_exceeds_max_line_length():
    """Verify LT09 accounts for trailing statement terminator when projecting line length."""
    # SELECT (7 chars) + 73 chars = 80 chars. Semicolon ; makes it 81 chars (> 80).
    col = "x" * 73
    sql = f"SELECT\n    {col};\n"
    config = FluffConfig(overrides={"dialect": "postgres", "rules": "LT05,LT09"})
    result = sqlfluff.fix(sql, config=config)
    assert result == sql
    assert sqlfluff.fix(result, config=config) == sql


def test__rules__std_LT05_LT09_distinct_modifier_exceeds_max_line_length():
    """Verify LT09 accounts for clause modifier when projecting line length."""
    # SELECT (7) + DISTINCT (9) + 65 chars = 81 chars (> 80).
    col = "x" * 65
    sql = f"SELECT\n    DISTINCT\n    {col};\n"
    config = FluffConfig(overrides={"dialect": "postgres", "rules": "LT05,LT09"})
    result = sqlfluff.fix(sql, config=config)
    assert result == sql
    assert sqlfluff.fix(result, config=config) == sql


@pytest.mark.parametrize(
    "exclude_rules,expected",
    [
        # LT09 puts each select target on its own line, whatever the length.
        (
            None,
            "select\n    long_column_name1,\n    long_column_name2,\n"
            "    long_column_name3,\n    long_column_name4\nfrom tbl\n",
        ),
        (
            "LT09",
            "select\n    long_column_name1, long_column_name2,\n"
            "    long_column_name3, long_column_name4\nfrom tbl\n",
        ),
    ],
)
def test__rules__std_LT05_LT09_list_wrapping_fill(exclude_rules, expected):
    """Verify how LT09 interacts with list_wrapping = fill for select targets."""
    sql = (
        "select long_column_name1, long_column_name2, long_column_name3, "
        "long_column_name4\nfrom tbl\n"
    )
    configs = {
        "core": {"dialect": "ansi", "max_line_length": 45},
        "indentation": {"list_wrapping": "fill"},
    }
    if exclude_rules:
        configs["core"]["exclude_rules"] = exclude_rules
    result = sqlfluff.fix(sql, config=FluffConfig(configs=configs))
    assert result == expected
    # A second fix changes nothing.
    assert sqlfluff.fix(result, config=FluffConfig(configs=configs)) == expected


@pytest.mark.parametrize(
    "sql,expected_desc",
    [
        (
            "{% macro m() %}SELECT column_name_1, column_name_2{% endmacro %} "
            "SELECT very_long_column_name_here\n",
            "Line is too long (98 > 80).",
        ),
        (
            "SELECT a FROM t\n"
            "{% if flag %}WHERE b_column_with_a_long_name = 1"
            "{% else %}WHERE c_column_with_a_long_name = 2{% endif %}\n",
            "Line is too long (104 > 80).",
        ),
        (
            "{% for x in [] %}SELECT very_long_column_name_1, "
            "very_long_column_name_2{% endfor %}\nSELECT 1\n",
            "Line is too long (84 > 80).",
        ),
        (
            "SELECT\n"
            " {%- if true %} a_column_with_a_very_long_name_for_testing_"
            "line_length_plus_padding {%- endif %}\n",
            "Line is too long (96 > 80).",
        ),
    ],
)
def test__rules__std_LT05_unrendered_jinja_source_lengths(sql, expected_desc):
    """Verify LT05 counts full source length across unrendered Jinja (#8603)."""
    config = FluffConfig(
        overrides={"dialect": "ansi", "rules": "LT05", "templater": "jinja"}
    )
    result = sqlfluff.lint(sql, config=config)
    assert [r["description"] for r in result] == [expected_desc]
