# MCP Builder v0.5 – Development Specification

## Project Overview

Build a CLI tool that generates production-quality MCP (Model Context Protocol) servers from YAML configuration files. The generated servers use FastMCP and follow official MCP Python SDK patterns.

**Goal**: Allow developers to define MCP tools declaratively and generate working FastMCP servers without writing boilerplate.

---

## Tech Stack

- **Python 3.11+**
- **FastMCP** (from `mcp.server.fastmcp import FastMCP`)
- **Pydantic v2** for config and input validation
- **Typer** for CLI
- **httpx** for async HTTP calls
- **PyYAML** for config parsing
- **pytest** for testing

---

## Project Structure

```
mcp-builder/
├── pyproject.toml
├── README.md
├── src/
│   └── mcp_builder/
│       ├── __init__.py
│       ├── __main__.py          # Entry: python -m mcp_builder
│       ├── cli.py               # Typer CLI
│       ├── models.py            # Pydantic config models
│       ├── parser.py            # YAML parsing + validation
│       ├── codegen.py           # Python code generation
│       └── templates.py         # String templates for code blocks
├── tests/
│   ├── __init__.py
│   ├── test_parser.py
│   ├── test_codegen.py
│   └── fixtures/
│       ├── valid_config.yaml
│       └── invalid_config.yaml
└── examples/
    ├── basic_tools.yaml
    └── http_tools.yaml
```

---

## Step 1: Create pyproject.toml

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "mcp-builder"
version = "0.5.0"
description = "Generate MCP servers from YAML configuration"
requires-python = ">=3.11"
dependencies = [
    "mcp>=1.0.0",
    "pydantic>=2.0",
    "pyyaml>=6.0",
    "typer>=0.9.0",
    "httpx>=0.25.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0",
    "pytest-asyncio>=0.21",
    "ruff>=0.1.0",
]

[project.scripts]
mcp-builder = "mcp_builder.cli:app"

[tool.hatch.build.targets.wheel]
packages = ["src/mcp_builder"]
```

---

## Step 2: Implement models.py

This defines the Pydantic models for parsing and validating YAML configuration.

```python
# src/mcp_builder/models.py
"""Pydantic models for MCP Builder configuration."""

from enum import Enum
from typing import Optional, Literal, Any
from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict


class HttpMethod(str, Enum):
    """Supported HTTP methods for http tools."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"


class ParamSchema(BaseModel):
    """Schema for a single parameter in a tool's input."""
    model_config = ConfigDict(extra='forbid')
    
    type: str = Field(
        ..., 
        description="Python type hint: str, int, float, bool, Optional[str], list[str], dict, etc."
    )
    description: str = Field(..., description="Human-readable description of the parameter")
    required: bool = Field(default=True, description="Whether this parameter is required")
    default: Optional[Any] = Field(default=None, description="Default value if not required")
    
    @field_validator('type')
    @classmethod
    def validate_type(cls, v: str) -> str:
        """Validate that type is a recognized Python type."""
        valid_base_types = {'str', 'int', 'float', 'bool', 'dict', 'list', 'Any'}
        valid_patterns = ['Optional[', 'list[', 'List[', 'dict[', 'Dict[']
        
        # Check if it's a base type
        if v in valid_base_types:
            return v
        
        # Check if it starts with a valid pattern
        if any(v.startswith(p) for p in valid_patterns):
            return v
        
        raise ValueError(
            f"Type '{v}' not recognized. Use Python types: str, int, float, bool, "
            f"Optional[str], list[str], dict, etc."
        )
        return v


class ToolAnnotations(BaseModel):
    """MCP tool annotations for client hints."""
    model_config = ConfigDict(extra='forbid')
    
    readOnlyHint: bool = Field(
        default=False, 
        description="Tool does not modify its environment"
    )
    destructiveHint: bool = Field(
        default=True, 
        description="Tool may perform destructive updates"
    )
    idempotentHint: bool = Field(
        default=False, 
        description="Repeated calls with same args have no additional effect"
    )
    openWorldHint: bool = Field(
        default=True, 
        description="Tool interacts with external entities"
    )


