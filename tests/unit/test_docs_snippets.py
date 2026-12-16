# SPDX-License-Identifier: Apache-2.0
"""Static checks on the Python code blocks in README.md and docs/**/*.md.

Blocks are never executed (they need a tenant). Each ```python block must:

1. compile;
2. import only existing ``pynteracta`` modules / names;
3. use only existing attributes when the attribute chain starts at an imported ``pynteracta``
   class or module (e.g. ``InteractaClient.from_service_account`` would fail here).

Instance attributes (``client.users``) are not checked. A block can opt out by placing
``<!-- snippet: skip -->`` on the line right before the opening fence.
"""

from __future__ import annotations

import ast
import importlib
import re
from dataclasses import dataclass
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SKIP_MARKER = "<!-- snippet: skip -->"
_MIN_EXPECTED_SNIPPETS = 10
_FENCE_RE = re.compile(r"^```python[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)


@dataclass(frozen=True)
class Snippet:
    path: Path
    index: int
    source: str

    @property
    def label(self) -> str:
        return f"{self.path.relative_to(_ROOT)}#{self.index}"


def _collect() -> list[Snippet]:
    files = [_ROOT / "README.md", *sorted((_ROOT / "docs").rglob("*.md"))]
    out: list[Snippet] = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        for i, m in enumerate(_FENCE_RE.finditer(text), start=1):
            preceding = text[: m.start()].rstrip("\n").rsplit("\n", 1)[-1]
            if _SKIP_MARKER in preceding:
                continue
            out.append(Snippet(path, i, m.group(1)))
    return out


_SNIPPETS = _collect()


def _resolve_module(name: str, snippet: Snippet) -> object:
    try:
        return importlib.import_module(name)
    except ImportError as exc:
        pytest.fail(f"{snippet.label}: cannot import module {name!r}: {exc}")


def _check_imports(tree: ast.AST, snippet: Snippet) -> dict[str, object]:
    """Verify pynteracta imports; return alias -> imported object for attribute checks."""
    bound: dict[str, object] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == "pynteracta":
                    bound[alias.asname or alias.name.split(".")[0]] = _resolve_module(
                        alias.name, snippet
                    )
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module.split(".")[0] != "pynteracta":
                continue
            mod = _resolve_module(node.module, snippet)
            for alias in node.names:
                if not hasattr(mod, alias.name):
                    try:
                        obj: object = importlib.import_module(f"{node.module}.{alias.name}")
                    except ImportError:
                        pytest.fail(f"{snippet.label}: {node.module!r} has no name {alias.name!r}")
                else:
                    obj = getattr(mod, alias.name)
                bound[alias.asname or alias.name] = obj
    return bound


def _check_static_attributes(tree: ast.AST, bound: dict[str, object], snippet: Snippet) -> None:
    """``Name.attr`` where Name is an imported pynteracta class/module must exist."""
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)):
            continue
        base = bound.get(node.value.id)
        if base is None or not (isinstance(base, type) or hasattr(base, "__path__")):
            continue  # not a class/module we imported statically
        if not hasattr(base, node.attr):
            pytest.fail(
                f"{snippet.label}: {node.value.id}.{node.attr} does not exist "
                f"(line {node.lineno} of the snippet)"
            )


@pytest.mark.parametrize("snippet", _SNIPPETS, ids=[s.label for s in _SNIPPETS])
def test_doc_snippet_is_consistent_with_the_api(snippet: Snippet) -> None:
    try:
        tree = ast.parse(snippet.source, filename=snippet.label)
    except SyntaxError as exc:
        pytest.fail(f"{snippet.label}: syntax error: {exc}")
    bound = _check_imports(tree, snippet)
    _check_static_attributes(tree, bound, snippet)


def test_snippets_were_collected() -> None:
    assert len(_SNIPPETS) > _MIN_EXPECTED_SNIPPETS, "docs snippet collection looks broken"


