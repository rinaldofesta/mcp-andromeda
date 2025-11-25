# MCP Builder - Future Improvements

## Vision
Enable non-technical users to create MCP servers through simple YAML configuration, without needing to understand Python, async programming, or the MCP protocol internals.

---

## Phase 1: Improved User Experience

### 1.1 Interactive Configuration Wizard
- `mcp-builder init` command that guides users through creating a config
- Prompts for server name, description, and tool definitions
- Generates valid YAML automatically
- Validates input in real-time

### 1.2 Better Error Messages
- Human-readable error explanations with suggestions
- "Did you mean...?" suggestions for common typos
- Link to documentation for each error type
- Example of correct syntax alongside errors

### 1.3 Configuration Templates
- Pre-built templates for common use cases:
  - `mcp-builder new --template api-wrapper` - REST API integration
  - `mcp-builder new --template database` - Database query tools
  - `mcp-builder new --template file-ops` - File operations
  - `mcp-builder new --template web-scraper` - Web scraping tools

---

## Phase 2: No-Code Tool Types

### 2.1 Simplified HTTP Tools
Replace complex HTTP config with intuitive shortcuts:
```yaml
tools:
  - id: get_weather
    type: api
    endpoint: "https://api.weather.com/current"
    auth: bearer_token  # Auto-handles auth from env
    params:
      - city: string
```

### 2.2 Database Tools (New)
```yaml
tools:
  - id: search_products
    type: database
    connection: ${DATABASE_URL}
    query: "SELECT * FROM products WHERE name LIKE ?"
    params:
      - search_term: string
```

### 2.3 File Operation Tools (New)
```yaml
tools:
  - id: read_csv
    type: file
    operation: read_csv
    params:
      - filepath: string
      - columns: list[string]
```

### 2.4 Web Scraping Tools (New)
```yaml
tools:
  - id: scrape_page
    type: scraper
    selector: ".content"
    params:
      - url: string
```

---

## Phase 3: Visual Builder

### 3.1 Web-Based UI
- Drag-and-drop tool builder
- Visual flow editor for complex tools
- Live preview of generated code
- One-click export to YAML

### 3.2 Desktop App
- Electron-based application
- Local file management
- Integrated server testing
- Auto-reload on config changes

---

## Phase 4: Enhanced Runtime

### 4.1 Built-in Server Management
```bash
mcp-builder serve config.yaml          # Run server directly
mcp-builder serve --watch config.yaml  # Hot reload on changes
mcp-builder serve --port 8080          # Custom port
```

### 4.2 Testing Tools
```bash
mcp-builder test config.yaml           # Run all tool tests
mcp-builder test --tool add_numbers    # Test specific tool
mcp-builder mock config.yaml           # Generate mock responses
```

### 4.3 Deployment Helpers
```bash
mcp-builder deploy --docker            # Generate Dockerfile
mcp-builder deploy --systemd           # Generate systemd service
mcp-builder deploy --claude-desktop    # Configure for Claude Desktop
```

---

## Phase 5: Advanced Features

### 5.1 Tool Composition
Allow tools to call other tools:
```yaml
tools:
  - id: process_and_save
    type: composite
    steps:
      - call: fetch_data
        with: { url: "${input.url}" }
      - call: transform_data
        with: { data: "${previous.result}" }
      - call: save_to_db
        with: { record: "${previous.result}" }
```

### 5.2 Conditional Logic
```yaml
tools:
  - id: smart_search
    type: conditional
    conditions:
      - if: "${input.type} == 'user'"
        call: search_users
      - if: "${input.type} == 'product'"
        call: search_products
      - else:
        call: search_all
```

### 5.3 Built-in Caching
```yaml
tools:
  - id: expensive_api_call
    type: http
    cache:
      ttl: 300  # seconds
      key: "${params.query}"
```

### 5.4 Rate Limiting
```yaml
tools:
  - id: api_call
    type: http
    rate_limit:
      requests: 100
      per: minute
```

---

## Phase 6: Ecosystem

### 6.1 Tool Marketplace
- Share and discover community tools
- One-command installation: `mcp-builder install weather-tools`
- Version management and updates

### 6.2 Plugin System
- Custom tool types via plugins
- Community-contributed integrations
- Plugin discovery and installation

### 6.3 IDE Extensions
- VS Code extension with:
  - YAML autocomplete for MCP configs
  - Inline validation
  - Quick tool testing
  - Server management panel

---

## Implementation Priority

| Priority | Feature | Effort | Impact |
|----------|---------|--------|--------|
| 🔴 High | Interactive wizard (`init`) | Medium | High |
| 🔴 High | Better error messages | Low | High |
| 🔴 High | Config templates | Low | High |
| 🟡 Medium | Simplified HTTP tools | Medium | High |
| 🟡 Medium | `serve` command with hot reload | Medium | Medium |
| 🟡 Medium | Database tool type | High | Medium |
| 🟢 Low | Web-based visual builder | High | High |
| 🟢 Low | Tool marketplace | High | Medium |

---

## Contributing

We welcome contributions! Priority areas:
1. New tool type implementations
2. Configuration templates
3. Error message improvements
4. Documentation and tutorials

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.
