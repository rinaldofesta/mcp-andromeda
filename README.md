# MCP Builder

Generate MCP (Model Context Protocol) servers from YAML configuration files. Enable non-technical users to create powerful AI tool integrations without writing Python code.

## Features

- **Interactive Wizard** - Create configurations with guided prompts
- **Templates** - Pre-built templates for common use cases (API, database, file ops, web scraping)
- **Hot Reload** - Develop with automatic server restart on config changes
- **Validation** - Comprehensive error checking with helpful suggestions
- **Testing** - Verify generated code before deployment

## Installation

```bash
pip install -e .
```

## Quick Start

### Option 1: Interactive Wizard

```bash
mcp-builder init
```

Follow the prompts to create your first MCP server configuration.

### Option 2: Start from Template

```bash
# List available templates
mcp-builder templates

# Create from template
mcp-builder new basic -o my_server.yaml
```

### Option 3: Write Configuration Manually

Create a `config.yaml` file:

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

### Build and Run

```bash
# Validate configuration
mcp-builder validate -c config.yaml

# Generate server
mcp-builder build -c config.yaml -o server.py

# Or run directly with hot reload
mcp-builder serve -c config.yaml --watch
```

### Test with MCP Inspector

```bash
npx @modelcontextprotocol/inspector python server.py
```

## Commands

| Command | Description |
|---------|-------------|
| `init` | Interactive wizard to create a new configuration |
| `new <template>` | Create configuration from a template |
| `templates` | List available templates |
| `build -c <config>` | Generate MCP server from config |
| `validate -c <config>` | Validate configuration without generating |
| `serve -c <config>` | Build and run server (with optional `--watch`) |
| `test -c <config>` | Test that generated code is valid |

## Templates

| Template | Description |
|----------|-------------|
| `basic` | Simple Python inline tools for getting started |
| `api-wrapper` | REST API integration with authentication |
| `database` | Database query tools (SQLite) |
| `file-ops` | File and directory operations |
| `web-scraper` | Web scraping with CSS selectors |

## Configuration Reference

### Server Configuration

```yaml
server:
  name: "service_mcp"  # Must end with _mcp
  description: "Description of your server"
```

### Environment Variables

```yaml
env:
  - name: "API_KEY"
    description: "API key for authentication"
    required: false
```

### Tool Types

#### Python Inline

```yaml
- id: "tool_name"
  type: "python_inline"
  name: "tool_name"
  description: "What the tool does"
  annotations:
    readOnlyHint: true      # Tool doesn't modify environment
    destructiveHint: false  # Tool doesn't perform destructive actions
    idempotentHint: true    # Same inputs always give same result
    openWorldHint: false    # Tool doesn't access external services
  input:
    param_name:
      type: "str"           # str, int, float, bool, list, dict, Optional[str]
      description: "Parameter description"
      required: true
      default: "value"      # Optional default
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
    method: "GET"           # GET, POST, PUT, PATCH, DELETE
    url: "https://api.example.com/endpoint"
    headers:
      Authorization: "Bearer ${API_KEY}"  # Env var substitution
    query_params:
      id:
        type: "int"
        description: "Resource ID"
        required: true
    body_params:            # For POST/PUT/PATCH
      data:
        type: "dict"
        description: "Request body"
        required: true
    timeout: 30.0
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest -v

# Lint
ruff check src/

# Test a template
mcp-builder new basic && mcp-builder test -c basic_config.yaml
```

## Project Structure

```
mcp-builder/
├── src/mcp_builder/
│   ├── cli.py          # CLI commands (init, new, build, serve, test)
│   ├── models.py       # Pydantic configuration models
│   ├── parser.py       # YAML parsing and validation
│   ├── codegen.py      # Python code generation
│   └── templates/      # Built-in configuration templates
├── examples/           # Example configurations
└── tests/              # Test suite
```

## License

MIT
