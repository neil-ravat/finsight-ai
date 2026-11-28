"""One client boundary for embedded storage and the private authenticated server."""

from contextlib import contextmanager

from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from finsight.config import ConfigError, data_path, get_settings


@contextmanager
def open_qdrant(path=None, *, client_type=None):
    settings = get_settings()
    factory = client_type or QdrantClient
    client = None
    try:
        if settings.qdrant_url:
            if path is not None:
                raise ConfigError("Choose local vector storage or server configuration, not both.")
            client = factory(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key.get_secret_value(),
                timeout=5,
            )
        else:
            if settings.mode == "container":
                raise ConfigError("Container vector service configuration is required.")
            client = factory(path=str(path or data_path("qdrant")))
        yield client
    except (ResponseHandlingException, UnexpectedResponse) as exc:
        raise RuntimeError(
            "Vector service unavailable; verify service health and credentials."
        ) from exc
    finally:
        if client is not None:
            client.close()
