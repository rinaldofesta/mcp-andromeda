"""YAML configuration parser for MCP Builder."""

from pathlib import Path
from typing import Union
import yaml
from pydantic import ValidationError

from .models import MCPConfig


class ConfigParseError(Exception):
    """Raised when configuration parsing fails."""

    def __init__(self, message: str, details: list[str] | None = None):
        self.message = message
        self.details = details or []
        super().__init__(self.message)

    def __str__(self) -> str:
        if self.details:
            detail_str = "\n  - ".join(self.details)
            return f"{self.message}\n  - {detail_str}"
        return self.message


def parse_config(path: Union[str, Path]) -> MCPConfig:
    """
    Parse and validate a YAML configuration file.

    Args:
        path: Path to the YAML configuration file

    Returns:
        Validated MCPConfig object

    Raises:
        ConfigParseError: If file cannot be read or validation fails
    """
    path = Path(path)

    # Check file exists
    if not path.exists():
        raise ConfigParseError(f"Configuration file not found: {path}")

    if not path.is_file():
        raise ConfigParseError(f"Path is not a file: {path}")

    # Read YAML
    try:
        with open(path, 'r', encoding='utf-8') as f:
            raw_config = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ConfigParseError(f"Invalid YAML syntax in {path}", [str(e)])

    if raw_config is None:
        raise ConfigParseError(f"Configuration file is empty: {path}")

    if not isinstance(raw_config, dict):
        raise ConfigParseError(
            f"Configuration must be a YAML mapping, got {type(raw_config).__name__}"
        )

    # Validate with Pydantic
    try:
        config = MCPConfig.model_validate(raw_config)
    except ValidationError as e:
        errors = []
        for error in e.errors():
            loc = " -> ".join(str(x) for x in error['loc'])
            msg = error['msg']
            errors.append(f"{loc}: {msg}")
        raise ConfigParseError(f"Configuration validation failed for {path}", errors)

    return config


def validate_config(path: Union[str, Path]) -> tuple[bool, list[str]]:
    """
    Validate a configuration file without returning the config.

    Args:
        path: Path to the YAML configuration file

    Returns:
        Tuple of (is_valid, error_messages)
    """
    try:
        parse_config(path)
        return True, []
    except ConfigParseError as e:
        return False, [e.message] + e.details