class HttpConfig(BaseModel):
    """Configuration for HTTP-based tools."""
    model_config = ConfigDict(extra='forbid')
    
    method: HttpMethod = Field(..., description="HTTP method")
    url: str = Field(..., description="Target URL (supports ${ENV_VAR} substitution)")
    headers: Optional[dict[str, str]] = Field(
        default=None, 
        description="HTTP headers (supports ${ENV_VAR} substitution)"
    )
    query_params: Optional[dict[str, ParamSchema]] = Field(
        default=None, 
        description="Query parameters schema"
    )
    body_params: Optional[dict[str, ParamSchema]] = Field(
        default=None, 
        description="Request body parameters schema (for POST/PUT/PATCH)"
    )
    timeout: float = Field(default=30.0, description="Request timeout in seconds")


class ToolConfig(BaseModel):
    """Configuration for a single MCP tool."""
    model_config = ConfigDict(extra='forbid')
    
    id: str = Field(
        ..., 
        pattern=r'^[a-z][a-z0-9_]*$',
        description="Unique tool identifier in snake_case"
    )
    type: Literal["python_inline", "http"] = Field(
        ..., 
        description="Tool type: python_inline or http"
    )
    name: str = Field(..., description="Tool name exposed to MCP clients")
    description: str = Field(..., description="Tool description for MCP clients")
    annotations: ToolAnnotations = Field(
        default_factory=ToolAnnotations,
        description="MCP tool annotations"
    )
    input: Optional[dict[str, ParamSchema]] = Field(
        default=None, 
        description="Input parameters schema"
    )
    output_type: str = Field(
        default="str", 
        description="Return type hint"
    )
    
    # For python_inline type
    code: Optional[str] = Field(
        default=None, 
        description="Python code body (for python_inline type)"
    )
    
    # For http type
    http: Optional[HttpConfig] = Field(
        default=None, 
        description="HTTP configuration (for http type)"
    )
    
    @model_validator(mode='after')
    def validate_tool_type_fields(self):
        """Ensure required fields are present based on tool type."""
        if self.type == 'python_inline' and not self.code:
            raise ValueError(
                f"Tool '{self.id}' is type python_inline but missing 'code' field. "
                f"Add a code block with your function body."
            )
        if self.type == 'http' and not self.http:
            raise ValueError(
                f"Tool '{self.id}' is type http but missing 'http' configuration. "
                f"Add an http block with method, url, and optional parameters."
            )
        return self


class EnvVar(BaseModel):
    """Environment variable definition."""
    model_config = ConfigDict(extra='forbid')
    
    name: str = Field(
        ..., 
        pattern=r'^[A-Z][A-Z0-9_]*$',
        description="Environment variable name in UPPER_SNAKE_CASE"
    )
    description: str = Field(..., description="Description of what this variable is for")
    required: bool = Field(default=False, description="Whether this variable must be set")


class ServerConfig(BaseModel):
    """MCP server configuration."""
    model_config = ConfigDict(extra='forbid')
    
    name: str = Field(
        ..., 
        pattern=r'^[a-z][a-z0-9_]*_mcp$',
        description="Server name in format {service}_mcp"
    )
    description: str = Field(..., description="Server description")


class MCPConfig(BaseModel):
    """Root configuration model for MCP Builder."""
    model_config = ConfigDict(extra='forbid')
    
    server: ServerConfig = Field(..., description="Server configuration")
    env: Optional[list[EnvVar]] = Field(
        default=None, 
        description="Environment variables used by tools"
    )
    tools: list[ToolConfig] = Field(..., description="List of tools to generate")
    
    @field_validator('tools')
    @classmethod
    def validate_unique_tool_ids(cls, v: list[ToolConfig]) -> list[ToolConfig]:
        """Ensure all tool IDs are unique."""
        ids = [tool.id for tool in v]
        duplicates = [id for id in ids if ids.count(id) > 1]
        if duplicates:
            raise ValueError(f"Duplicate tool IDs found: {set(duplicates)}")
        return v
```

---

## Step 3: Implement parser.py

```python
# src/mcp_builder/parser.py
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
```

---

## Step 4: Implement codegen.py

```python
# src/mcp_builder/codegen.py
"""Code generation for MCP servers."""

import re
from textwrap import indent, dedent
from typing import Optional

from .models import MCPConfig, ToolConfig, ParamSchema, HttpConfig


def _type_to_python(type_str: str) -> str:
    """Convert config type string to Python type annotation."""
    # Handle Optional types
    if type_str.startswith('Optional['):
        return type_str
    
    # Handle list types
    if type_str.startswith('list[') or type_str.startswith('List['):
        return type_str
    
    # Handle dict types
    if type_str.startswith('dict[') or type_str.startswith('Dict['):
        return type_str
    
    # Base types
    type_map = {
        'str': 'str',
        'int': 'int',
        'float': 'float',
        'bool': 'bool',
        'dict': 'dict',
        'list': 'list',
        'Any': 'Any',
    }
    return type_map.get(type_str, type_str)


