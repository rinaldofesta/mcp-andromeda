"""Code generation for MCP servers."""

from textwrap import indent

from .models import MCPConfig, ToolConfig, ParamSchema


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
