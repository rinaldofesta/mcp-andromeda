"""Tests for CLI commands."""

import pytest
from typer.testing import CliRunner
from pathlib import Path
import tempfile

from mcp_builder.cli import app

runner = CliRunner()


class TestCLICommands:
    """Tests for CLI commands."""

    def test_help(self):
        """Test that help command works."""
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "init" in result.stdout
        assert "build" in result.stdout
        assert "validate" in result.stdout

    def test_templates_command(self):
        """Test templates command lists templates."""
        result = runner.invoke(app, ["templates"])
        assert result.exit_code == 0
        assert "basic" in result.stdout
        assert "api-wrapper" in result.stdout

    def test_new_command(self, tmp_path):
        """Test new command creates config from template."""
        output = tmp_path / "test_config.yaml"
        result = runner.invoke(app, ["new", "basic", "-o", str(output)])
        assert result.exit_code == 0
        assert output.exists()
        content = output.read_text()
        assert "server:" in content

    def test_new_invalid_template(self):
        """Test new command with invalid template."""
        result = runner.invoke(app, ["new", "nonexistent"])
        assert result.exit_code == 1
        assert "not found" in result.stdout.lower()

    def test_validate_command(self, tmp_path):
        """Test validate command."""
        config = tmp_path / "config.yaml"
        config.write_text("""
server:
  name: test_mcp
  description: Test
tools:
  - id: test_tool
    type: python_inline
    name: test_tool
    description: Test tool
    code: return 42
""")
        result = runner.invoke(app, ["validate", "-c", str(config)])
        assert result.exit_code == 0
        assert "valid" in result.stdout.lower()

    def test_validate_invalid_config(self, tmp_path):
        """Test validate command with invalid config."""
        config = tmp_path / "config.yaml"
        config.write_text("""
server:
  name: InvalidName
  description: Test
tools: []
""")
        result = runner.invoke(app, ["validate", "-c", str(config)])
        assert result.exit_code == 1

    def test_build_command(self, tmp_path):
        """Test build command generates server."""
        config = tmp_path / "config.yaml"
        config.write_text("""
server:
  name: test_mcp
  description: Test
tools:
  - id: test_tool
    type: python_inline
    name: test_tool
    description: Test tool
    code: return 42
""")
        output = tmp_path / "server.py"
        result = runner.invoke(app, ["build", "-c", str(config), "-o", str(output)])
        assert result.exit_code == 0
        assert output.exists()
        content = output.read_text()
        assert "FastMCP" in content

    def test_test_command(self, tmp_path):
        """Test the test command."""
        config = tmp_path / "config.yaml"
        config.write_text("""
server:
  name: test_mcp
  description: Test
tools:
  - id: test_tool
    type: python_inline
    name: test_tool
    description: Test tool
    code: return 42
""")
        result = runner.invoke(app, ["test", "-c", str(config)])
        assert result.exit_code == 0
        assert "passed" in result.stdout.lower()
