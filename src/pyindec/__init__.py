"""pyindec — Cliente simple en Python para el Catálogo API-INDEC."""

from .catalog import ENDPOINTS, EndpointInfo, list_endpoints
from .client import IndecClient
from .exceptions import IndecAPIError, IndecAuthError, IndecError

__version__ = "0.2.1"
__all__ = [
    "ENDPOINTS",
    "EndpointInfo",
    "IndecAPIError",
    "IndecAuthError",
    "IndecClient",
    "IndecError",
    "__version__",
    "list_endpoints",
]
