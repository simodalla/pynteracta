# SPDX-License-Identifier: Apache-2.0
"""Facade models for the posts endpoints."""

from __future__ import annotations

from typing import Any

from pynteracta.models.facade._deprecation import warn_deprecated
from pynteracta.models.facade.communities import WorkflowTransition
from pynteracta.models.generated import external_v2 as generated

# Re-exported for use by the posts API layer.
ListCommunityPostsFilteredRequestDTO = generated.ListCommunityPostsFilteredRequestDTO
ListCommunityPostsRequestDTO = generated.ListCommunityPostsRequestDTO
ListPostCommentsRequestDTO = generated.ListPostCommentsRequestDTO
ListPostHistoryEventsRequestDTO = generated.ListPostHistoryEventsRequestDTO
CheckVisibilityRequestDTO = generated.CheckVisibilityRequestDTO


class PostHashtag:
    """Hashtag di un post, così come lo restituisce il dettaglio (``HashtagDTO``).

    Attributes:
        raw: Il dict dell'hashtag ricevuto dal server; da qui si leggono i campi non esposti
            (``externalId``, ``deleted``).
    """

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @property
    def id(self) -> int | None:
        """Identificativo dell'hashtag."""
        value = self.raw.get("id")
        return value if isinstance(value, int) else None

    @property
    def name(self) -> str | None:
        """Nome dell'hashtag, senza il cancelletto."""
        value = self.raw.get("name")
        return value if isinstance(value, str) else None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PostHashtag:
        """Costruisce l'hashtag dal dict della risposta."""
        return cls(data)


class Post:
    """Narrow facade over :class:`~generated.GetPostDetailResponseDTO`.

    Attributes:
        raw: The underlying generated DTO; access additional fields via this escape hatch.
    """

    def __init__(self, raw: generated.GetPostDetailResponseDTO) -> None:
        self.raw = raw

    @property
    def id(self) -> int | None:
        """Unique post identifier."""
        return self.raw.id

    @property
    def community_id(self) -> int | None:
        """Identifier of the community this post belongs to."""
        return self.raw.communityId

    @property
    def title(self) -> str | None:
        """Post title."""
        return self.raw.title

    @property
    def description_plain_text(self) -> str | None:
        """Post description as plain text."""
        return self.raw.descriptionPlainText

    @property
    def creation_timestamp(self) -> int | None:
        """Creation timestamp (epoch milliseconds)."""
        return self.raw.creationTimestamp

    @property
    def last_modify_timestamp(self) -> int | None:
        """Last modification timestamp (epoch milliseconds)."""
        return self.raw.lastModifyTimestamp

    @property
    def draft(self) -> bool | None:
        """Stato bozza (``True``) o pubblicato (``False``); ``None`` se il server non lo manda."""
        return self.raw.draft

    @property
    def publication_timestamp(self) -> int | None:
        """Timestamp UTC di pubblicazione (epoch in millisecondi); ``None`` se assente."""
        return self.raw.publicationTimestamp

    @property
    def comments_count(self) -> int | None:
        """Number of comments on this post."""
        return self.raw.commentsCount

    @property
    def hashtags(self) -> list[PostHashtag]:
        """Hashtag del post (id e nome); lista vuota se il server non li manda."""
        result: list[PostHashtag] = []
        for item in self.raw.hashtags or []:
            root = item.root if hasattr(item, "root") else item
            if isinstance(root, dict):
                result.append(PostHashtag.from_dict(root))
        return result

    @property
    def likes_count(self) -> int | None:
        """Number of likes on this post."""
        return self.raw.likesCount

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Post:
        """Parse from a raw API response dict.

        Args:
            data: Parsed JSON response body.

        Returns:
            A new :class:`Post`.
        """
        raw = generated.GetPostDetailResponseDTO.model_validate(data)
        return cls(raw)


