"""DRF ViewSet for registry REST and JSON-RPC endpoints."""

from __future__ import annotations

from typing import Any

from asgiref.sync import async_to_sync
from django.http import StreamingHttpResponse
from django.utils.module_loading import import_string
from rest_framework import status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response

from a2a_drf.jsonrpc import (
    JSONRPC_INTERNAL_ERROR,
    JSONRPC_INVALID_PARAMS,
    JSONRPC_INVALID_REQUEST,
    JSONRPC_METHOD_NOT_FOUND,
    JSONRPC_PARSE_ERROR,
    build_json_rpc_error,
    build_json_rpc_response,
    parse_json_rpc_request,
)
from a2a_drf.registry.acl import resolve_principal_context
from a2a_drf.registry.exceptions import (
    RegistryGatewayError,
    RegistryMethodNotFoundError,
    RegistryNotFoundError,
    RegistryPermissionError,
    RegistryValidationError,
)
from a2a_drf.registry.factories import create_registry_gateway_service, create_registry_service
from a2a_drf.registry.serializers import (
    AgentSerializer,
    RegisterAgentSerializer,
    UpdateAgentSerializer,
)
from a2a_drf.settings import get_a2a_settings


class RegistryViewSet(viewsets.ViewSet):
    """Registry CRUD, search, JSON-RPC, and optional gateway proxy actions."""

    _registry_service = None
    _gateway_service = None

    def _service(self):
        if self.__class__._registry_service is None:
            self.__class__._registry_service = create_registry_service()
        return self.__class__._registry_service

    def _gateway(self):
        if self.__class__._gateway_service is None:
            self.__class__._gateway_service = create_registry_gateway_service()
        return self.__class__._gateway_service

    def _principal(self, request: Request):
        settings = get_a2a_settings()
        resolver = None
        if settings.REGISTRY_TEAM_CLAIM_RESOLVER:
            resolver = import_string(settings.REGISTRY_TEAM_CLAIM_RESOLVER)
        return resolve_principal_context(request, team_claim_resolver=resolver)

    @staticmethod
    def _ensure_registry_enabled() -> Response | None:
        settings = get_a2a_settings()
        if settings.REGISTRY_ENABLED:
            return None
        return Response(
            {"detail": "Registry is disabled. Set A2A_DRF['REGISTRY_ENABLED']=True to enable it."},
            status=status.HTTP_404_NOT_FOUND,
        )

    @staticmethod
    def _actor(request: Request) -> str | None:
        user = getattr(request, "user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            return "anonymous"
        if hasattr(user, "get_username"):
            username = user.get_username()
            if username:
                return str(username)
        if getattr(user, "pk", None):
            return str(user.pk)
        return None

    def list(self, request: Request) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        principal = self._principal(request)

        limit = _int_query(request, "limit", default=20, min_value=1, max_value=100)
        offset = _int_query(request, "offset", default=0, min_value=0, max_value=100000)

        response = async_to_sync(self._service().list_agents)(
            principal=principal,
            query=request.query_params.get("q", ""),
            skill=request.query_params.get("skill"),
            tag=request.query_params.get("tag"),
            visibility=request.query_params.get("visibility"),
            source=request.query_params.get("source"),
            semantic=_bool_query(request, "semantic"),
            hybrid=_bool_query(request, "hybrid", default=True),
            limit=limit,
            offset=offset,
        )
        serializer = AgentSerializer(response["results"], many=True)
        return Response({"count": response["count"], "results": serializer.data})

    def create(self, request: Request) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        serializer = RegisterAgentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            saved = async_to_sync(self._service().register_agent)(
                serializer.validated_data,
                actor=self._actor(request),
                principal=self._principal(request),
            )
        except RegistryValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RegistryPermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)

        return Response(AgentSerializer(saved).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request: Request, pk: str) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        try:
            record = async_to_sync(self._service().get_agent)(pk, principal=self._principal(request))
        except RegistryNotFoundError:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        return Response(AgentSerializer(record).data)

    def partial_update(self, request: Request, pk: str) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        serializer = UpdateAgentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            updated = async_to_sync(self._service().update_agent)(
                pk,
                serializer.validated_data,
                actor=self._actor(request),
                principal=self._principal(request),
            )
        except RegistryNotFoundError:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        except RegistryValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RegistryPermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)

        return Response(AgentSerializer(updated).data)

    def destroy(self, request: Request, pk: str) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        try:
            deleted = async_to_sync(self._service().delete_agent)(pk, principal=self._principal(request))
        except RegistryNotFoundError:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        except RegistryPermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)

        if not deleted:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def refresh(self, request: Request, pk: str) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        try:
            refreshed = async_to_sync(self._service().refresh_agent)(
                pk,
                actor=self._actor(request),
                principal=self._principal(request),
            )
        except RegistryNotFoundError:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        except RegistryValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RegistryPermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)

        return Response(AgentSerializer(refreshed).data)

    def health(self, request: Request, pk: str) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        try:
            checked = async_to_sync(self._service().health_check_agent)(
                pk,
                principal=self._principal(request),
            )
        except RegistryNotFoundError:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        except RegistryValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RegistryPermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)

        return Response(AgentSerializer(checked).data)

    def extensions(self, request: Request) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        data = async_to_sync(self._service().list_extensions)(principal=self._principal(request))
        payload = [{"uri": uri, "count": count} for uri, count in data.items()]
        return Response(payload)

    def well_known_index(self, request: Request) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        data = async_to_sync(self._service().list_agents)(
            principal=self._principal(request),
            visibility="public",
            limit=1000,
            offset=0,
        )
        public_agents = [
            {
                "agent_id": item["agent_id"],
                "name": item["name"],
                "url": item.get("card_url") or (item.get("agent_card_json") or {}).get("url"),
                "description": item.get("description", ""),
            }
            for item in data["results"]
            if item.get("visibility") == "public"
        ]
        return Response({"agents": public_agents})

    def well_known_card(self, request: Request, pk: str) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        try:
            record = async_to_sync(self._service().get_agent)(pk, principal=self._principal(request))
        except RegistryNotFoundError:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        if record.get("visibility") != "public":
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        return Response(record.get("agent_card_json") or {})

    def jsonrpc(self, request: Request) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        try:
            payload = parse_json_rpc_request(request.body)
        except ValueError as exc:
            message = str(exc)
            code = JSONRPC_PARSE_ERROR if message.startswith("Invalid JSON") else JSONRPC_INVALID_REQUEST
            return Response(
                build_json_rpc_error(code, message),
                status=status.HTTP_400_BAD_REQUEST,
            )

        request_id = payload.get("id")
        method = payload.get("method")
        params = payload.get("params") or {}

        if not isinstance(params, dict):
            return Response(
                build_json_rpc_error(JSONRPC_INVALID_PARAMS, "Invalid params: must be an object", request_id),
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            result = async_to_sync(self._handle_rpc_method)(method, params, request)
            return Response(build_json_rpc_response(result, request_id), status=status.HTTP_200_OK)
        except RegistryMethodNotFoundError as exc:
            return Response(
                build_json_rpc_error(JSONRPC_METHOD_NOT_FOUND, str(exc), request_id),
                status=status.HTTP_404_NOT_FOUND,
            )
        except RegistryNotFoundError as exc:
            return Response(
                build_json_rpc_error(JSONRPC_INVALID_PARAMS, str(exc), request_id),
                status=status.HTTP_404_NOT_FOUND,
            )
        except RegistryValidationError as exc:
            return Response(
                build_json_rpc_error(JSONRPC_INVALID_PARAMS, str(exc), request_id),
                status=status.HTTP_400_BAD_REQUEST,
            )
        except RegistryPermissionError as exc:
            return Response(
                build_json_rpc_error(JSONRPC_INVALID_REQUEST, str(exc), request_id),
                status=status.HTTP_403_FORBIDDEN,
            )
        except Exception as exc:
            return Response(
                build_json_rpc_error(JSONRPC_INTERNAL_ERROR, str(exc), request_id),
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    async def _handle_rpc_method(
        self,
        method: str,
        params: dict[str, Any],
        request: Request,
    ) -> Any:
        principal = self._principal(request)
        actor = self._actor(request)

        if method == "registry.registerAgent":
            return await self._service().register_agent(params, actor=actor, principal=principal)
        if method == "registry.getAgent":
            return await self._service().get_agent(
                str(_require_param(params, "agent_id")),
                principal=principal,
            )
        if method == "registry.listAgents":
            return await self._service().list_agents(
                principal=principal,
                query=str(params.get("q") or ""),
                skill=params.get("skill"),
                tag=params.get("tag"),
                visibility=params.get("visibility"),
                source=params.get("source"),
                semantic=bool(params.get("semantic", False)),
                hybrid=bool(params.get("hybrid", True)),
                limit=int(params.get("limit", 20)),
                offset=int(params.get("offset", 0)),
            )
        if method == "registry.searchAgents":
            return await self._service().list_agents(
                principal=principal,
                query=str(params.get("q") or ""),
                skill=params.get("skill"),
                tag=params.get("tag"),
                visibility=params.get("visibility"),
                source=params.get("source"),
                semantic=bool(params.get("semantic", False)),
                hybrid=bool(params.get("hybrid", True)),
                limit=int(params.get("limit", 20)),
                offset=int(params.get("offset", 0)),
            )
        if method == "registry.unregisterAgent":
            return {
                "deleted": await self._service().delete_agent(
                    str(_require_param(params, "agent_id")),
                    principal=principal,
                )
            }
        if method == "registry.refreshAgent":
            return await self._service().refresh_agent(
                str(_require_param(params, "agent_id")),
                actor=actor,
                principal=principal,
            )
        if method == "registry.listExtensions":
            return await self._service().list_extensions(principal=principal)
        if method == "registry.healthCheck":
            return await self._service().health_check_agent(
                str(_require_param(params, "agent_id")),
                principal=principal,
            )

        raise RegistryMethodNotFoundError(f"Method not found: {method}")

    def proxy_rpc(self, request: Request, pk: str) -> Response:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        settings = get_a2a_settings()
        if not settings.REGISTRY_GATEWAY_ENABLED:
            return Response(
                {"detail": "Registry gateway is disabled."},
                status=status.HTTP_501_NOT_IMPLEMENTED,
            )

        try:
            record = async_to_sync(self._service().get_agent)(pk, principal=self._principal(request))
        except RegistryNotFoundError:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        if not record.get("enabled", True):
            return Response({"detail": "Agent is disabled."}, status=status.HTTP_409_CONFLICT)

        rpc_url = record.get("rpc_url")
        if not rpc_url:
            return Response({"detail": "Agent does not expose rpc_url."}, status=status.HTTP_400_BAD_REQUEST)

        if not isinstance(request.data, dict):
            return Response({"detail": "JSON object body expected."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            status_code, payload = async_to_sync(self._gateway().proxy_rpc)(str(rpc_url), dict(request.data))
        except RegistryGatewayError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(payload, status=status_code)

    def proxy_stream(self, request: Request, pk: str) -> Response | StreamingHttpResponse:
        disabled = self._ensure_registry_enabled()
        if disabled is not None:
            return disabled

        settings = get_a2a_settings()
        if not settings.REGISTRY_GATEWAY_ENABLED:
            return Response(
                {"detail": "Registry gateway is disabled."},
                status=status.HTTP_501_NOT_IMPLEMENTED,
            )

        task_id = request.query_params.get("task_id")
        if not task_id:
            return Response(
                {"detail": "Query parameter `task_id` is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            record = async_to_sync(self._service().get_agent)(pk, principal=self._principal(request))
        except RegistryNotFoundError:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        if not record.get("enabled", True):
            return Response({"detail": "Agent is disabled."}, status=status.HTTP_409_CONFLICT)

        stream_url = _resolve_stream_url(record, task_id)
        if not stream_url:
            return Response(
                {"detail": "Agent does not expose stream_url."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            stream = self._gateway().proxy_stream(stream_url)
        except RegistryGatewayError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return StreamingHttpResponse(stream, content_type="text/event-stream")


def _resolve_stream_url(agent: dict[str, Any], task_id: str) -> str | None:
    value = agent.get("stream_url")
    if not value:
        return None
    stream_url = str(value)
    if "{task_id}" in stream_url:
        return stream_url.replace("{task_id}", task_id)
    if stream_url.endswith("/"):
        return f"{stream_url}{task_id}/stream/"
    return stream_url


def _int_query(
    request: Request,
    name: str,
    *,
    default: int,
    min_value: int,
    max_value: int,
) -> int:
    value = request.query_params.get(name)
    if value is None:
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(min_value, min(parsed, max_value))


def _bool_query(request: Request, name: str, default: bool = False) -> bool:
    value = request.query_params.get(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    return normalized in {"1", "true", "yes", "on"}


def _require_param(params: dict[str, Any], key: str) -> Any:
    value = params.get(key)
    if value in (None, ""):
        raise RegistryValidationError(f"Missing required parameter: {key}")
    return value
