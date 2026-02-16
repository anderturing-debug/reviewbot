"""reviewbot CLI entry point."""

from __future__ import annotations

import click

from reviewbot import __version__
from reviewbot.config import load_config, save_config
from reviewbot.output import print_info, print_success


@click.group()
@click.version_option(version=__version__, prog_name="reviewbot")
def cli() -> None:
    """🤖 AI code reviews that actually understand your codebase."""
    pass


@cli.group("config")
def config_group() -> None:
    """Manage reviewbot configuration."""
    pass


@config_group.command("set")
@click.argument("key")
@click.argument("value")
@click.option("--api-key", help="API key for the provider")
@click.option("--model", help="Model to use")
@click.option("--base-url", help="Custom API base URL")
def config_set(key: str, value: str, api_key: str | None, model: str | None, base_url: str | None) -> None:
    """Set a configuration value. Example: reviewbot config set provider anthropic --api-key sk-..."""
    config = load_config()

    if key == "provider":
        config.provider.name = value
        if api_key:
            config.provider.api_key = api_key
        if model:
            config.provider.model = model
        if base_url:
            config.provider.base_url = base_url
    elif key == "severity_threshold":
        config.severity_threshold = value
    elif key == "max_file_size":
        config.max_file_size = int(value)
    else:
        click.echo(f"Unknown config key: {key}", err=True)
        raise SystemExit(1)

    save_config(config)
    print_success(f"Config updated: {key} = {value}")


@config_group.command("show")
def config_show() -> None:
    """Show current configuration."""
    config = load_config()
    data = config.to_dict()
    # Mask API key
    if data["provider"]["api_key"]:
        key = data["provider"]["api_key"]
        data["provider"]["api_key"] = key[:8] + "..." + key[-4:] if len(key) > 12 else "***"

    import yaml
    click.echo(yaml.dump(data, default_flow_style=False, sort_keys=False))


# Register commands
from reviewbot.commands.review import review_command
from reviewbot.commands.diff import diff_command
from reviewbot.commands.pr import pr_command
from reviewbot.commands.explain import explain_command
from reviewbot.commands.suggest import suggest_command
from reviewbot.commands.rules import rules_command

cli.add_command(review_command)
cli.add_command(diff_command)
cli.add_command(pr_command)
cli.add_command(explain_command)
cli.add_command(suggest_command)
cli.add_command(rules_command)


if __name__ == "__main__":
    cli()