# criterio: 01-C11
# criterio: 07-C08
def test_logging_page_states_redaction_guarantees() -> None:
    """La pagina Audit Logging dichiara le garanzie di redazione di cookie e header per nome, e
    l'eccezione dei token di concorrenza ottimistica (spec 07)."""
    text = (_ROOT / "docs" / "usage" / "logging.md").read_text(encoding="utf-8")
    guarantees = text.split("## Redaction guarantees", 1)[1].split("\n## ", 1)[0]
    for needle in ("Proxy-Authorization", "Set-Cookie", "api-key", "occToken", "nextOccToken"):
        assert needle in guarantees, f"'{needle}' missing from the redaction guarantees"
    example = text.split("## Log format", 1)[1].split("\n## ", 1)[0]
    assert "interacta_auth_refresh_token=***REDACTED***" in example


# criterio: 02-C15
def test_tasks_pages_document_write_commands() -> None:
    """Le pagine CLI e API documentano le scritture dei task e l'exit code 9."""
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in ("tasks create", "tasks edit", "tasks delete", "--json", "--occ-token", "--yes"):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    assert "| 9 |" in cli, "exit code 9 missing from the exit-code table in docs/usage/cli.md"
    api = (_ROOT / "docs" / "api" / "tasks.md").read_text(encoding="utf-8")
    for needle in ("create(", "edit(", "delete(", "TaskWriteResult", "occ_token", "expiration"):
        assert needle in api, f"'{needle}' missing from docs/api/tasks.md"


_POST_WRITE_COMMANDS = (
    "posts create",
    "posts edit ",
    "posts edit-custom-data",
    "posts copy",
    "posts edit-watchers",
    "posts delete",
    "posts mark-erasable",
    "posts comment",
    "posts get-for-create",
    "posts get-for-edit",
    "posts get-for-copy",
    "posts workflow-screen",
    "posts workflow-execute",
    "posts workflow-edit-screen",
)


# criterio: 03-C30
def test_posts_pages_document_write_commands() -> None:
    """Le pagine CLI, API, home e README documentano le scritture dei post."""
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in (*_POST_WRITE_COMMANDS, "--custom-data", "--screen-data", "--screen-occ-token"):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    api = (_ROOT / "docs" / "api" / "posts.md").read_text(encoding="utf-8")
    for needle in (
        "create(",
        "edit(",
        "copy(",
        "add_comment(",
        "execute_workflow_operation(",
        "PostWriteResult",
        "occ_token",
        "get_for_edit",
        "scheduled_publication",
    ):
        assert needle in api, f"'{needle}' missing from docs/api/posts.md"
    for page in (_ROOT / "docs" / "index.md", _ROOT / "README.md"):
        text = page.read_text(encoding="utf-8")
        write_lines = [line for line in text.splitlines() if "Write operations" in line]
        assert write_lines, f"no 'Write operations' line in {page.name}"
        paragraph = text[text.index(write_lines[0]) :].split("\n- ")[0]
        assert "posts" in paragraph, f"posts missing from the write operations of {page.name}"


# criterio: 03-C37
def test_posts_pages_document_references_and_replacement() -> None:
    """Le pagine dicono che edit sostituisce il post, che i riferimenti si scrivono come id e
    che i valori nuovi dei campi delta sono Quill delta."""
    api = (_ROOT / "docs" / "api" / "posts.md").read_text(encoding="utf-8")
    for needle in ("replacement", "as ids", "REQUIRED_FIELD"):
        assert needle in api, f"'{needle}' missing from docs/api/posts.md"
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in ("as ids", "Quill delta", "deltaAreaFormat"):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"