def _generate_pydantic_field(name: str, schema: ParamSchema) -> str:
    """Generate a Pydantic Field definition."""
    python_type = _type_to_python(schema.type)
    
    # Handle optional types
    if not schema.required:
        if not python_type.startswith('Optional['):
            python_type = f"Optional[{python_type}]"
    
    # Build Field arguments
    field_args = []
    
    if schema.required:
        field_args.append("...")
    elif schema.default is not None:
        if isinstance(schema.default, str):
            field_args.append(f'default="{schema.default}"')
        else:
            field_args.append(f"default={schema.default}")
    else:
        field_args.append("default=None")
    
    field_args.append(f'description="{schema.description}"')
    
    return f"    {name}: {python_type} = Field({', '.join(field_args)})"


def _generate_input_model(tool: ToolConfig) -> str:
    """Generate Pydantic input model for a tool."""
    class_name = ''.join(word.capitalize() for word in tool.id.split('_')) + 'Input'
    
    lines = [
        f"class {class_name}(BaseModel):",
        f'    """Input model for {tool.name} tool."""',
        "    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')",
        "",
    ]
    
    if tool.input:
        for param_name, param_schema in tool.input.items():
            lines.append(_generate_pydantic_field(param_name, param_schema))
    else:
        lines.append("    pass")
    
    return "\n".join(lines)


def _generate_python_inline_tool(tool: ToolConfig) -> str:
    """Generate code for a python_inline tool."""
    class_name = ''.join(word.capitalize() for word in tool.id.split('_')) + 'Input'
    output_type = _type_to_python(tool.output_type)
    
    # Build the tool decorator
    annotations = tool.annotations
    decorator = f'''@mcp.tool(
    name="{tool.name}",
    annotations={{
        "readOnlyHint": {annotations.readOnlyHint},
        "destructiveHint": {annotations.destructiveHint},
        "idempotentHint": {annotations.idempotentHint},
        "openWorldHint": {annotations.openWorldHint},
    }}
)'''
    
    # Build function signature
    if tool.input:
        signature = f"async def {tool.id}(params: {class_name}) -> {output_type}:"
        # Extract params at start of function
        param_extraction = "\n".join(
            f"    {name} = params.{name}" for name in tool.input.keys()
        )
    else:
        signature = f"async def {tool.id}() -> {output_type}:"
        param_extraction = ""
    
    # Build docstring
    docstring = f'    """{tool.description}"""'
    
    # Process the code - ensure proper indentation
    code_body = tool.code.strip() if tool.code else "pass"
    # Indent the code body
    indented_code = indent(code_body, "    ")
    
    parts = [decorator, signature, docstring]
    if param_extraction:
        parts.append(param_extraction)
    parts.append(indented_code)
    
    return "\n".join(parts)


