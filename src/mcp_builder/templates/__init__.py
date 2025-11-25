"""Built-in configuration templates for MCP Builder."""

from pathlib import Path

TEMPLATES_DIR = Path(__file__).parent


def get_template(name: str) -> str:
    """Get template content by name."""
    template_file = TEMPLATES_DIR / f"{name}.yaml"
    if not template_file.exists():
        available = list_templates()
        raise ValueError(
            f"Template '{name}' not found. Available templates: {', '.join(available)}"
        )
    return template_file.read_text()


def list_templates() -> list[str]:
    """List all available template names."""
    return [f.stem for f in TEMPLATES_DIR.glob("*.yaml")]


def get_template_description(name: str) -> str:
    """Get a short description of a template."""
    descriptions = {
        "basic": "Simple Python inline tools for getting started",
        "api-wrapper": "REST API integration with authentication",
        "database": "Database query tools with connection pooling",
        "file-ops": "File and directory operations",
        "web-scraper": "Web scraping with CSS selectors",
    }
    return descriptions.get(name, "No description available")