# criterio: 04-C17
def test_attachments_pages_document_upload() -> None:
    """Le pagine documentano l'upload, --attach, posts edit-attachments, l'exit code 11 e la
    redazione dei link firmati; home e README non mettono più l'upload tra ciò che manca."""
    api = (_ROOT / "docs" / "api" / "attachments.md").read_text(encoding="utf-8")
    for needle in (
        "upload(",
        "request_upload_url",
        "UploadedAttachment",
        "as_version_of",
        "UploadError",
        "timeout_seconds",
    ):
        assert needle in api, f"'{needle}' missing from docs/api/attachments.md"
    for name in ("posts.md", "tasks.md"):
        text = (_ROOT / "docs" / "api" / name).read_text(encoding="utf-8")
        assert "UploadedAttachment" in text, f"'UploadedAttachment' missing from docs/api/{name}"
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in ("attachments upload", "--attach", "posts edit-attachments", "--update"):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    assert "| 11 |" in cli, "exit code 11 missing from the exit-code table in docs/usage/cli.md"
    assert "not yet from the CLI" not in cli
    logging_page = (_ROOT / "docs" / "usage" / "logging.md").read_text(encoding="utf-8")
    guarantees = logging_page.split("## Redaction guarantees", 1)[1].split("\n## ", 1)[0]
    for needle in ("signature", "policy", "Signature="):
        assert needle in guarantees, f"'{needle}' missing from the redaction guarantees"
    for page in (_ROOT / "docs" / "index.md", _ROOT / "README.md"):
        text = page.read_text(encoding="utf-8")
        assert "attachment upload" in text.lower(), f"attachment upload missing from {page.name}"
        for line in text.splitlines():
            lowered = line.lower()
            if "attachment upload" in lowered:
                assert "follow" not in lowered, f"{page.name} still lists upload as future"
                assert "planned" not in lowered, f"{page.name} still lists upload as planned"


_USERS_GROUPS_WRITE_COMMANDS = (
    "users create",
    "users edit ",
    "users edit-credentials",
    "users delete",
    "groups create",
    "groups edit ",
    "groups edit-members",
    "groups delete",
)


# criterio: 05-C23
def test_users_groups_pages_document_write_commands() -> None:
    """Le pagine CLI, API, home e README documentano le scritture admin di utenti e gruppi."""
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in (
        *_USERS_GROUPS_WRITE_COMMANDS,
        "--password-stdin",
        "--generate-password",
        "--no-custom",
        "--add",
        "--remove",
    ):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    assert "| 9 |" in cli
    assert "propaedeutic edit token for future write use" not in cli
    assert "no write commands exist yet" not in cli
    users = (_ROOT / "docs" / "api" / "users.md").read_text(encoding="utf-8")
    for needle in (
        "create(",
        "edit(",
        "delete(",
        "edit_credentials(",
        "get_credentials_for_edit",
        "UserWriteResult",
        "occ_token",
        "generated_password",
        "REQUIRED_FIELD",
        "INVALID_VALUE",
        "204",
    ):
        assert needle in users, f"'{needle}' missing from docs/api/users.md"
    groups = (_ROOT / "docs" / "api" / "groups.md").read_text(encoding="utf-8")
    for needle in (
        "create(",
        "edit(",
        "delete(",
        "edit_members(",
        "edit_members_bulk(",
        "GroupWriteResult",
        "GroupMembersResult",
        "occ_token",
        "ConcurrencyError",
    ):
        assert needle in groups, f"'{needle}' missing from docs/api/groups.md"
    assert "occToken only on .raw" not in groups
    admin = (_ROOT / "docs" / "api" / "admin_manage.md").read_text(encoding="utf-8")
    assert "deferred to v1.0+" not in admin
    assert "edit_credentials" in admin
    for page in (_ROOT / "docs" / "index.md", _ROOT / "README.md"):
        text = page.read_text(encoding="utf-8")
        assert "event posts, admin" not in text, f"{page.name} still lists admin writes as future"
        write_lines = [line for line in text.splitlines() if "Write operations" in line]
        assert write_lines, f"no 'Write operations' line in {page.name}"
        paragraph = text[text.index(write_lines[0]) :].split("\n- ")[0]
        for needle in ("users", "groups"):
            assert needle in paragraph, f"{needle} missing from the write operations of {page.name}"
        assert not re.search(r"\b0\.1[0-9]\.[0-9]\b", paragraph), (
            f"{page.name} cites a version number in the write operations paragraph"
        )


_CATALOGS_WORKSPACE_WRITE_COMMANDS = (
    "catalogs create",
    "catalogs edit ",
    "catalogs delete ",
    "catalogs restore ",
    "catalogs create-entry",
    "catalogs edit-entry",
    "catalogs delete-entry",
    "catalogs restore-entry",
    "admin-manage edit-workspace",
)