def _generate_http_tool(tool: ToolConfig, env_vars: list[str]) -> str:
    """Generate code for an http tool."""
    http = tool.http
    if not http:
        raise ValueError(f"Tool {tool.id} is http type but missing http config")
    
    class_name = ''.join(word.capitalize() for word in tool.id.split('_')) + 'Input'
    output_type = _type_to_python(tool.output_type)
    
    # Build the tool decorator
    annotations = tool.annotations
    decorator = f'''@mcp.tool(
    name="{tool.name}",
    annotations={{
        "readOnlyHint": {annotations.readOnlyHint},
        "destructiveHint": {annotations.destructiveHint},
        "idempotentHint": {annotations.idempotentHint},
        "openWorldHint": {annotations.openWorldHint},
    }}
)'''
    
    # Determine if we need params
    has_params = bool(http.query_params or http.body_params)
    
    if has_params:
        signature = f"async def {tool.id}(params: {class_name}) -> {output_type}:"
    else:
        signature = f"async def {tool.id}() -> {output_type}:"
    
    docstring = f'    """{tool.description}"""'
    
    # Build the function body
    body_lines = []
    
    # URL - handle env var substitution
    url = http.url
    for var in env_vars:
        url = url.replace(f"${{{var}}}", f"' + str({var} or '') + '")
    if "' + str(" in url:
        body_lines.append(f"    url = '{url}'")
    else:
        body_lines.append(f'    url = "{url}"')
    
    # Headers
    body_lines.append("    headers = {}")
    if http.headers:
        for header_name, header_value in http.headers.items():
            # Handle env var substitution in headers
            value = header_value
            for var in env_vars:
                if f"${{{var}}}" in value:
                    value = value.replace(f"${{{var}}}", f"{{str({var} or '')}}")
                    body_lines.append(f'    if {var}:')
                    body_lines.append(f'        headers["{header_name}"] = f"{value}"')
                    break
            else:
                body_lines.append(f'    headers["{header_name}"] = "{header_value}"')
    
    # Query params
    if http.query_params:
        body_lines.append("    query_params = {}")
        for param_name in http.query_params.keys():
            body_lines.append(f"    if params.{param_name} is not None:")
            body_lines.append(f'        query_params["{param_name}"] = params.{param_name}')
    
    # Body params
    if http.body_params:
        body_lines.append("    body = {}")
        for param_name, param_schema in http.body_params.items():
            if param_schema.required:
                body_lines.append(f'    body["{param_name}"] = params.{param_name}')
            else:
                body_lines.append(f"    if params.{param_name} is not None:")
                body_lines.append(f'        body["{param_name}"] = params.{param_name}')
    
    # HTTP call
    body_lines.append("")
    body_lines.append(f"    async with httpx.AsyncClient(timeout={http.timeout}) as client:")
    
    method = http.method.value.lower()
    call_args = ["url", "headers=headers"]
    
    if http.query_params:
        call_args.append("params=query_params")
    
    if http.body_params and method in ('post', 'put', 'patch'):
        call_args.append("json=body")
    
    body_lines.append(f"        response = await client.{method}({', '.join(call_args)})")
    body_lines.append("        response.raise_for_status()")
    body_lines.append("        return response.json()")
    
    return "\n".join([decorator, signature, docstring] + body_lines)


def generate_server(config: MCPConfig) -> str:
    """
    Generate complete MCP server code from configuration.
    
    Args:
        config: Validated MCPConfig object
        
    Returns:
        Complete Python source code for the MCP server
    """
    env_var_names = [e.name for e in config.env] if config.env else []
    
    # Build imports
    imports = [
        '#!/usr/bin/env python3',
        '"""',
        f"Generated MCP Server: {config.server.name}",
        f"Description: {config.server.description}",
        "",
        "Generated by mcp-builder v0.5",
        '"""',
        "",
        "import os",
        "import json",
        "from typing import Optional, List, Dict, Any",
        "from mcp.server.fastmcp import FastMCP",
        "from pydantic import BaseModel, Field, ConfigDict",
        "import httpx",
        "",
    ]
    
    # Server initialization
    server_init = [
        "# Server initialization",
        f'mcp = FastMCP("{config.server.name}")',
        "",
    ]
    
    # Environment variables
    env_section = []
    if config.env:
        env_section.append("# Environment variables")
        for env_var in config.env:
            env_section.append(f'{env_var.name} = os.environ.get("{env_var.name}")')
        env_section.append("")
    
    # Generate tools
    tool_sections = []
    for tool in config.tools:
        tool_sections.append(f"# ============ Tool: {tool.id} ============")
        tool_sections.append("")
        
        # Generate input model if needed
        if tool.input or tool.type == "http":
            # For HTTP tools, combine query and body params
            if tool.type == "http" and tool.http:
                combined_input = {}
                if tool.http.query_params:
                    combined_input.update(tool.http.query_params)
                if tool.http.body_params:
                    combined_input.update(tool.http.body_params)
                if combined_input:
                    tool_with_input = tool.model_copy(update={"input": combined_input})
                    tool_sections.append(_generate_input_model(tool_with_input))
                    tool_sections.append("")
            elif tool.input:
                tool_sections.append(_generate_input_model(tool))
                tool_sections.append("")
        
        # Generate tool function
        if tool.type == "python_inline":
            tool_sections.append(_generate_python_inline_tool(tool))
        elif tool.type == "http":
            tool_sections.append(_generate_http_tool(tool, env_var_names))
        
        tool_sections.append("")
        tool_sections.append("")
    
    # Entry point
    entry_point = [
        "# ============ Server Entry Point ============",
        "",
        'if __name__ == "__main__":',
        "    mcp.run()  # stdio transport by default",
    ]
    
    # Combine all sections
    all_sections = imports + server_init + env_section + tool_sections + entry_point
    
    return "\n".join(all_sections)
