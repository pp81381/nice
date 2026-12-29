"""Constants for the Nice integration."""

from typing import Final

DOMAIN: Final = "nice"

SUBENTRY_TYPE_COVER: Final = "cover"

CONF_NAME: Final = "name"
CONF_SERIAL_PORT: Final = "serial_port"
CONF_ADDRESS: Final = "address"
CONF_NODE: Final = "node"
CONF_DROP: Final = "drop"
CONF_HAS_INVERSE_ENDPOINTS: Final = "has_inverse_endpoints"
CONF_HAS_INVERSE_SEMANTICS: Final = "has_inverse_semantics"

SERVICE_RECONNECT: Final = "reconnect"
SERVICE_REFRESH_POSITION: Final = "refresh_position"
SERVICE_SEND_SIMPLE_COMMAND: Final = "send_simple_command"
SERVICE_SET_DROP_PERCENT: Final = "set_drop_percent"