class PostList:
    """Narrow facade over :class:`~generated.PagedListPostsResponseDTO`.

    The ``items`` list holds :class:`~generated.BaseListPostsElementDTO` objects, which are
    generated as ``RootModel[Any]`` stubs.  Call :meth:`items_typed` to re-validate each item
    against the fully-typed :class:`~generated.BaseListPostsElementDTOModel`.

    Attributes:
        raw: The underlying generated DTO; access additional fields via this escape hatch.
    """

    def __init__(self, raw: generated.PagedListPostsResponseDTO) -> None:
        self.raw = raw

    @property
    def next_page_token(self) -> str | None:
        """Token for the next page, or ``None`` if this is the last page."""
        return self.raw.nextPageToken

    @property
    def total_items_count(self) -> int | None:
        """Total number of matching posts (only populated when requested)."""
        return self.raw.totalItemsCount

    @property
    def items_typed(self) -> list[generated.BaseListPostsElementDTOModel]:
        """Re-validate each opaque list item into the typed element DTO.

        Returns:
            List of :class:`~generated.BaseListPostsElementDTOModel` instances.
        """
        if not self.raw.items:
            return []
        result = []
        for item in self.raw.items:
            root = item.root if hasattr(item, "root") else item
            if isinstance(root, dict):
                result.append(generated.BaseListPostsElementDTOModel.model_validate(root))
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PostList:
        """Parse from a raw API response dict.

        Args:
            data: Parsed JSON response body.

        Returns:
            A new :class:`PostList`.
        """
        raw = generated.PagedListPostsResponseDTO.model_validate(data)
        return cls(raw)


class PostCommentList:
    """Narrow facade over :class:`~generated.ListPostCommentsResponseDTO`.

    The ``items`` list holds :class:`~generated.PostCommentDTO` objects, which are generated as
    ``RootModel[Any]`` stubs.  Call :meth:`items_typed` to re-validate each item against the
    fully-typed :class:`~generated.PostCommentDTO1`.

    Attributes:
        raw: The underlying generated DTO; access additional fields via this escape hatch.
    """

    def __init__(self, raw: generated.ListPostCommentsResponseDTO) -> None:
        self.raw = raw

    @property
    def next_page_token(self) -> str | None:
        """Token for the next page, or ``None`` if this is the last page."""
        return self.raw.nextPageToken

    @property
    def total_items_count(self) -> int | None:
        """Total number of matching comments (only populated when requested)."""
        return self.raw.totalItemsCount

    @property
    def items_typed(self) -> list[generated.PostCommentDTO1]:
        """Re-validate each opaque list item into the typed comment DTO.

        Returns:
            List of :class:`~generated.PostCommentDTO1` instances.
        """
        if not self.raw.items:
            return []
        result = []
        for item in self.raw.items:
            root = item.root if hasattr(item, "root") else item
            if isinstance(root, dict):
                result.append(generated.PostCommentDTO1.model_validate(root))
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PostCommentList:
        """Parse from a raw API response dict.

        Args:
            data: Parsed JSON response body.

        Returns:
            A new :class:`PostCommentList`.
        """
        raw = generated.ListPostCommentsResponseDTO.model_validate(data)
        return cls(raw)


class GlobalPostStream:
    """Narrow facade over :class:`~generated.GlobalPostsStreamResponseDTO`.

    Attributes:
        raw: The underlying generated DTO.
    """

    def __init__(self, raw: generated.GlobalPostsStreamResponseDTO) -> None:
        self.raw = raw

    @property
    def next_page_token(self) -> str | None:
        return self.raw.nextPageToken

    @property
    def next_sync_token(self) -> str | None:
        return self.raw.nextSyncToken

    @property
    def items_typed(self) -> list[generated.BasePostsStreamChunkElementDTOModel]:
        if not self.raw.items:
            return []
        result = []
        for item in self.raw.items:
            root = item.root if hasattr(item, "root") else item
            if isinstance(root, dict):
                result.append(generated.BasePostsStreamChunkElementDTOModel.model_validate(root))
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GlobalPostStream:
        raw = generated.GlobalPostsStreamResponseDTO.model_validate(data)
        return cls(raw)


