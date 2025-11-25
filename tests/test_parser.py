"""Tests for configuration parser."""

import pytest
from pathlib import Path
import tempfile
import yaml

from mcp_builder.parser import parse_config, ConfigParseError


def write_yaml(content: dict, path: Path) -> None:
    """Helper to write YAML content to a file."""
    with open(path, 'w') as f:
        yaml.dump(content, f)


class TestParseConfig:
    """Tests for parse_config function."""

    def test_valid_minimal_config(self, tmp_path):
        """Test parsing a minimal valid configuration."""
        config_path = tmp_path / "config.yaml"
        write_yaml({
            "server": {
                "name": "test_mcp",
                "description": "Test server"
            },
            "tools": [{
                "id": "test_tool",
                "type": "python_inline",
                "name": "test_tool",
                "description": "A test tool",
                "code": "return 42"
            }]
        }, config_path)

        config = parse_config(config_path)

        assert config.server.name == "test_mcp"
        assert len(config.tools) == 1
        assert config.tools[0].id == "test_tool"

    def test_invalid_server_name(self, tmp_path):
        """Test that invalid server names are rejected."""
        config_path = tmp_path / "config.yaml"
        write_yaml({
            "server": {
                "name": "InvalidName",  # Should be lowercase_mcp
                "description": "Test"
            },
            "tools": []
        }, config_path)

        with pytest.raises(ConfigParseError) as exc_info:
            parse_config(config_path)

        assert "name" in str(exc_info.value).lower()

    def test_missing_code_for_python_inline(self, tmp_path):
        """Test that python_inline tools require code field."""
        config_path = tmp_path / "config.yaml"
        write_yaml({
            "server": {
                "name": "test_mcp",
                "description": "Test"
            },
            "tools": [{
                "id": "test_tool",
                "type": "python_inline",
                "name": "test_tool",
                "description": "Missing code"
                # No code field!
            }]
        }, config_path)

        with pytest.raises(ConfigParseError) as exc_info:
            parse_config(config_path)

        assert "code" in str(exc_info.value).lower()

    def test_duplicate_tool_ids(self, tmp_path):
        """Test that duplicate tool IDs are rejected."""
        config_path = tmp_path / "config.yaml"
        write_yaml({
            "server": {
                "name": "test_mcp",
                "description": "Test"
            },
            "tools": [
                {
                    "id": "same_id",
                    "type": "python_inline",
                    "name": "tool1",
                    "description": "First",
                    "code": "return 1"
                },
                {
                    "id": "same_id",
                    "type": "python_inline",
                    "name": "tool2",
                    "description": "Second",
                    "code": "return 2"
                }
            ]
        }, config_path)

        with pytest.raises(ConfigParseError) as exc_info:
            parse_config(config_path)

        assert "duplicate" in str(exc_info.value).lower()

    def test_file_not_found(self, tmp_path):
        """Test error when config file doesn't exist."""
        with pytest.raises(ConfigParseError) as exc_info:
            parse_config(tmp_path / "nonexistent.yaml")

        assert "not found" in str(exc_info.value).lower()
