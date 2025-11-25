"""CLI interface for MCP Builder."""

from pathlib import Path
import sys
import time
import subprocess
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm

from .parser import parse_config, ConfigParseError
from .codegen import generate_server
from .templates import get_template, list_templates, get_template_description

app = typer.Typer(
    name="mcp-builder",
    help="Generate MCP servers from YAML configuration files.",
    add_completion=False,
)
console = Console()


@app.command()
def init(
    output: Path = typer.Option(
        Path("mcp_config.yaml"),
        "--output", "-o",
        help="Output path for the configuration file",
    ),
) -> None:
    """
    Interactive wizard to create a new MCP configuration file.

    Example:
        mcp-builder init
        mcp-builder init -o my_server.yaml
    """
    console.print(Panel(
        "[bold]MCP Builder - Configuration Wizard[/bold]\n\n"
        "This wizard will help you create a new MCP server configuration.\n"
        "Answer the prompts below to get started.",
        border_style="blue",
    ))
    console.print()

    # Server configuration
    console.print("[bold cyan]Server Configuration[/bold cyan]")
    server_name = Prompt.ask(
        "  Server name (must end with _mcp)",
        default="my_tools_mcp"
    )
    if not server_name.endswith("_mcp"):
        server_name = f"{server_name}_mcp"

    server_description = Prompt.ask(
        "  Server description",
        default="My custom MCP tools"
    )

    # Tools
    console.print()
    console.print("[bold cyan]Tools[/bold cyan]")
    tools = []

    while True:
        add_tool = Confirm.ask("  Add a tool?", default=len(tools) == 0)
        if not add_tool:
            break

        console.print()
        tool_id = Prompt.ask("    Tool ID (snake_case)", default=f"tool_{len(tools) + 1}")
        tool_name = Prompt.ask("    Tool name", default=tool_id)
        tool_description = Prompt.ask("    Tool description", default=f"Description for {tool_name}")

        tool_type = Prompt.ask(
            "    Tool type",
            choices=["python_inline", "http"],
            default="python_inline"
        )

        tool_config = {
            "id": tool_id,
            "type": tool_type,
            "name": tool_name,
            "description": tool_description,
        }

        if tool_type == "python_inline":
            console.print("    [dim]Enter your Python code (single line, use semicolons for multiple statements):[/dim]")
            code = Prompt.ask("    Code", default="return 'Hello!'")
            tool_config["code"] = code
        else:
            url = Prompt.ask("    API URL", default="https://api.example.com/endpoint")
            method = Prompt.ask("    HTTP method", choices=["GET", "POST", "PUT", "DELETE"], default="GET")
            tool_config["http"] = {
                "method": method,
                "url": url,
            }

        tools.append(tool_config)
        console.print(f"    [green]✓[/green] Tool '{tool_name}' added")
        console.print()

    if not tools:
        console.print("[yellow]Warning: No tools defined. Adding a sample tool.[/yellow]")
        tools.append({
            "id": "hello",
            "type": "python_inline",
            "name": "hello",
            "description": "Say hello",
            "code": "return 'Hello, world!'"
        })

    # Generate YAML
    import yaml

    config = {
        "server": {
            "name": server_name,
            "description": server_description,
        },
        "tools": tools,
    }

    yaml_content = yaml.dump(config, default_flow_style=False, sort_keys=False, allow_unicode=True)

    # Write file
    output.write_text(yaml_content, encoding='utf-8')

    console.print()
    console.print(f"[green]✓[/green] Configuration saved to: [bold]{output}[/bold]")
    console.print()
    console.print(Panel(
        f"[bold]Next steps:[/bold]\n\n"
        f"1. Review and edit your config:\n"
        f"   [cyan]{output}[/cyan]\n\n"
        f"2. Generate the server:\n"
        f"   [cyan]mcp-builder build -c {output} -o server.py[/cyan]\n\n"
        f"3. Run the server:\n"
        f"   [cyan]python server.py[/cyan]",
        title="Success",
        border_style="green",
    ))


