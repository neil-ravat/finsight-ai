"""Private local configuration; process environment overrides the repository .env."""

import logging
import os
import re
import shlex
import traceback
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FIELDS = {
    "FINSIGHT_MODE": "mode",
    "FINSIGHT_QDRANT_URL": "qdrant_url",
    "FINSIGHT_QDRANT_API_KEY": "qdrant_api_key",
    "FINSIGHT_QDRANT_API_KEY_FILE": "qdrant_api_key_file",
    "SEC_USER_AGENT_FILE": "sec_user_agent_file",
    "SEC_USER_AGENT": "sec_user_agent",
    "FINSIGHT_DATA_DIR": "data_dir",
    "FINSIGHT_API_HOST": "api_host",
    "FINSIGHT_API_PORT": "api_port",
    "FINSIGHT_API_URL": "api_url",
    "FINSIGHT_STREAMLIT_HOST": "ui_host",
    "FINSIGHT_STREAMLIT_PORT": "ui_port",
    "FINSIGHT_LOG_LEVEL": "log_level",
    "LLAMA_CLOUD_API_KEY": "llama_cloud_api_key",
    "OPENAI_API_KEY": "openai_api_key",
    "FINSIGHT_LLM_MODEL": "llm_model",
    "FINSIGHT_EVAL_MODEL": "eval_model",
}


class ConfigError(ValueError):
    """Safe to display: never includes a configuration value."""


def read_env(path):
    """Small literal KEY=value format: quotes/comments, no interpolation or execution."""
    result = {}
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        raise ConfigError("Cannot read the private environment file.") from None
    for number, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or key not in ENV_FIELDS or key in result:
            raise ConfigError(f"Invalid or duplicate environment setting on line {number}.")
        try:
            words = shlex.split(value, comments=True, posix=True)
        except ValueError:
            raise ConfigError(f"Invalid environment quoting on line {number}.") from None
        if len(words) > 1:
            raise ConfigError(f"Quote values containing spaces on environment line {number}.")
        result[key] = words[0] if words else ""
    return result


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    mode: Literal["native", "container"] = "native"
    qdrant_url: str = ""
    qdrant_api_key: SecretStr = SecretStr("")
    qdrant_api_key_file: str = ""
    sec_user_agent_file: str = ""
    sec_user_agent: SecretStr = SecretStr("")
    data_dir: Path = PROJECT_ROOT / "data"
    api_host: Literal["127.0.0.1", "localhost", "::1", "0.0.0.0"] = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_url: str = ""
    ui_host: Literal["127.0.0.1", "localhost", "::1", "0.0.0.0"] = "127.0.0.1"
    ui_port: int = Field(default=8501, ge=1, le=65535)
    log_level: Literal["info", "warning", "error", "critical"] = "info"
    llama_cloud_api_key: SecretStr = SecretStr("")
    openai_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    eval_model: str = ""

    @model_validator(mode="after")
    def validate_local_configuration(self):
        if self.mode == "native" and "0.0.0.0" in (self.api_host, self.ui_host):
            raise ValueError("Native listeners must use loopback.")
        for field in (
            self.sec_user_agent,
            self.llama_cloud_api_key,
            self.openai_api_key,
            self.qdrant_api_key,
        ):
            if any(ord(c) < 32 or ord(c) == 127 for c in field.get_secret_value()):
                raise ValueError("Secret configuration must be a single line.")
        if self.api_url:
            url = urlsplit(self.api_url)
            if (
                url.scheme != "http"
                or url.hostname
                not in (
                    {"127.0.0.1", "localhost", "::1"}
                    | ({"api"} if self.mode == "container" else set())
                )
                or url.username
                or url.password
                or url.query
                or url.fragment
                or url.path not in {"", "/"}
                or url.port == 0
            ):
                raise ValueError("The research API URL must be a credential-free loopback URL.")
        if self.qdrant_url:
            url = urlsplit(self.qdrant_url)
            hosts = {"127.0.0.1", "localhost", "::1"}
            if self.mode == "container":
                hosts.add("qdrant")
            if (
                url.scheme not in {"http", "https"}
                or url.hostname not in hosts
                or url.username
                or url.password
                or url.query
                or url.fragment
                or url.path not in {"", "/"}
                or url.port == 0
                or not self.qdrant_api_key.get_secret_value()
            ):
                raise ValueError("Vector service requires a private URL and authentication.")
        return self

    @property
    def api_base_url(self):
        host = f"[{self.api_host}]" if ":" in self.api_host else self.api_host
        return self.api_url.rstrip("/") or f"http://{host}:{self.api_port}"

    @property
    def ui_base_url(self):
        host = f"[{self.ui_host}]" if ":" in self.ui_host else self.ui_host
        return f"http://{host}:{self.ui_port}"

    @property
    def llm_configured(self):
        return bool(self.openai_api_key.get_secret_value() and self.llm_model)


_private_values = set()
_logging_protected = False


def protect_logs(settings):
    """Redact configured credentials/contact from logging messages and tracebacks."""
    global _logging_protected
    for field in (
        settings.sec_user_agent,
        settings.openai_api_key,
        settings.llama_cloud_api_key,
        settings.qdrant_api_key,
    ):
        value = field.get_secret_value()
        if value:
            _private_values.add(value)
    _private_values.update(re.findall(r"\S+@\S+\.\S+", settings.sec_user_agent.get_secret_value()))
    if _logging_protected:
        return
    previous = logging.getLogRecordFactory()

    def private_record(*args, **kwargs):
        record = previous(*args, **kwargs)
        record.msg = redact(record.getMessage())
        record.args = ()
        if record.exc_info:
            record.exc_text = redact("".join(traceback.format_exception(*record.exc_info)))
            record.exc_info = None
        if record.stack_info:
            record.stack_info = redact(record.stack_info)
        return record

    logging.setLogRecordFactory(private_record)
    _logging_protected = True


def redact(text):
    for value in sorted(_private_values, key=len, reverse=True):
        text = text.replace(value, "[redacted]")
    return text


def get_settings():
    selected = os.getenv("FINSIGHT_ENV_FILE")
    path = PROJECT_ROOT / (selected or ".env")
    values = read_env(path) if selected or path.exists() else {}
    values.update({key: os.environ[key] for key in ENV_FIELDS if key in os.environ})
    fields = {ENV_FIELDS[key]: value for key, value in values.items()}
    for name in ("sec_user_agent", "qdrant_api_key"):
        secret_file = fields.get(name + "_file")
        if secret_file:
            if fields.get(name):
                raise ConfigError("Use either a secret value or its file, not both.")
            try:
                value = Path(secret_file).read_text().strip()
                if not value or len(value) > 16384:
                    raise ValueError
            except (OSError, ValueError):
                raise ConfigError("Required secret file is missing or invalid.") from None
            fields[name] = value
    # Resolve relative storage paths against the project, independent of the caller's cwd.
    storage = fields.get("data_dir", "data")
    if not storage.strip():
        raise ConfigError("FINSIGHT_DATA_DIR must not be blank.")
    fields["data_dir"] = (PROJECT_ROOT / Path(storage).expanduser()).resolve()
    if fields["data_dir"].is_relative_to(PROJECT_ROOT) and not fields["data_dir"].is_relative_to(
        PROJECT_ROOT / "data"
    ):
        raise ConfigError("Store runtime data under ignored data/ or outside the repository.")
    try:
        settings = Settings(**fields)
    except ValueError:
        raise ConfigError("Invalid environment configuration; check names and formats.") from None
    protect_logs(settings)
    return settings


def data_path(relative):
    return get_settings().data_dir / relative
