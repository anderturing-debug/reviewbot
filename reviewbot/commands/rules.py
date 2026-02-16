"""Rules command — manage custom review rules."""

from __future__ import annotations

import click

from reviewbot.config import load_config, save_config
from reviewbot.output import print_error, print_info, print_success

from rich.console import Console
from rich.table import Table


console = Console()


@click.group("rules")
def rules_command() -> None:
    """Manage custom review rules."""
    pass


@rules_command.command("add")
@click.argument("rule")
def rules_add(rule: str) -> None:
    """Add a custom review rule."""
    config = load_config()
    if rule in config.rules:
        print_info("Rule already exists.")
        return
    config.rules.append(rule)
    save_config(config)
    print_success(f"Added rule: {rule}")


@rules_command.command("remove")
@click.argument("index", type=int)
def rules_remove(index: int) -> None:
    """Remove a rule by its index (1-based)."""
    config = load_config()
    idx = index - 1
    if idx < 0 or idx >= len(config.rules):
        print_error(f"Invalid rule index: {index}. You have {len(config.rules)} rule(s).")
        raise SystemExit(1)
    removed = config.rules.pop(idx)
    save_config(config)
    print_success(f"Removed rule: {removed}")


@rules_command.command("list")
def rules_list() -> None:
    """List all custom review rules."""
    config = load_config()
    if not config.rules:
        print_info("No custom rules configured. Add one with: reviewbot rules add \"your rule\"")
        return

    table = Table(title="Custom Review Rules", show_header=True)
    table.add_column("#", justify="right", width=4)
    table.add_column("Rule")

    for i, rule in enumerate(config.rules, 1):
        table.add_row(str(i), rule)

    console.print(table)


@rules_command.command("clear")
def rules_clear() -> None:
    """Remove all custom rules."""
    config = load_config()
    count = len(config.rules)
    config.rules.clear()
    save_config(config)
    print_success(f"Cleared {count} rule(s).")
