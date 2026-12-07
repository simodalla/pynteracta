# SPDX-License-Identifier: Apache-2.0
"""Politica delle scritture a gruppi e contatore del tetto del server MCP (spec 15)."""

from __future__ import annotations

import subprocess
import sys

import pytest

from pynteracta.exceptions import ConfigurationError
from pynteracta.mcp_server.writes import (
    DEFAULT_MAX_WRITES,
    LOCAL_KEY,
    WriteBudget,
    WriteGroup,
    WritePolicy,
    parse_communities,
    parse_groups,
)

_IDLE = 3600.0


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# --- politica ------------------------------------------------------------------------------


# criterio: 15-C04
def test_groups_from_commas_and_repetitions() -> None:
    groups = parse_groups(["tasks,comments", " posts ", "comments", "workflow,"])
    assert groups == frozenset(WriteGroup)


# criterio: 15-C04
def test_no_groups_is_empty() -> None:
    assert parse_groups([]) == frozenset()
    assert parse_groups(["", " , "]) == frozenset()


# criterio: 15-C04
def test_unknown_group_names_the_option() -> None:
    with pytest.raises(ConfigurationError, match="--enable-writes") as info:
        parse_groups(["tasks,admin"])
    assert "admin" in str(info.value)


# criterio: 15-C04
def test_unknown_group_names_the_given_source() -> None:
    with pytest.raises(ConfigurationError, match="PYNTERACTA_MCP_ENABLE_WRITES"):
        parse_groups(["nope"], option="PYNTERACTA_MCP_ENABLE_WRITES")


# criterio: 15-C04
def test_communities_from_commas_repetitions_and_integers() -> None:
    assert parse_communities(["12,34", "34", " 56 ", 78]) == frozenset({12, 34, 56, 78})
    assert parse_communities([]) == frozenset()


# criterio: 15-C04
@pytest.mark.parametrize("value", ["abc", "1.5", "12,x", "-3", "0", True])
def test_non_integer_community_names_the_option(value: str | bool) -> None:
    with pytest.raises(ConfigurationError, match="--write-communities"):
        parse_communities([value])


# criterio: 15-C04
@pytest.mark.parametrize("value", [0, -1, "0", "abc", "2.5", True, 2.5])
def test_max_writes_below_one_or_not_integer(value: object) -> None:
    with pytest.raises(ConfigurationError, match="--max-writes"):
        WritePolicy.from_values(max_writes=value)


# criterio: 15-C04
def test_max_writes_as_text_is_accepted() -> None:
    assert WritePolicy.from_values(max_writes="5").max_writes == 5  # noqa: PLR2004


# criterio: 15-C05
@pytest.mark.parametrize("group", ["comments", "posts", "workflow"])
def test_groups_beyond_tasks_need_the_allowlist(group: str) -> None:
    with pytest.raises(ConfigurationError, match="--write-communities") as info:
        WritePolicy.from_values(groups=[group])
    assert group in str(info.value)


# criterio: 15-C05
def test_tasks_alone_need_no_allowlist() -> None:
    policy = WritePolicy.from_values(groups=["tasks"])
    assert policy.groups == frozenset({WriteGroup.TASKS})
    assert policy.communities == frozenset()


# criterio: 15-C05
def test_direct_construction_is_checked_too() -> None:
    with pytest.raises(ConfigurationError, match="--write-communities"):
        WritePolicy(groups=frozenset({WriteGroup.POSTS}))
    with pytest.raises(ConfigurationError, match="--max-writes"):
        WritePolicy(max_writes=0)


# criterio: 15-C04
def test_defaults_and_fixed_order() -> None:
    default = WritePolicy()
    assert default.groups == frozenset()
    assert default.max_writes == DEFAULT_MAX_WRITES == 20  # noqa: PLR2004
    assert default.dry_run is False
    assert default.ordered_groups == ()
    policy = WritePolicy.from_values(
        groups=["workflow,tasks", "posts", "comments"], communities=["12"], dry_run=True
    )
    assert policy.ordered_groups == (
        WriteGroup.TASKS,
        WriteGroup.COMMENTS,
        WriteGroup.POSTS,
        WriteGroup.WORKFLOW,
    )
    assert policy.dry_run is True
    assert policy.enabled(WriteGroup.POSTS)
    assert not WritePolicy().enabled(WriteGroup.TASKS)


# criterio: 15-C04
# criterio: 18-C03
def test_every_group_counts_in_the_cap() -> None:
    """ADR 0008: il tetto vale per tutti i gruppi, task compresi."""
    assert not WritePolicy.from_values().budgeted
    assert WritePolicy.from_values(groups=["tasks"]).budgeted
    assert WritePolicy.from_values(groups=["comments"], communities=["1"]).budgeted


