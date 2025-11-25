"""Tests for code generation."""

import pytest
import ast

from mcp_builder.models import (
    MCPConfig, ServerConfig, ToolConfig, ToolAnnotations,
    ParamSchema, HttpConfig, HttpMethod
)
from mcp_builder.codegen import generate_server


def make_config(tools: list[ToolConfig]) -> MCPConfig:
    """Helper to create a config with given tools."""
    return MCPConfig(
        server=ServerConfig(name="test_mcp", description="Test server"),
        tools=tools
    )


class TestGenerateServer:
    """Tests for generate_server function."""

    def test_generated_code_is_valid_python(self):
        """Test that generated code is syntactically valid Python."""
        config = make_config([
            ToolConfig(
                id="test_tool",
                type="python_inline",
                name="test_tool",
                description="Test",
                code="return 42"
            )
        ])

        code = generate_server(config)

        # Should not raise SyntaxError
        ast.parse(code)

    def test_generated_code_has_correct_imports(self):
        """Test that generated code includes necessary imports."""
        config = make_config([
            ToolConfig(
                id="test_tool",
                type="python_inline",
                name="test_tool",
                description="Test",
                code="return 42"
            )
        ])

        code = generate_server(config)

        assert "from mcp.server.fastmcp import FastMCP" in code
        assert "from pydantic import BaseModel" in code
        assert "import httpx" in code

    def test_generated_code_creates_server(self):
        """Test that generated code creates FastMCP server."""
        config = make_config([])

        code = generate_server(config)

        assert 'mcp = FastMCP("test_mcp")' in code

    def test_tool_has_decorator(self):
        """Test that tools have @mcp.tool decorator."""
        config = make_config([
            ToolConfig(
                id="my_tool",
                type="python_inline",
                name="my_tool",
                description="Test tool",
                annotations=ToolAnnotations(
                    readOnlyHint=True,
                    destructiveHint=False,
                    idempotentHint=True,
                    openWorldHint=False
                ),
                code="return 1"
            )
        ])

        code = generate_server(config)

        assert "@mcp.tool(" in code
        assert '"readOnlyHint": True' in code

    def test_http_tool_uses_httpx(self):
        """Test that HTTP tools use httpx for requests."""
        config = make_config([
            ToolConfig(
                id="fetch_data",
                type="http",
                name="fetch_data",
                description="Fetch data",
                http=HttpConfig(
                    method=HttpMethod.GET,
                    url="https://api.example.com/data"
                )
            )
        ])

        code = generate_server(config)

        assert "async with httpx.AsyncClient" in code
        assert "await client.get" in code

    def test_pydantic_model_generated_for_inputs(self):
        """Test that Pydantic models are generated for tool inputs."""
        config = make_config([
            ToolConfig(
                id="add_numbers",
                type="python_inline",
                name="add_numbers",
                description="Add numbers",
                input={
                    "a": ParamSchema(type="int", description="First number"),
                    "b": ParamSchema(type="int", description="Second number")
                },
                code="return a + b"
            )
        ])

        code = generate_server(config)

        assert "class AddNumbersInput(BaseModel):" in code
        assert 'a: int = Field(..., description="First number")' in code
