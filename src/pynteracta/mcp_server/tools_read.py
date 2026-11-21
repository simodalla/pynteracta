# SPDX-License-Identifier: Apache-2.0
"""Strumenti di lettura del server MCP, sempre attivi (RF-027b).

Ogni strumento è una funzione sincrona, che fastmcp esegue in un thread di lavoro: prende il
lock del contesto, ottiene il client, fa al più una richiesta di elenco verso Interacta e
riduce il risultato con :mod:`pynteracta.mcp_server.results`. Nomi e descrizioni sono in
inglese, come la CLI.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from fastmcp import FastMCP
from pydantic import Field

from pynteracta.exceptions import NotFoundError
from pynteracta.mcp_server import results

if TYPE_CHECKING:
    from pynteracta.mcp_server.server import ServerContext

READ_ONLY: dict[str, Any] = {"readOnlyHint": True}

CommunityId = Annotated[int, Field(description="Id of the community.")]


def register_read_tools(mcp: FastMCP[Any], ctx: ServerContext) -> None:
    """Registra gli strumenti di lettura sul server."""

    @mcp.tool(annotations=READ_ONLY)
    def get_current_identity() -> dict[str, Any]:
        """Who this server acts as on Interacta.

        Returns the authenticated user (id, name, email), the identity type (`google_oauth2`
        for a person, `service_account` for a technical identity), the local profile name, the
        tenant address, whether task writes are enabled, and any startup warnings.
        """
        with ctx.session() as client:
            return results.identity(
                client.users.me(),
                identity_type=ctx.profile.auth_method,
                profile_name=ctx.profile_name,
                tenant=ctx.tenant,
                task_writes_enabled=ctx.enable_task_writes,
                warnings=ctx.warnings,
            )

    @mcp.tool(annotations=READ_ONLY)
    def list_communities() -> dict[str, Any]:
        """List the communities whose posts the current identity can read.

        Returns id, name and web link of each community. Not paginated.
        """
        with ctx.session() as client:
            communities = client.communities.list_by_view_post_capability()
            return {
                "items": [
                    results.community_summary(item, client.web_urls)
                    for item in communities.items_typed
                ]
            }

    @mcp.tool(annotations=READ_ONLY)
    def get_community(community_id: CommunityId) -> dict[str, Any]:
        """Get one community: id, name, description, member count and web link."""
        with ctx.session() as client:
            detail = client.communities.details(community_id).community
            if detail is None:
                msg = f"Community {community_id} not found"
                raise NotFoundError(msg)
            return results.community_detail(detail, client.web_urls)

    @mcp.tool(annotations=READ_ONLY)
    def get_post_definition(community_id: CommunityId) -> dict[str, Any]:
        """Get the post definition of a community: custom fields and workflow states.

        For each custom field: id, label, type, whether it is required and, for catalog
        fields, the catalog id to pass to `list_catalog_entries`. For the workflow: id and
        name of each state. Use the field ids in `search_posts` field filters and the state
        ids in its workflow status filter.
        """
        with ctx.session() as client:
            return results.post_definition(client.communities.post_definition(community_id))