# criterio: 06-C20
def test_catalogs_workspace_pages_document_write_commands() -> None:
    """Le pagine CLI, API, home e README documentano le scritture di cataloghi e workspace."""
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in (
        *_CATALOGS_WORKSPACE_WRITE_COMMANDS,
        "LANG=TEXT",
        "USER_ID=ROLE_ID",
        "--cover",
        "--logo",
        "| 9 |",
        "| 11 |",
    ):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    assert "workspace and catalog writes arrive with their own spec" not in cli
    assert ".raw.occToken" not in cli
    catalogs = (_ROOT / "docs" / "api" / "catalogs.md").read_text(encoding="utf-8")
    for needle in (
        "create(",
        "edit(",
        "set_deleted(",
        "create_entry(",
        "edit_entry(",
        "set_entry_deleted(",
        "get_for_edit",
        "get_entry_for_edit",
        "CatalogWriteResult",
        "CatalogEntryWriteResult",
        "CatalogDeletedResult",
        "occ_token",
        "parent_catalog_id",
        "NOT_EXISTS",
    ):
        assert needle in catalogs, f"'{needle}' missing from docs/api/catalogs.md"
    admin = (_ROOT / "docs" / "api" / "admin_manage.md").read_text(encoding="utf-8")
    for needle in ("edit_workspace(", "occ_token", "new_cover_image_content_ref", "REQUIRED_FIELD"):
        assert needle in admin, f"'{needle}' missing from docs/api/admin_manage.md"
    assert "keep it on `.raw`" not in admin
    assert "occToken only on .raw" not in admin
    for page in (_ROOT / "docs" / "index.md", _ROOT / "README.md"):
        text = page.read_text(encoding="utf-8")
        assert "catalogs and workspace follow" not in text, f"{page.name} lists them as future"
        assert "admin catalogs and workspace follow" not in text
        write_lines = [line for line in text.splitlines() if "Write operations" in line]
        paragraph = text[text.index(write_lines[0]) :].split("\n- ")[0]
        for needle in ("catalog", "workspace"):
            assert needle in paragraph, f"{needle} missing from the write operations of {page.name}"


_EVENT_POST_COMMANDS = (
    "posts create-event",
    "posts edit-event",
    "posts copy-event",
    "posts participate",
    "posts get-event-for-create",
    "posts get-event-for-edit",
    "posts get-event-for-copy",
)


# criterio: 08-C23
def test_event_posts_pages_document_write_commands() -> None:
    """Le pagine CLI, API, home, README e testing documentano le scritture dei post evento."""
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in (*_EVENT_POST_COMMANDS, "--cover", "--invite-user", "--start"):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    api = (_ROOT / "docs" / "api" / "posts.md").read_text(encoding="utf-8")
    for needle in (
        "## Event posts",
        "create_event(",
        "edit_event(",
        "copy_event(",
        "participate(",
        "get_event_for_edit",
        "EventData",
        "ParticipationAnswer",
        "pynteracta.api.posts_event.PostsEventAPI",
        "pynteracta.models.facade.posts_event",
    ):
        assert needle in api, f"'{needle}' missing from docs/api/posts.md"
    assert "read-only for now" not in api
    assert "to be confirmed" not in api, "docs/api/posts.md still waits for the tenant check"
    for page in (_ROOT / "docs" / "index.md", _ROOT / "README.md"):
        text = page.read_text(encoding="utf-8")
        assert "Event posts follow" not in text, f"stale 'Event posts follow' in {page.name}"
        assert "Writes on event posts" not in text, f"stale out-of-scope line in {page.name}"
        write_lines = [line for line in text.splitlines() if "Write operations" in line]
        paragraph = text[text.index(write_lines[0]) :].split("\n- ")[0]
        assert "event posts" in paragraph, f"event posts missing from {page.name}"
    testing = (_ROOT / "docs" / "development" / "testing.md").read_text(encoding="utf-8")
    env_example = (_ROOT / "tests" / "integration" / ".env.example").read_text(encoding="utf-8")
    for text in (testing, env_example):
        assert "PYNTERACTA_TEST_EVENT_COMMUNITY_ID" in text


