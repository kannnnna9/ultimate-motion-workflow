"""Telegram operator evidence requires Hermes's in-process gateway hook."""
import os

from .jobs import DomainError


HOST_PROVENANCE_MESSAGE = (
    "Hermes plugin isolation 'host' omits Telegram forwarding details and the gateway "
    "authorization check. To use UMP operator approvals, use a trusted Hermes profile "
    "configured with plugins.isolation: in_process and restart its gateway."
)


def in_plugin_host():
    # Hermes sets this only in the isolated plugin host. Older in-process
    # releases have no plugin_isolation module.
    return os.environ.get("HERMES_PLUGIN_HOST_PROCESS") == "1"


def require_gateway_provenance():
    if in_plugin_host():
        raise DomainError("GATEWAY_PROVENANCE_UNAVAILABLE", HOST_PROVENANCE_MESSAGE)