```

---

## Step 5: Implement cli.py

```python
# src/mcp_builder/cli.py
"""CLI interface for MCP Builder."""

from pathlib import Path
from typing import Optional
import sys

import typer
from rich.console import Console
from rich.panel import Panel

from .parser import parse_config, ConfigParseError
from .codegen import generate_server

app = typer.Typer(
    name="mcp-builder",
    help="Generate MCP servers from YAML configuration files.",
    add_completion=False,
)
console = Console()


@app.command()
def build(
    config: Path = typer.Option(
        ...,
        "--config", "-c",
        help="Path to YAML configuration file",
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
    ),
    output: Path = typer.Option(
        Path("generated_server.py"),
        "--output", "-o",
        help="Output path for generated server file",
    ),
    validate_only: bool = typer.Option(
        False,
        "--validate-only",
        help="Only validate configuration, don't generate code",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Show detailed output",
    ),
) -> None:
    """
    Generate an MCP server from a YAML configuration file.
    
    Example:
        mcp-builder build -c config.yaml -o server.py
    """
    try:
        # Parse and validate config
        if verbose:
            console.print(f"[blue]Parsing configuration from {config}...[/blue]")
        
        mcp_config = parse_config(config)
        
        console.print(f"[green]✓[/green] Configuration valid: {len(mcp_config.tools)} tool(s) defined")
        
        if validate_only:
            console.print("[green]Validation complete.[/green]")
            return
        
        # Generate code
        if verbose:
            console.print("[blue]Generating server code...[/blue]")
        
        code = generate_server(mcp_config)
        
        # Write output
        output.write_text(code, encoding='utf-8')
        
        console.print(f"[green]✓[/green] Generated server written to: [bold]{output}[/bold]")
        console.print()
        console.print(Panel(
            f"[bold]Next steps:[/bold]\n\n"
            f"1. Run the server:\n"
            f"   [cyan]python {output}[/cyan]\n\n"
            f"2. Test with MCP Inspector:\n"
            f"   [cyan]npx @modelcontextprotocol/inspector python {output}[/cyan]",
            title="Success",
            border_style="green",
        ))
        
    except ConfigParseError as e:
        console.print(f"[red]✗ Configuration error:[/red] {e.message}")
        for detail in e.details:
            console.print(f"  [red]•[/red] {detail}")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]✗ Error:[/red] {e}")
        if verbose:
            console.print_exception()
        sys.exit(2)


@app.command()
def validate(
    config: Path = typer.Option(
        ...,
        "--config", "-c",
        help="Path to YAML configuration file",
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
    ),
) -> None:
    """
    Validate a configuration file without generating code.
    
    Example:
        mcp-builder validate -c config.yaml
    """
    try:
        mcp_config = parse_config(config)
        console.print(f"[green]✓[/green] Configuration valid")
        console.print(f"  Server: [bold]{mcp_config.server.name}[/bold]")
        console.print(f"  Tools: {len(mcp_config.tools)}")
        for tool in mcp_config.tools:
            console.print(f"    • {tool.name} ({tool.type})")
    except ConfigParseError as e:
        console.print(f"[red]✗ Invalid configuration:[/red] {e.message}")
        for detail in e.details:
            console.print(f"  [red]•[/red] {detail}")
        sys.exit(1)


def main() -> None:
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
```

---

## Step 6: Create __init__.py and __main__.py

```python
# src/mcp_builder/__init__.py
"""MCP Builder - Generate MCP servers from YAML configuration."""

__version__ = "0.5.0"

from .models import MCPConfig, ToolConfig, ServerConfig
from .parser import parse_config, ConfigParseError
from .codegen import generate_server

__all__ = [
    "MCPConfig",
    "ToolConfig", 
    "ServerConfig",
    "parse_config",
    "ConfigParseError",
    "generate_server",
]
```

```python
# src/mcp_builder/__main__.py
"""Allow running as python -m mcp_builder."""

from .cli import main

if __name__ == "__main__":
    main()
```

---

## Step 7: Create Example Configurations

### examples/basic_tools.yaml

```yaml
server:
  name: "basic_utils_mcp"
  description: "Basic utility tools for testing"

