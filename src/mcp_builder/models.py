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
