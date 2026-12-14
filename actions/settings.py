# -*- coding: utf-8 -*-
"""Settings action — configuration overview and editing for CC Checker."""

import json
from pathlib import Path

from rich.table import Table
from rich.panel import Panel
from rich import box

from fabric.ui import console, print_info, print_warning, print_success, print_error
from config import load_config, save_config


def action_settings():
    """Display current configuration and allow editing key values."""
    cfg = load_config()

    table = Table(
        show_header=True,
        header_style="bold bright_magenta",
        border_style="bright_magenta",
        box=box.ROUNDED,
        title="[bold bright_magenta] ◈ CURRENT CONFIGURATION ◈ [/]",
        title_style="bright_magenta",
    )
    table.add_column("Setting", style="bright_magenta")
    table.add_column("Value", style="bright_white")
    table.add_column("Description", style="dim")

    rows = [
        ('generator.default_brand', cfg['generator']['default_brand'],
         'Brand for quick generation'),
        ('generator.default_count', str(cfg['generator']['default_count']),
         'Numbers per batch'),
        ('generator.bin', cfg['generator'].get('bin', '') or '(none)',
         'Pin a specific BIN prefix'),
        ('validator.luhn_check', str(cfg['validator']['luhn_check']),
         'ISO/IEC 7812-1 mod-10'),
        ('validator.mask_output', str(cfg['validator']['mask_output']),
         'Mask PANs in output'),
        ('bulk.threads', str(cfg['bulk']['threads']),
         'Parallel validation threads'),
        ('bulk.input_file', cfg['bulk']['input_file'],
         'Bulk input list'),
        ('export.default_format', cfg['export']['default_format'],
         'Export format'),
    ]
    for k, v, d in rows:
        table.add_row(k, v, d)

    panel = Panel(
        table,
        title="[bold bright_magenta] CC Checker Settings [/]",
        border_style="bright_magenta",
        box=box.DOUBLE,
    )

    console.print()
    console.print(panel)

    config_path = Path(__file__).parent.parent / "config.json"
    console.print()
    console.print(f"[dim]Config file:[/] [bright_magenta]{config_path}[/]")
    console.print()

    try:
        edit = console.input(
            "  [bright_magenta]Edit a setting? (setting=value or Enter to skip):[/] "
        ).strip()
    except (EOFError, KeyboardInterrupt):
        edit = ""

    if not edit:
        print_info("No changes made.")
        return

    if "=" not in edit:
        print_error("Use format: setting.key=value (e.g. generator.default_count=20)")
        return

    key, value = edit.split("=", 1)
    key = key.strip()
    value = value.strip()
    parts = key.split(".")
    if len(parts) != 2 or parts[0] not in cfg:
        print_error(f"Unknown setting '{key}'. Use section.key format.")
        return

    section, option = parts
    current = cfg[section].get(option)
    if isinstance(current, bool):
        if value.lower() in ("true", "1", "yes", "on"):
            value = True
        elif value.lower() in ("false", "0", "no", "off"):
            value = False
        else:
            print_error(f"Expected boolean for {key}, got '{value}'.")
            return
    elif isinstance(current, int):
        try:
            value = int(value)
        except ValueError:
            print_error(f"Expected integer for {key}, got '{value}'.")
            return

    cfg[section][option] = value
    try:
        save_config(cfg)
        print_success(f"Updated {key} = {value}")
    except OSError as e:
        print_error(f"Failed to save config: {e}")

    print_info('Generated numbers are synthetic and pass only Luhn — they hold no value.')
    print_info('Keep validator.mask_output enabled when sharing screenshots or logs.')