# criterio: 09-C14
def test_swagger_alignment_pages() -> None:
    """Le pagine documentano view-post, i campi nuovi del post e downloadable (spec 09)."""
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in ("communities list-by-view-post", "--level", "publication_ts"):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    communities = (_ROOT / "docs" / "api" / "communities.md").read_text(encoding="utf-8")
    for needle in (
        "list_by_view_post_capability",
        "ViewPostCapabilityLevel",
        "pynteracta.models.facade.communities.ViewPostCapabilityLevel",
        "Without a level",
    ):
        assert needle in communities, f"'{needle}' missing from docs/api/communities.md"
    posts = (_ROOT / "docs" / "api" / "posts.md").read_text(encoding="utf-8")
    for needle in ("draft", "publication_timestamp"):
        assert needle in posts, f"'{needle}' missing from docs/api/posts.md"
    attachments = (_ROOT / "docs" / "api" / "attachments.md").read_text(encoding="utf-8")
    for needle in ("downloadable=False", "Unrecognized field", "comments and tasks"):
        assert needle in attachments, f"'{needle}' missing from docs/api/attachments.md"


# criterio: 10-C38
def test_google_login_pages() -> None:
    """Le pagine pubbliche descrivono il login Google dal browser (spec 10)."""
    auth = (_ROOT / "docs" / "getting-started" / "authentication.md").read_text(encoding="utf-8")
    assert "does **not** run any Google sign-in" not in auth
    for needle in (
        "auth login --google",
        "pynteracta[google]",
        "auth status",
        "--google-client-file",
    ):
        assert needle in auth, f"'{needle}' missing from docs/getting-started/authentication.md"
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in (
        "--google-client-id",
        "--google-client-file",
        "--client-secret-stdin",
        "--replace-client-secret",
        "--no-browser",
        "--login-timeout",
        "auth status --check",
        "--forget-client-secret",
        "--revoke",
    ):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    configuration = (_ROOT / "docs" / "getting-started" / "configuration.md").read_text(
        encoding="utf-8"
    )
    for needle in ("google_client_id", "PYNTERACTA_GOOGLE_CLIENT_ID"):
        assert needle in configuration, (
            f"'{needle}' missing from docs/getting-started/configuration.md"
        )
    api = (_ROOT / "docs" / "api" / "google_login.md").read_text(encoding="utf-8")
    assert "pynteracta.google_login" in api


def test_mcp_server_pages() -> None:
    """Le pagine pubbliche descrivono il server MCP e le sue avvertenze (spec 11, T16)."""
    guide = (_ROOT / "docs" / "guides" / "mcp-server.md").read_text(encoding="utf-8")
    for needle in (
        "pynteracta[mcp]",
        "auth login --google",
        "Claude Desktop",
        "Claude Code",
        "--enable-task-writes",
        "third-party content",
        "provider of the model",
        "email",
        "service account",
        "audit log",
        "static Google token",
        "FASTMCP_SHOW_SERVER_BANNER",
        "FASTMCP_ENV_FILE",
        "unknown_outcome",
        "standard error",
        # La conferma delle scritture dipende dal client: la guida dice come ottenerla.
        '"ask"',
        "mcp__interacta__delete_task",
        "`auto` permission mode",
    ):
        assert needle in guide, f"'{needle}' missing from docs/guides/mcp-server.md"
    # Ogni strumento del server è nominato nella guida.
    snapshot = (
        _ROOT / "tests" / "unit" / "__snapshots__" / "test_mcp_server_startup.ambr"
    ).read_text(encoding="utf-8")
    tools = set(re.findall(r"'name': '(\w+)'", snapshot))
    assert tools, "no tool names found in the snapshot"
    for tool in tools:
        assert f"`{tool}`" in guide, f"tool '{tool}' missing from docs/guides/mcp-server.md"
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in (
        "mcp serve",
        "--enable-task-writes",
        "--to-manage-standard-tasks",
        "--to-manage-processes",
    ):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    api = (_ROOT / "docs" / "api" / "mcp_server.md").read_text(encoding="utf-8")
    assert "pynteracta.mcp_server" in api
    posts = (_ROOT / "docs" / "api" / "posts.md").read_text(encoding="utf-8")
    for needle in ("hashtags", "to_manage_standard_tasks", "to_manage_processes"):
        assert needle in posts, f"'{needle}' missing from docs/api/posts.md"
    assert "MCP server mode" in (_ROOT / "docs" / "usage" / "logging.md").read_text(
        encoding="utf-8"
    )
    for page in (_ROOT / "docs" / "index.md", _ROOT / "README.md"):
        text = page.read_text(encoding="utf-8")
        assert "mcp serve" in text, f"'mcp serve' missing from {page.name}"
        assert "pynteracta[mcp]" in text, f"'pynteracta[mcp]' missing from {page.name}"


