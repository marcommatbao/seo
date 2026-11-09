"""Connector registry — resolve stack → ConnectorBase subclass."""
from __future__ import annotations
from app.services.connectors.base import ConnectorBase
from app.services.connectors.wordpress import WordPressConnector
from app.services.connectors.cloudflare_connector import CloudflareConnector
from app.services.connectors.bundle import BundleConnector

REGISTRY: dict[str, type[ConnectorBase]] = {
    "wordpress":      WordPressConnector,
    "cloudflare":     CloudflareConnector,
    "static_bundle":  BundleConnector,
    "nextjs_bundle":  BundleConnector,  # same generator, different stack mode
    "generic":        BundleConnector,
}

ALL_STACKS = [
    {"key": "wordpress",     "label": "WordPress",          "auth_required": True},
    {"key": "cloudflare",    "label": "Cloudflare",         "auth_required": True},
    {"key": "static_bundle", "label": "Static bundle",      "auth_required": False},
    {"key": "nextjs_bundle", "label": "Next.js bundle",     "auth_required": False},
    {"key": "generic",       "label": "Generic bundle",     "auth_required": False},
]


def get_connector(stack: str, config: dict) -> ConnectorBase:
    cls = REGISTRY.get(stack, BundleConnector)
    return cls(config)