@app.command()
def new(
    template: str = typer.Argument(
        ...,
        help="Template name (use 'mcp-builder templates' to list available)",
    ),
    output: Path = typer.Option(
        None,
        "--output", "-o",
        help="Output path (defaults to {template}.yaml)",
    ),
) -> None:
    """
    Create a new configuration from a template.

    Example:
        mcp-builder new basic
        mcp-builder new api-wrapper -o my_api.yaml
    """
    try:
        template_content = get_template(template)
    except ValueError as e:
        console.print(f"[red]✗ Error:[/red] {e}")
        console.print("\nUse [cyan]mcp-builder templates[/cyan] to see available templates.")
        sys.exit(1)

    if output is None:
        output = Path(f"{template.replace('-', '_')}_config.yaml")

    output.write_text(template_content, encoding='utf-8')

    console.print(f"[green]✓[/green] Created configuration from template: [bold]{template}[/bold]")
    console.print(f"  Output: {output}")
    console.print()
    console.print(Panel(
        f"[bold]Next steps:[/bold]\n\n"
        f"1. Customize your config:\n"
        f"   [cyan]$EDITOR {output}[/cyan]\n\n"
        f"2. Generate the server:\n"
        f"   [cyan]mcp-builder build -c {output} -o server.py[/cyan]",
        title="Template Created",
        border_style="green",
    ))


@app.command()
def templates() -> None:
    """
    List available configuration templates.

    Example:
        mcp-builder templates
    """
    available = list_templates()

    table = Table(title="Available Templates")
    table.add_column("Name", style="cyan")
    table.add_column("Description")
    table.add_column("Command", style="dim")

    for name in sorted(available):
        description = get_template_description(name)
        table.add_row(name, description, f"mcp-builder new {name}")

    console.print(table)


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
        _print_error_suggestions(e)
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
        console.print("[green]✓[/green] Configuration valid")
        console.print(f"  Server: [bold]{mcp_config.server.name}[/bold]")
        console.print(f"  Tools: {len(mcp_config.tools)}")
        for tool in mcp_config.tools:
            console.print(f"    • {tool.name} ({tool.type})")
    except ConfigParseError as e:
        console.print(f"[red]✗ Invalid configuration:[/red] {e.message}")
        for detail in e.details:
            console.print(f"  [red]•[/red] {detail}")
        _print_error_suggestions(e)
        sys.exit(1)


@app.command()
def serve(
    config: Path = typer.Option(
        ...,
        "--config", "-c",
        help="Path to YAML configuration file",
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
    ),
    watch: bool = typer.Option(
        False,
        "--watch", "-w",
        help="Watch for config changes and auto-reload",
    ),
    output: Path = typer.Option(
        Path(".mcp_server_temp.py"),
        "--output", "-o",
        help="Temporary file for generated server",
    ),
) -> None:
    """
    Generate and run an MCP server directly.

    Example:
        mcp-builder serve -c config.yaml
        mcp-builder serve -c config.yaml --watch
    """
    try:
        mcp_config = parse_config(config)
        code = generate_server(mcp_config)
        output.write_text(code, encoding='utf-8')

        console.print(f"[green]✓[/green] Server generated: {mcp_config.server.name}")
        console.print(f"  Tools: {len(mcp_config.tools)}")

        if watch:
            console.print("[blue]Watching for changes... (Ctrl+C to stop)[/blue]")
            _serve_with_watch(config, output)
        else:
            console.print("[blue]Starting server... (Ctrl+C to stop)[/blue]")
            console.print()
            _run_server(output)

    except ConfigParseError as e:
        console.print(f"[red]✗ Configuration error:[/red] {e.message}")
        for detail in e.details:
            console.print(f"  [red]•[/red] {detail}")
        sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n[yellow]Server stopped.[/yellow]")
    finally:
        # Cleanup temp file
        if output.exists() and output.name.startswith(".mcp_server_temp"):
            output.unlink()


