"""Authentication utilities for A2A-DRF.

This module provides utilities for configuring authentication based on
the A2A protocol Agent Card security declarations.
"""

from typing import Any, Dict, List, Optional, Type
from rest_framework.authentication import BaseAuthentication
from a2a.types import AgentCard


def infer_authentication_from_card(
    agent_card: AgentCard, explicit_auth: Optional[List[Type[BaseAuthentication]]] = None
) -> List[Type[BaseAuthentication]]:
    """Infer DRF authentication classes from Agent Card security.

    If explicit_auth is provided, it takes precedence. Otherwise, this function
    examines the Agent Card's securitySchemes and security fields to determine
    appropriate authentication classes.

    Args:
        agent_card: The agent's card declaring security requirements.
        explicit_auth: Explicit auth classes to use (optional).

    Returns:
        List of DRF authentication classes to use.

    Example:
        ```python
        # Let the library infer from Agent Card
        auth = infer_authentication_from_card(agent_card)

        # Or specify explicitly
        auth = infer_authentication_from_card(
            agent_card,
            explicit_auth=[JWTAuthentication]
        )
        ```
    """
    # If explicit auth is provided, use it
    if explicit_auth:
        return explicit_auth

    # Default to no authentication (public agent)
    auth_classes: List[Type[BaseAuthentication]] = []

    security_schemes = getattr(agent_card, "securitySchemes", None) or {}
    security = getattr(agent_card, "security", None) or []

    if not security_schemes or not security:
        return auth_classes

    # Check security requirements
    for requirement in security:
        if not isinstance(requirement, dict):
            continue

        for scheme_name, scopes in requirement.items():
            scheme = security_schemes.get(scheme_name)

            if scheme is None:
                continue

            # Map A2A scheme types to DRF authentication
            scheme_type = getattr(scheme, "type", None)

            if scheme_type == "http":
                scheme_detail = getattr(scheme, "scheme", "").lower()
                if scheme_detail == "bearer":
                    # Bearer token - use BearerTokenAuthentication if available
                    try:
                        from a2a_drf.authentication import BearerTokenAuthentication

                        if BearerTokenAuthentication not in auth_classes:
                            auth_classes.append(BearerTokenAuthentication)
                    except ImportError:
                        pass
                elif scheme_detail == "basic":
                    # Basic auth - use BasicAuthentication
                    try:
                        from rest_framework.authentication import BasicAuthentication

                        if BasicAuthentication not in auth_classes:
                            auth_classes.append(BasicAuthentication)
                    except ImportError:
                        pass

            elif scheme_type == "oauth2":
                # OAuth2 - requires specific implementation
                # For now, recommend using JWTAuthentication
                try:
                    from rest_framework_simplejwt.authentication import JWTAuthentication

                    if JWTAuthentication not in auth_classes:
                        auth_classes.append(JWTAuthentication)
                except ImportError:
                    pass

            elif scheme_type == "apiKey":
                # API Key - use APIKeyAuthentication if available
                try:
                    from a2a_drf.authentication import APIKeyAuthentication

                    if APIKeyAuthentication not in auth_classes:
                        auth_classes.append(APIKeyAuthentication)
                except ImportError:
                    pass

    return auth_classes


def configure_agent_card_security(
    agent_card: AgentCard, authentication_classes: List[Type[BaseAuthentication]]
) -> AgentCard:
    """Configure Agent Card security based on DRF authentication classes.

    This helper updates the Agent Card's security and securitySchemes
    to reflect the configured authentication.

    Args:
        agent_card: The agent card to update.
        authentication_classes: DRF authentication classes in use.

    Returns:
        Updated Agent Card with security declarations.
    """
    from a2a.types import (
        HTTPAuthSecurityScheme,
        OAuth2SecurityScheme,
        APIKeySecurityScheme,
    )

    security_schemes: Dict[str, Any] = {}
    security: List[Dict[str, List[str]]] = []

    for auth_class in authentication_classes:
        auth = auth_class()

        # Detect authentication type and add to security schemes
        if hasattr(auth, "scheme") and auth.scheme == "bearer":
            scheme = HTTPAuthSecurityScheme(
                scheme="bearer", bearerFormat="JWT", description="Bearer token authentication"
            )
            security_schemes["bearer"] = scheme
            security.append({"bearer": []})

        elif hasattr(auth, "scheme") and auth.scheme == "basic":
            scheme = HTTPAuthSecurityScheme(scheme="basic", description="Basic authentication")
            security_schemes["basic"] = scheme
            security.append({"basic": []})

        elif hasattr(auth, "keyword") and auth.keyword == "api_key":
            scheme = APIKeySecurityScheme(
                type="apiKey", name=auth.header_name or "X-API-Key", in_="header"
            )
            security_schemes["api_key"] = scheme
            security.append({"api_key": []})

    # Create updated agent card
    card_data = agent_card.model_dump() if hasattr(agent_card, "model_dump") else dict(agent_card)
    card_data["securitySchemes"] = security_schemes
    card_data["security"] = security

    return AgentCard.model_validate(card_data)


__all__ = [
    "infer_authentication_from_card",
    "configure_agent_card_security",
]