def test_only_tasks_do_not_need_the_allowlist() -> None:
    assert WriteGroup.TASKS.needs_allowlist is False
    assert all(group.needs_allowlist for group in WriteGroup if group is not WriteGroup.TASKS)


# criterio: 15-C04
def test_policy_is_immutable() -> None:
    policy = WritePolicy()
    with pytest.raises(AttributeError):
        policy.dry_run = True  # type: ignore[misc]


# criterio: 15-C04
def test_module_does_not_import_fastmcp() -> None:
    code = "import sys, pynteracta.mcp_server.writes; print('fastmcp' in sys.modules)"
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "False"


# --- contatore del tetto ---------------------------------------------------------------------


# criterio: 15-C16
def test_local_budget_never_resets() -> None:
    clock = _Clock()
    budget = WriteBudget(2, idle_timeout=None, clock=clock)
    assert budget.remaining(LOCAL_KEY) == 2  # noqa: PLR2004
    assert budget.consume(LOCAL_KEY)
    assert budget.consume(LOCAL_KEY)
    assert budget.remaining(LOCAL_KEY) == 0
    clock.advance(10 * _IDLE)
    assert not budget.consume(LOCAL_KEY)
    assert budget.remaining(LOCAL_KEY) == 0


# criterio: 15-C16
def test_new_budget_starts_full() -> None:
    first = WriteBudget(1)
    assert first.consume(LOCAL_KEY)
    assert WriteBudget(1).remaining(LOCAL_KEY) == 1


# criterio: 15-C16
def test_people_have_separate_counts() -> None:
    budget = WriteBudget(1, idle_timeout=_IDLE, clock=_Clock())
    assert budget.consume("sub-a")
    assert not budget.consume("sub-a")
    assert budget.remaining("sub-b") == 1
    assert budget.consume("sub-b")


# criterio: 15-C16
def test_activity_before_the_idle_timeout_does_not_reset() -> None:
    clock = _Clock()
    budget = WriteBudget(1, idle_timeout=_IDLE, clock=clock)
    assert budget.consume("sub-a")
    clock.advance(_IDLE - 1)
    budget.touch("sub-a")
    clock.advance(_IDLE - 1)
    budget.touch("sub-a")
    clock.advance(_IDLE - 1)
    assert not budget.consume("sub-a")
    assert budget.remaining("sub-a") == 0


# criterio: 15-C16
def test_reset_after_the_idle_timeout() -> None:
    clock = _Clock()
    budget = WriteBudget(1, idle_timeout=_IDLE, clock=clock)
    assert budget.consume("sub-a")
    clock.advance(_IDLE + 1)
    assert budget.remaining("sub-a") == 1
    assert budget.consume("sub-a")


# criterio: 15-C16
def test_refused_consume_is_still_activity() -> None:
    clock = _Clock()
    budget = WriteBudget(1, idle_timeout=_IDLE, clock=clock)
    assert budget.consume("sub-a")
    clock.advance(_IDLE - 1)
    assert not budget.consume("sub-a")
    clock.advance(_IDLE - 1)
    assert not budget.consume("sub-a")


# criterio: 15-C16
def test_touch_of_an_unknown_key_keeps_the_budget_full() -> None:
    clock = _Clock()
    budget = WriteBudget(1, idle_timeout=_IDLE, clock=clock)
    budget.touch("sub-a")
    assert budget.remaining("sub-a") == 1


# criterio: 15-C16
def test_expired_entries_are_purged() -> None:
    clock = _Clock()
    budget = WriteBudget(3, idle_timeout=_IDLE, clock=clock)
    for key in ("sub-a", "sub-b", "sub-c"):
        budget.consume(key)
    clock.advance(_IDLE + 1)
    budget.touch("sub-d")
    assert len(budget) == 0


# criterio: 15-C16
@pytest.mark.parametrize("value", [0, -1])
def test_budget_needs_a_positive_cap(value: int) -> None:
    with pytest.raises(ValueError, match="max_writes"):
        WriteBudget(value)


# criterio: 15-C04
@pytest.mark.parametrize("value", ["²", "١٢", "\uff11\uff12"])
def test_non_ascii_digits_are_rejected(value: str) -> None:
    with pytest.raises(ConfigurationError, match="--write-communities"):
        parse_communities([value])
    with pytest.raises(ConfigurationError, match="--max-writes"):
        WritePolicy.from_values(max_writes=value)