tools:
  - id: "add_numbers"
    type: "python_inline"
    name: "add_numbers"
    description: "Add two numbers together"
    annotations:
      readOnlyHint: true
      destructiveHint: false
      idempotentHint: true
      openWorldHint: false
    input:
      a:
        type: "int"
        description: "First number"
        required: true
      b:
        type: "int"
        description: "Second number"
        required: true
    output_type: "int"
    code: |
      return a + b

  - id: "reverse_string"
    type: "python_inline"
    name: "reverse_string"
    description: "Reverse a string"
    annotations:
      readOnlyHint: true
      destructiveHint: false
      idempotentHint: true
      openWorldHint: false
    input:
      text:
        type: "str"
        description: "Text to reverse"
        required: true
    output_type: "str"
    code: |
      return text[::-1]
```

### examples/http_tools.yaml

```yaml
server:
  name: "api_tools_mcp"
  description: "HTTP API wrapper tools"

env:
  - name: "API_KEY"
    description: "API key for authenticated endpoints"
    required: false

tools:
  - id: "get_posts"
    type: "http"
    name: "get_posts"
    description: "Fetch posts from JSONPlaceholder API"
    annotations:
      readOnlyHint: true
      destructiveHint: false
      idempotentHint: true
      openWorldHint: true
    http:
      method: "GET"
      url: "https://jsonplaceholder.typicode.com/posts"
      query_params:
        userId:
          type: "int"
          description: "Filter posts by user ID"
          required: false
    output_type: "list[dict]"

  - id: "get_user"
    type: "http"
    name: "get_user"
    description: "Fetch a user by ID"
    annotations:
      readOnlyHint: true
      destructiveHint: false
      idempotentHint: true
      openWorldHint: true
    http:
      method: "GET"
      url: "https://jsonplaceholder.typicode.com/users"
      query_params:
        id:
          type: "int"
          description: "User ID to fetch"
          required: true
    output_type: "list[dict]"
```

---

## Step 8: Create Tests

### tests/test_parser.py

```python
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
```

### tests/test_codegen.py

```python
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
```

---

## Step 9: Create README.md

```markdown
# MCP Builder

Generate MCP (Model Context Protocol) servers from YAML configuration files.

## Installation

```bash
pip install -e .
```

## Quick Start

1. Create a configuration file (`config.yaml`):

```yaml
server:
  name: "my_tools_mcp"
  description: "My custom MCP tools"

tools:
  - id: "greet"
    type: "python_inline"
    name: "greet"
    description: "Generate a greeting message"
    input:
      name:
        type: "str"
        description: "Name to greet"
        required: true
    output_type: "str"
    code: |
      return f"Hello, {name}!"
```

2. Generate the server:

```bash
mcp-builder build -c config.yaml -o server.py
```

3. Test with MCP Inspector:

```bash
npx @modelcontextprotocol/inspector python server.py
```

## Configuration Reference

See `examples/` directory for complete examples.

### Server Configuration

```yaml
server:
  name: "service_mcp"  # Must end with _mcp
  description: "Description of your server"
```

### Tool Types

#### Python Inline

```yaml
- id: "tool_name"
  type: "python_inline"
  name: "tool_name"
  description: "What the tool does"
  input:
    param_name:
      type: "str"
      description: "Parameter description"
      required: true
  output_type: "str"
  code: |
    return param_name.upper()
```

#### HTTP

```yaml
- id: "api_call"
  type: "http"
  name: "api_call"
  description: "Call an external API"
  http:
    method: "GET"
    url: "https://api.example.com/endpoint"
    query_params:
      id:
        type: "int"
        description: "Resource ID"
        required: true
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Lint
ruff check src/
```
```

---

## Development Order

1. **Create project structure** - Set up directories and pyproject.toml
2. **Implement models.py** - Define all Pydantic models
3. **Implement parser.py** - YAML loading and validation
4. **Implement codegen.py** - Code generation logic
5. **Implement cli.py** - Typer CLI commands
6. **Create examples** - YAML config examples
7. **Write tests** - Parser and codegen tests
8. **Create README** - Documentation

## Testing Commands

After implementation, verify with:

```bash
# Install
pip install -e ".[dev]"

# Run tests
pytest -v

# Validate example
mcp-builder validate -c examples/basic_tools.yaml

# Generate and test
mcp-builder build -c examples/basic_tools.yaml -o /tmp/server.py
python -c "import ast; ast.parse(open('/tmp/server.py').read())"

# Full integration test (requires Node.js)
npx @modelcontextprotocol/inspector python /tmp/server.py
```
