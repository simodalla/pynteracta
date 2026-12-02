# SPDX-License-Identifier: Apache-2.0
"""Scritture accese a gruppi su stdio: argomenti, registrazione, contesto (spec 15)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fastmcp import Client, FastMCP
from mcp_helpers import SA_PROFILE, call, text_of, write_config

from pynteracta import mcp_server
from pynteracta.config import Profile
from pynteracta.exceptions import ConfigurationError
from pynteracta.mcp_server.errors import (
    WriteLimitReachedError,
    WriteNotAllowedError,
    WritePhase,
)
from pynteracta.mcp_server.server import ServerContext
from pynteracta.mcp_server.writes import LOCAL_KEY, WriteGroup, WritePolicy

_READ_TOOLS = {
    "get_current_identity",
    "list_communities",
    "get_community",
    "get_post_definition",
    "list_catalog_entries",
    "search_posts",
    "list_global_stream",
    "get_post",
    "list_post_comments",
    "list_post_attachments",
    "list_post_history",
    "get_task",
}
_TASK_TOOLS = {"create_task", "edit_task", "delete_task"}
_GROUP_TOOLS = ("create_task", "add_comment", "create_post", "execute_workflow_operation")
_SA = Profile(base_url="https://api.example.com", service_account_key="/tmp/k.json")


@asynccontextmanager
async def _client(tmp_path: Path, **kwargs: Any) -> AsyncIterator[Client[Any]]:
    server = mcp_server.build_server(
        SA_PROFILE, config_file=write_config(tmp_path, extra=kwargs.pop("extra", "")), **kwargs
    )
    async with Client(server) as client:
        yield client


async def _listing(tmp_path: Path, **kwargs: Any) -> dict[str, str | None]:
    async with _client(tmp_path, **kwargs) as client:
        return {tool.name: tool.description for tool in await client.list_tools()}


class TestRegistration:
    # criterio: 15-C01
    @pytest.mark.asyncio
    @respx.mock
    async def test_no_groups_only_reads(self, tmp_path: Path) -> None:
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        async with _client(tmp_path) as client:
            names = {tool.name for tool in await client.list_tools()}
            results = [await call(client, tool, {}) for tool in _GROUP_TOOLS]
        assert names == _READ_TOOLS
        for result in results:
            assert result.is_error is True
            assert "Unknown tool" in text_of(result)
        assert catch_all.call_count == 0

    # criterio: 15-C03
    @pytest.mark.asyncio
    async def test_task_flag_and_tasks_group_are_the_same(self, tmp_path: Path) -> None:
        flag = await _listing(tmp_path, enable_task_writes=True)
        group = await _listing(tmp_path, enable_writes=["tasks"])
        both = await _listing(tmp_path, enable_task_writes=True, enable_writes=["tasks"])
        assert flag == group == both
        assert set(flag) == _READ_TOOLS | _TASK_TOOLS

    # criterio: 15-C43
    @pytest.mark.asyncio
    async def test_groups_beyond_tasks_register_without_errors(self, tmp_path: Path) -> None:
        listing = await _listing(
            tmp_path,
            enable_writes=["comments,posts", "workflow"],
            write_communities=["12"],
            max_writes=3,
            dry_run_writes=True,
        )
        assert set(listing) == _READ_TOOLS

    # criterio: 15-C07
    @pytest.mark.asyncio
    async def test_environment_and_files_do_not_enable_writes_on_stdio(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PYNTERACTA_MCP_ENABLE_WRITES", "tasks,comments")
        monkeypatch.setenv("PYNTERACTA_MCP_WRITE_COMMUNITIES", "12")
        monkeypatch.setenv("PYNTERACTA_MCP_DRY_RUN_WRITES", "true")
        monkeypatch.setenv("PYNTERACTA_ENABLE_WRITES", "tasks")
        extra = '\n[mcp_server]\nenable_writes = ["tasks", "comments"]\nwrite_communities = [12]\n'
        config_file = write_config(tmp_path, extra=extra)
        text = config_file.read_text(encoding="utf-8").replace(
            'token_cache = "memory"\n\n',
            'token_cache = "memory"\nenable_writes = ["tasks"]\nwrite_communities = [12]\n\n',
            1,
        )
        config_file.write_text(text, encoding="utf-8")
        server = mcp_server.build_server(SA_PROFILE, config_file=config_file)
        async with Client(server) as client:
            names = {tool.name for tool in await client.list_tools()}
        assert names == _READ_TOOLS


class TestArguments:
    # criterio: 15-C43
    @pytest.mark.parametrize(
        ("kwargs", "option"),
        [
            ({"enable_writes": ["tasks,admin"]}, "--enable-writes"),
            ({"enable_writes": ["tasks"], "write_communities": ["12,x"]}, "--write-communities"),
            ({"max_writes": 0}, "--max-writes"),
            ({"max_writes": "abc"}, "--max-writes"),
            ({"enable_writes": ["comments"]}, "--write-communities"),
        ],
    )
    def test_invalid_arguments_are_configuration_errors(
        self, tmp_path: Path, kwargs: dict[str, Any], option: str
    ) -> None:
        with pytest.raises(ConfigurationError, match=option):
            mcp_server.build_server(SA_PROFILE, config_file=write_config(tmp_path), **kwargs)

    # criterio: 15-C43
    def test_serve_passes_the_policy(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        servers: list[FastMCP[Any]] = []

        def run(self: FastMCP[Any], *_args: Any, **_kwargs: Any) -> None:
            servers.append(self)

        monkeypatch.setattr(FastMCP, "run", run)
        mcp_server.serve(SA_PROFILE, enable_writes=["tasks"], config_file=write_config(tmp_path))
        assert len(servers) == 1

    # criterio: 15-C43
    def test_serve_validates_before_starting(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def run(*_args: Any, **_kwargs: Any) -> None:
            pytest.fail("the server must not start")

        monkeypatch.setattr(FastMCP, "run", run)
        with pytest.raises(ConfigurationError, match="--write-communities"):
            mcp_server.serve(
                SA_PROFILE, enable_writes=["posts"], config_file=write_config(tmp_path)
            )


def _context(policy: WritePolicy) -> ServerContext:
    return ServerContext(
        profile=_SA, profile_name="sa", enable_task_writes=False, warnings=(), policy=policy
    )


def _policy(groups: Iterable[str], communities: Iterable[int] = (), **kwargs: Any) -> WritePolicy:
    return WritePolicy.from_values(groups=groups, communities=communities, **kwargs)


class TestContext:
    # criterio: 15-C43
    def test_task_flag_adds_the_tasks_group(self) -> None:
        context = ServerContext(
            profile=_SA, profile_name="sa", enable_task_writes=True, warnings=()
        )
        assert context.policy.enabled(WriteGroup.TASKS)
        assert context.enable_task_writes is True
        assert _context(_policy(["tasks"])).enable_task_writes is True

    # criterio: 15-C43
    def test_budget_key_on_stdio_is_local(self) -> None:
        assert _context(WritePolicy()).source.budget_key() == LOCAL_KEY

    # criterio: 15-C43
    def test_check_community(self) -> None:
        context = _context(_policy(["comments"], [12]))
        context.check_community(12)
        with pytest.raises(WriteNotAllowedError):
            context.check_community(34)
        _context(_policy(["tasks"])).check_community(34)  # senza allowlist: nessun limite

    # criterio: 15-C43
    def test_require_budget(self) -> None:
        context = _context(_policy(["comments"], [12], max_writes=1))
        context.require_budget(WriteGroup.COMMENTS)
        assert context.budget.consume(LOCAL_KEY)
        with pytest.raises(WriteLimitReachedError):
            context.require_budget(WriteGroup.COMMENTS)
        context.require_budget(WriteGroup.TASKS)  # i task non hanno tetto

    # criterio: 15-C43
    def test_send_write_counts_and_begins(self) -> None:
        context = _context(_policy(["comments"], [12], max_writes=2))
        write = WritePhase()
        result = context.send_write(
            write,
            WriteGroup.COMMENTS,
            "POST",
            "communication/comments/1",
            {"comment": "x"},
            send=lambda: {"id": 5},
            result=lambda response: response["id"],
        )
        assert result == 5  # noqa: PLR2004
        assert write.request is not None
        assert write.request.path == "communication/comments/1"
        assert context.budget.remaining(LOCAL_KEY) == 1

    # criterio: 15-C43
    def test_send_write_over_the_cap_sends_nothing(self) -> None:
        context = _context(_policy(["comments"], [12], max_writes=1))
        assert context.budget.consume(LOCAL_KEY)
        sent: list[bool] = []
        with pytest.raises(WriteLimitReachedError):
            context.send_write(
                WritePhase(), WriteGroup.COMMENTS, "POST", "p", {}, send=lambda: sent.append(True)
            )
        assert sent == []

    # criterio: 15-C43
    def test_send_write_of_tasks_is_not_counted(self) -> None:
        context = _context(_policy(["tasks", "comments"], [12], max_writes=1))
        context.send_write(WritePhase(), WriteGroup.TASKS, "POST", "p", {}, send=lambda: None)
        assert context.budget.remaining(LOCAL_KEY) == 1

    # criterio: 15-C43
    def test_send_write_in_dry_run(self) -> None:
        context = _context(_policy(["comments"], [12], dry_run=True))
        write = WritePhase()
        sent: list[bool] = []
        result = context.send_write(
            write, WriteGroup.COMMENTS, "POST", "p/1", {"a": 1}, send=lambda: sent.append(True)
        )
        assert result == {"dry_run": True, "method": "POST", "path": "p/1", "body": {"a": 1}}
        assert sent == []
        assert write.request is None
        assert context.budget.remaining(LOCAL_KEY) == context.policy.max_writes