# criterio: 15-C44
def test_mcp_write_groups_pages() -> None:
    """Le pagine pubbliche descrivono le scritture a gruppi del server MCP (spec 15, T20)."""
    guide = (_ROOT / "docs" / "guides" / "mcp-server.md").read_text(encoding="utf-8")
    for needle in (
        "--enable-writes",
        "--write-communities",
        "--max-writes",
        "--dry-run-writes",
        "write_not_allowed",
        "write_limit_reached",
        "formatting_lost",
        "Markdown",
        "people to notify",
        "`notifies: true`",
        "`creates_comment: true`",
        "technical identity",
        "third-party content",
        "Recommended path",
        "mcp__interacta__add_comment",
    ):
        assert needle in guide, f"'{needle}' missing from docs/guides/mcp-server.md"
    # Ogni strumento delle scritture a gruppi è nominato nella guida.
    snapshot = (
        _ROOT / "tests" / "unit" / "__snapshots__" / "test_mcp_write_groups.ambr"
    ).read_text(encoding="utf-8")
    tools = set(re.findall(r"'name': '(\w+)'", snapshot))
    assert "edit_workflow_screen" in tools
    for tool in tools:
        assert f"`{tool}`" in guide, f"tool '{tool}' missing from docs/guides/mcp-server.md"
    network = (_ROOT / "docs" / "guides" / "mcp-network-server.md").read_text(encoding="utf-8")
    for needle in (
        "PYNTERACTA_MCP_ENABLE_WRITES",
        "PYNTERACTA_MCP_WRITE_COMMUNITIES",
        "PYNTERACTA_MCP_MAX_WRITES",
        "PYNTERACTA_MCP_DRY_RUN_WRITES",
        'enable_writes = ["comments", "posts"]',
        "per person",
        "session_idle_timeout",
    ):
        assert needle in network, f"'{needle}' missing from docs/guides/mcp-network-server.md"
    cli = (_ROOT / "docs" / "usage" / "cli.md").read_text(encoding="utf-8")
    for needle in ("--enable-writes", "--write-communities", "--max-writes", "--dry-run-writes"):
        assert needle in cli, f"'{needle}' missing from docs/usage/cli.md"
    for page in (_ROOT / "docs" / "index.md", _ROOT / "README.md"):
        text = page.read_text(encoding="utf-8")
        assert "write groups" in text, f"'write groups' missing from {page.name}"


# Un numero di versione (1.2 o 1.2.3), non un indirizzo IP come 127.0.0.1.
_VERSION_RE = re.compile(r"(?<![\d.])v?\d+\.\d+(?:\.\d+)?(?![\d.])")