@app.command()
def test(
    config: Path = typer.Option(
        ...,
        "--config", "-c",
        help="Path to YAML configuration file",
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
    ),
    tool: Optional[str] = typer.Option(
        None,
        "--tool", "-t",
        help="Test a specific tool by ID",
    ),
) -> None:
    """
    Test that a configuration generates valid, importable code.

    Example:
        mcp-builder test -c config.yaml
        mcp-builder test -c config.yaml --tool add_numbers
    """
    import ast
    import tempfile

    try:
        # Parse config
        mcp_config = parse_config(config)
        console.print("[green]✓[/green] Configuration valid")

        # Generate code
        code = generate_server(mcp_config)

        # Syntax check
        try:
            ast.parse(code)
            console.print("[green]✓[/green] Generated code has valid Python syntax")
        except SyntaxError as e:
            console.print(f"[red]✗[/red] Syntax error in generated code: {e}")
            sys.exit(1)

        # Import check
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            temp_path = f.name

        try:
            # Try importing the module
            import importlib.util
            spec = importlib.util.spec_from_file_location("test_server", temp_path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                console.print("[green]✓[/green] Generated code imports successfully")

                # Check tools are registered
                if hasattr(module, 'mcp'):
                    tools_registered = list(module.mcp._tool_manager._tools.keys())
                    console.print(f"[green]✓[/green] {len(tools_registered)} tool(s) registered")

                    if tool:
                        if tool in tools_registered:
                            console.print(f"[green]✓[/green] Tool '{tool}' found")
                        else:
                            console.print(f"[red]✗[/red] Tool '{tool}' not found")
                            console.print(f"  Available tools: {', '.join(tools_registered)}")
                            sys.exit(1)
                    else:
                        for t in tools_registered:
                            console.print(f"    • {t}")

        except Exception as e:
            console.print(f"[red]✗[/red] Import error: {e}")
            sys.exit(1)
        finally:
            Path(temp_path).unlink()

        console.print()
        console.print("[green]All tests passed![/green]")

    except ConfigParseError as e:
        console.print(f"[red]✗ Configuration error:[/red] {e.message}")
        for detail in e.details:
            console.print(f"  [red]•[/red] {detail}")
        sys.exit(1)


def _run_server(server_path: Path) -> None:
    """Run the MCP server."""
    python_executable = sys.executable
    subprocess.run([python_executable, str(server_path)])


def _serve_with_watch(config: Path, output: Path) -> None:
    """Run server with file watching for auto-reload."""
    last_mtime = config.stat().st_mtime
    process = None

    def start_server():
        nonlocal process
        mcp_config = parse_config(config)
        code = generate_server(mcp_config)
        output.write_text(code, encoding='utf-8')
        process = subprocess.Popen([sys.executable, str(output)])
        return process

    try:
        process = start_server()

        while True:
            time.sleep(1)
            current_mtime = config.stat().st_mtime

            if current_mtime != last_mtime:
                console.print("[yellow]Config changed, reloading...[/yellow]")
                last_mtime = current_mtime

                if process:
                    process.terminate()
                    process.wait()

                try:
                    process = start_server()
                    console.print("[green]✓[/green] Server reloaded")
                except ConfigParseError as e:
                    console.print(f"[red]✗ Reload failed:[/red] {e.message}")

    except KeyboardInterrupt:
        if process:
            process.terminate()
            process.wait()
        raise


def _print_error_suggestions(error: ConfigParseError) -> None:
    """Print helpful suggestions based on error type."""
    error_text = str(error).lower()

    suggestions = []

    if "server" in error_text and "name" in error_text:
        suggestions.append("Server name must be lowercase and end with '_mcp' (e.g., 'my_tools_mcp')")

    if "tool" in error_text and "id" in error_text:
        suggestions.append("Tool IDs must be snake_case (e.g., 'my_tool' not 'myTool')")

    if "code" in error_text and "python_inline" in error_text:
        suggestions.append("python_inline tools require a 'code' field with your function body")

    if "http" in error_text:
        suggestions.append("http tools require an 'http' block with 'method' and 'url'")

    if "type" in error_text:
        suggestions.append("Valid tool types are: 'python_inline' or 'http'")

    if "duplicate" in error_text:
        suggestions.append("Each tool must have a unique 'id' field")

    if suggestions:
        console.print()
        console.print("[bold yellow]Suggestions:[/bold yellow]")
        for suggestion in suggestions:
            console.print(f"  [yellow]→[/yellow] {suggestion}")


def main() -> None:
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