class PostCapabilities:
    """Narrow facade over :class:`~generated.GetPostCapabilitiesResponseDTO1`.

    Attributes:
        raw: The underlying generated DTO.
    """

    def __init__(self, raw: generated.GetPostCapabilitiesResponseDTO1) -> None:
        self.raw = raw

    @property
    def can_view_detail(self) -> bool | None:
        return self.raw.canViewDetail

    @property
    def can_modify(self) -> bool | None:
        return self.raw.canModify

    @property
    def can_delete(self) -> bool | None:
        return self.raw.canDelete

    @property
    def can_view_comment(self) -> bool | None:
        return self.raw.canViewComment

    @property
    def can_add_comment(self) -> bool | None:
        return self.raw.canAddComment

    @property
    def can_edit_like(self) -> bool | None:
        return self.raw.canEditLike

    @property
    def can_edit_follow(self) -> bool | None:
        return self.raw.canEditFollow

    @property
    def can_copy(self) -> bool | None:
        """Se il post si può copiare (spec 03)."""
        return self.raw.canCopy

    @property
    def can_edit_attachments(self) -> bool | None:
        """Se gli allegati del post si possono modificare (spec 03)."""
        return self.raw.canEditAttachments

    @property
    def can_edit_workflow_screen_data(self) -> bool | None:
        """Se i dati di screen del workflow si possono modificare (spec 03)."""
        return self.raw.canEditWorkflowScreenData

    @property
    def workflow_transitions(self) -> list[WorkflowTransition]:
        """Transizioni di workflow permesse, come :class:`WorkflowTransition`, nell'ordine di
        Interacta: i loro ``id`` vanno a ``execute_workflow_operation`` (spec 21)."""
        return [WorkflowTransition(item) for item in self._permitted_operations()]

    @property
    def workflow_permitted_operations(
        self,
    ) -> list[generated.PostWorkflowDefinitionTransitionDTO1]:
        """Transizioni di workflow permesse, come DTO generati (spec 03).

        .. deprecated::
            Usare :attr:`workflow_transitions`, che restituisce le facciate
            :class:`WorkflowTransition`; sarà rimossa in una versione futura.
        """
        warn_deprecated(
            "PostCapabilities.workflow_permitted_operations",
            "PostCapabilities.workflow_transitions",
        )
        return self._permitted_operations()

    def _permitted_operations(self) -> list[generated.PostWorkflowDefinitionTransitionDTO1]:
        # Le transizioni permesse rivalidate nel DTO tipizzato; quelle che non sono oggetti
        # sono saltate.
        typed: list[generated.PostWorkflowDefinitionTransitionDTO1] = []
        for item in self.raw.workflowPermittedOperations or []:
            root = getattr(item, "root", item)
            if isinstance(root, dict):
                typed.append(generated.PostWorkflowDefinitionTransitionDTO1.model_validate(root))
        return typed

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PostCapabilities:
        # GetPostCapabilitiesResponseDTO is a RootModel[Any] stub; bind to the typed variant.
        raw = generated.GetPostCapabilitiesResponseDTO1.model_validate(data)
        return cls(raw)


class PostHistoryEventList:
    """Narrow facade over :class:`~generated.ListPostHistoryEventsResponseDTO`.

    Attributes:
        raw: The underlying generated DTO.
    """

    def __init__(self, raw: generated.ListPostHistoryEventsResponseDTO) -> None:
        self.raw = raw

    @property
    def next_page_token(self) -> str | None:
        return self.raw.nextPageToken

    @property
    def total_items_count(self) -> int | None:
        return self.raw.totalItemsCount

    @property
    def items_typed(self) -> list[generated.PostActivityHistoryEventDTO1]:
        """Re-validate each opaque item into the typed event DTO."""
        if not self.raw.items:
            return []
        result = []
        for item in self.raw.items:
            root = item.root if hasattr(item, "root") else item
            if isinstance(root, dict):
                result.append(generated.PostActivityHistoryEventDTO1.model_validate(root))
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PostHistoryEventList:
        raw = generated.ListPostHistoryEventsResponseDTO.model_validate(data)
        return cls(raw)


class VisibilityResult:
    """Narrow facade over :class:`~generated.CheckVisibilityWithCommentsResponseDTO`.

    Attributes:
        raw: The underlying generated DTO.
    """

    def __init__(self, raw: generated.CheckVisibilityWithCommentsResponseDTO) -> None:
        self.raw = raw

    @property
    def posts_typed(self) -> list[generated.CheckVisibilityWithCommentsResponseElementDTO1]:
        """Re-validate each opaque element into the typed DTO."""
        if not self.raw.posts:
            return []
        result = []
        for item in self.raw.posts:
            root = item.root if hasattr(item, "root") else item
            if isinstance(root, dict):
                result.append(
                    generated.CheckVisibilityWithCommentsResponseElementDTO1.model_validate(root)
                )
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VisibilityResult:
        raw = generated.CheckVisibilityWithCommentsResponseDTO.model_validate(data)
        return cls(raw)