# criterio: 19-C30
def test_reusable_google_login_pages() -> None:
    """Le pagine pubbliche descrivono il login Google riusabile da altri pacchetti (spec 19)."""
    auth = (_ROOT / "docs" / "getting-started" / "authentication.md").read_text(encoding="utf-8")
    heading = "### Using the Google login from another package"
    assert heading in auth, "section missing from docs/getting-started/authentication.md"
    section = auth.split(heading, 1)[1].split("\n## ", 1)[0]
    for needle in (
        "pynteracta[google]",
        "scopes",
        "open_service_keychain",
        "google_transport",
        "sign_in",
        "save_session",
        "renew_session",
        "session_status",
        "begin_manual_sign_in",
        "read_redirect_url",
        "complete_sign_in",
        "delete_session",
        "revoke_session",
        "LoginHints",
        "refresh_access_token",
        "api/google_session.md",
    ):
        assert needle in section, f"'{needle}' missing from the section"
    # L'avvertenza sulla revoca: vale per il consenso al client, quindi anche per gli altri.
    warning = section.split('!!! warning "Revocation', 1)
    assert len(warning) == 2, "revocation warning missing from the section"  # noqa: PLR2004
    for needle in ("consent", "OAuth client", "other packages", "other machines"):
        assert needle in warning[1], f"'{needle}' missing from the revocation warning"
    # Le righe di log seguono la configurazione di structlog di chi chiama: senza, escono
    # sullo standard output (revisione del 2026-12-09).
    for needle in ("structlog", "standard output", "setup_default_logging", "standard error"):
        assert needle in section, f"'{needle}' missing from the section (logging)"
    # Valori di esempio finti e riconoscibili, e nessun numero di versione.
    assert "GOCSPX-example-not-a-secret" in section
    assert "000000000000-example.apps.googleusercontent.com" in section
    assert _VERSION_RE.search(section) is None, _VERSION_RE.search(section)

    api = (_ROOT / "docs" / "api" / "google_session.md").read_text(encoding="utf-8")
    for needle in (
        "pynteracta.google_session",
        "pynteracta.google_oauth",
        "pynteracta.keychain",
        "authentication.md#using-the-google-login-from-another-package",
        # Revisione del 2026-12-09: log e ingresso del portachiavi.
        "structlog",
        "standard output",
        "setup_default_logging",
        "Open the keychain with `open_service_keychain`",
    ):
        assert needle in api, f"'{needle}' missing from docs/api/google_session.md"
    assert _VERSION_RE.search(api) is None, _VERSION_RE.search(api)
    nav = (_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert "Reusable Google login: api/google_session.md" in nav

    for page in (_ROOT / "README.md", _ROOT / "docs" / "index.md"):
        lines = [
            line
            for line in page.read_text(encoding="utf-8").split("\n- ")
            if "Reusable Google login" in line
        ]
        assert len(lines) == 1, f"'Reusable Google login' missing from {page.name}"
        item = lines[0].split("\n\n", 1)[0]
        assert "other packages" in item, page.name
        assert _VERSION_RE.search(item) is None, f"version number in {page.name}"


_DEPRECATED_WORKFLOW_NAMES = (
    "workflow_permitted_operations",
    "new_permitted_operations",
    "new_current_state",
    "current_workflow_state",
)


def _outside_deprecated_note(text: str) -> str:
    """Il testo della pagina senza la nota ``!!! warning "Deprecated"`` (le righe rientrate che
    la seguono)."""
    kept: list[str] = []
    inside = False
    for line in text.splitlines():
        if line.startswith('!!! warning "Deprecated"'):
            inside = True
            continue
        if inside and line and not line.startswith("    "):
            inside = False
        if not inside:
            kept.append(line)
    return "\n".join(kept)


def check_workflow_facades_page(text: str) -> None:
    """La pagina dei post usa i nomi nuovi e cita quelli deprecati solo nella nota."""
    for needle in (
        "workflow_transitions",
        "new_state",
        "new_transitions",
        "workflow_state",
        '!!! warning "Deprecated"',
    ):
        assert needle in text, f"'{needle}' missing from docs/api/posts.md"
    outside = _outside_deprecated_note(text)
    for name in _DEPRECATED_WORKFLOW_NAMES:
        assert name in text, f"'{name}' missing from the Deprecated note"
        assert name not in outside, f"'{name}' used outside the Deprecated note"


# criterio: 21-C09
def test_posts_page_documents_workflow_facades() -> None:
    """La sezione Workflow di docs/api/posts.md usa le facciate e segnala i nomi deprecati."""
    check_workflow_facades_page((_ROOT / "docs" / "api" / "posts.md").read_text(encoding="utf-8"))
