"""Tests for templates module."""

import pytest
from mcp_builder.templates import get_template, list_templates, get_template_description
from mcp_builder.parser import parse_config
import tempfile
from pathlib import Path


class TestTemplates:
    """Tests for template functions."""

    def test_list_templates_returns_all(self):
        """Test that list_templates returns expected templates."""
        templates = list_templates()
        assert "basic" in templates
        assert "api-wrapper" in templates
        assert "database" in templates
        assert "file-ops" in templates
        assert "web-scraper" in templates

    def test_get_template_basic(self):
        """Test that basic template can be retrieved."""
        content = get_template("basic")
        assert "server:" in content
        assert "tools:" in content
        assert "my_tools_mcp" in content

    def test_get_template_invalid(self):
        """Test that invalid template raises error."""
        with pytest.raises(ValueError) as exc_info:
            get_template("nonexistent")
        assert "not found" in str(exc_info.value).lower()

    def test_get_template_description(self):
        """Test that descriptions are returned."""
        desc = get_template_description("basic")
        assert len(desc) > 0
        assert "Python" in desc or "inline" in desc

    def test_all_templates_are_valid_configs(self):
        """Test that all templates are valid MCP configurations."""
        for template_name in list_templates():
            content = get_template(template_name)

            # Write to temp file and parse
            with tempfile.NamedTemporaryFile(
                mode='w', suffix='.yaml', delete=False
            ) as f:
                f.write(content)
                temp_path = f.name

            try:
                config = parse_config(temp_path)
                assert config.server.name.endswith("_mcp")
                assert len(config.tools) > 0
            finally:
                Path(temp_path).unlink()
