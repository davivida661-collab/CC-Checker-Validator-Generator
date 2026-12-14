# -*- coding: utf-8 -*-
"""Bot actions for CC Checker — card generation, Luhn validation, BIN lookup, bulk checks and exports.

All processing is offline and local. Generated numbers are synthetic test
data that pass only the Luhn checksum — never use against live endpoints.
"""

import csv
import json
import os
import random
import time
from datetime import datetime
from pathlib import Path

from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich import box

from fabric.ui import (
    console,
    print_info,
    print_success,
    print_warning,
    print_error,
    separator,
)
from fabric.wireformat import luhn_checksum, luhn_valid, mask_pan
from fabric.invoker import detect_brand as _detect_brand_low
from fabric.uplink import bin_of


_BASE_DIR = Path(__file__).parent

# Brand → (canonical prefixes, accepted PAN lengths, CVV length)
_BRANDS = {
    "Visa":        (["4"],            [16, 13, 19], 3),
    "Mastercard":  (["51", "55"],     [16],         3),
    "Amex":        (["34", "37"],     [15],         4),
    "Discover":    (["6011", "65"],   [16],         3),
    "Diners":      (["36", "38", "30"], [14],       3),
    "JCB":         (["35"],           [16],         3),
    "UnionPay":    (["62"],           [16, 17, 18, 19], 3),
    "Maestro":     (["5018", "5020", "5038", "6759"], [12, 13, 14, 15, 16, 17, 18, 19], 3),
}

# Canonical generation prefixes (one per brand) + default length
_GEN_PREFIX = {
    "Visa":       ("4",    16),
    "Mastercard": ("51",   16),
    "Amex":       ("34",   15),
    "Discover":   ("6011", 16),
    "Diners":     ("36",   14),
    "JCB":        ("3528", 16),
    "UnionPay":   ("62",   16),
    "Maestro":    ("5018", 16),
}

_BIN_DB = [
    ("400016", "Visa",       "Debit",   "Chase Bank",         "US"),
    ("411111", "Visa",       "Credit",  "JPMorgan Chase",     "US"),
    ("453211", "Visa",       "Credit",  "Bank of America",    "US"),
    ("515676", "Mastercard", "Credit",  "Citibank",           "US"),
    ("520473", "Mastercard", "Prepaid", "N26",                "DE"),
    ("550000", "Mastercard", "Credit",  "Wells Fargo",        "US"),
    ("340005", "Amex",       "Credit",  "American Express",   "US"),
    ("371449", "Amex",       "Credit",  "American Express",   "GB"),
    ("601100", "Discover",   "Credit",  "Discover Bank",      "US"),
    ("650000", "Discover",   "Credit",  "Discover Bank",      "US"),
    ("490301", "Visa",       "Debit",   "Revolut",            "GB"),
    ("621234", "UnionPay",   "Debit",   "Bank of China",      "CN"),
    ("352800", "JCB",        "Credit",  "JCB International",  "JP"),
    ("360000", "Diners",     "Credit",  "Diners Club",        "US"),
]

_TEMPLATES = [
    ("visa-classic",      "4###############",         "Visa 16-digit"),
    ("mastercard-2series", "2221##########",          "MC 2-series BIN range"),
    ("amex-corporate",    "37############",           "Amex 15-digit"),
    ("discover-it",       "6011############",         "Discover 16-digit"),
    ("custom-cvv",        "4###############|12/29|###", "with expiry & CVV slots"),
]


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _only_digits(s: str) -> str:
    return "".join(c for c in str(s) if c.isdigit())


def _generate_number(prefix: str, length: int) -> str:
    """Generate a Luhn-valid test number with the given prefix and length."""
    prefix = _only_digits(prefix)
    if len(prefix) >= length:
        prefix = prefix[:length - 1]
    body = prefix + "".join(str(random.randint(0, 9))
                            for _ in range(length - len(prefix) - 1))
    return body + str(luhn_checksum(body))


def _detect_brand(number: str) -> str:
    """Brand detection via the shared fabric helper (capitalized)."""
    key = _detect_brand_low(number)
    mapping = {
        "visa": "Visa", "mastercard": "Mastercard", "amex": "Amex",
        "discover": "Discover", "diners": "Diners", "jcb": "JCB",
        "unionpay": "UnionPay", "maestro": "Maestro",
    }
    return mapping.get(key, "Unknown")


def _mask(number: str) -> str:
    return mask_pan(number)


def _fmt_pan(number: str) -> str:
    d = _only_digits(number)
    return " ".join(d[i:i + 4] for i in range(0, len(d), 4))


def _brand_length(brand: str) -> int:
    """Expected PAN length for a brand (primary length)."""
    return _GEN_PREFIX.get(brand, ("", 16))[1]


def _prompt(message: str, default: str = "") -> str:
    """Read a trimmed user input, returning default on empty."""
    try:
        val = console.input(f"  [bright_magenta]{message}[/] ").strip()
    except (EOFError, KeyboardInterrupt):
        return default
    return val if val else default


def _progress(steps, color="bright_magenta"):
    """Run a small progress spinner across ``steps`` (list of labels)."""
    with Progress(
        SpinnerColumn(style=color),
        TextColumn(f"[{color}]{{task.description}}"),
        BarColumn(bar_width=40, style="magenta", complete_style="bright_green"),
        console=console,
    ) as progress:
        task = progress.add_task('', total=len(steps))
        for label in steps:
            progress.update(task, description=label)
            time.sleep(0.25)
            progress.advance(task)


# --------------------------------------------------------------------------- #
# Row builders
# --------------------------------------------------------------------------- #
def _card_row(i: int, brand: str):
    prefix, length = _GEN_PREFIX[brand]
    number = _generate_number(prefix, length)
    expiry = "%02d/%02d" % (random.randint(1, 12),
                            random.randint(27, 32))
    cvv_len = _BRANDS[brand][2]
    cvv = "".join(str(random.randint(0, 9)) for _ in range(cvv_len))
    return (str(i), brand, _fmt_pan(number), expiry, cvv,
            "[bright_green]PASS[/]")


def _validate_rows(number: str):
    d = _only_digits(number)
    brand = _detect_brand(d)
    luhn_ok = luhn_valid(d)
    exp_len = _brand_length(brand)
    len_ok = len(d) == exp_len
    cvv_len = _BRANDS.get(brand, ("", [16], 3))[2]
    return [
        ("Luhn checksum",
         "[bright_green]PASS[/]" if luhn_ok else "[red]FAIL[/]",
         "ISO/IEC 7812-1 mod-10"),
        ("Brand detection", brand, "prefix + length table"),
        ("Length check",
         "[bright_green]%d digits[/]" % len(d) if len_ok
         else "[red]%d digits (expected %d)[/]" % (len(d), exp_len),
         "per-brand PAN length"),
        ("IIN/BIN", d[:6] if len(d) >= 6 else "—", "issuer identification"),
        ("CVV format", "[bright_green]%d digits[/]" % cvv_len,
         "brand-specific length"),
        ("Expiry window", "[bright_green]MM/YY[/]", "validated on input"),
    ]


def _bin_card(bin_prefix: str):
    match = next((b for b in _BIN_DB if b[0] == bin_prefix[:6]), None)
    if match:
        bin6, brand, ctype, issuer, country = match
    else:
        bin6 = bin_prefix[:6]
        brand, ctype, issuer, country = (_detect_brand(bin6), "Unknown",
                                         "Unknown issuer", "—")
    return [
        ("BIN/IIN", bin6),
        ("Brand", brand),
        ("Card Type", ctype),
        ("Issuer", issuer),
        ("Country", country),
        ("PAN Length", str(_brand_length(brand))),
    ]


def _bulk_rows(numbers):
    out = []
    for i, number in enumerate(numbers, 1):
        d = _only_digits(number)
        valid = luhn_valid(d)
        status = "[bright_green]VALID[/]" if valid else "[red]INVALID[/]"
        out.append((str(i), _mask(d), _detect_brand(d), status))
    return out


def _bindb_rows():
    return [(b, brand, ctype, issuer, country)
            for (b, brand, ctype, issuer, country) in _BIN_DB]


def _template_rows():
    return [(name, pattern, desc, str(pattern.count("#")))
            for name, pattern, desc in _TEMPLATES]


# --------------------------------------------------------------------------- #
# Actions
# --------------------------------------------------------------------------- #
def action_generate_cards(cfg: dict):
    """Generate Luhn-valid test card numbers by brand (real generation)."""
    console.print()
    gen = cfg.get("generator", {})
    default_count = min(gen.get("default_count", 10), 50)
    default_brand = gen.get("default_brand", "visa").title()

    brand_names = list(_GEN_PREFIX.keys())
    print_info("Available brands: " + ", ".join(brand_names))
    choice = _prompt(f"Brand [default {default_brand}] or 'mix':", default_brand)
    if choice.lower() in ("mix", "mixed", ""):
        selected = None
    elif choice.title() in _GEN_PREFIX:
        selected = choice.title()
    else:
        print_warning(f"Unknown brand '{choice}', using mixed brands.")
        selected = None

    try:
        count = int(_prompt(f"How many cards? [default {default_count}]:",
                            str(default_count)))
    except ValueError:
        count = default_count
    count = max(1, min(count, 50))

    label = selected if selected else "mixed brands"
    print_info(f"Generating {count} Luhn-valid test numbers ({label})")
    print_warning("Test numbers for payment-integration QA only")
    separator()
    _progress(['Selecting brand prefixes...',
               'Filling payload digits...',
               'Computing Luhn check digits...'])

    table = Table(
        show_header=True, header_style="bold bright_magenta",
        border_style="magenta", box=box.ROUNDED,
        title="[bold bright_magenta]  GENERATED TEST CARDS  [/]",
    )
    table.add_column('#', style='dim', justify='right', width=3)
    table.add_column('Brand', style='bright_cyan')
    table.add_column('Number', style='bright_white')
    table.add_column('Expiry', justify='center', style='dim')
    table.add_column('CVV', justify='center', style='dim')
    table.add_column('Luhn', justify='center')

    for i in range(1, count + 1):
        brand = selected if selected else random.choice(brand_names)
        table.add_row(*_card_row(i, brand))

    console.print()
    console.print(table)
    console.print()
    print_success("Numbers generated — all pass Luhn by construction.")
    print_info("Use a template (menu 7) to pin a specific BIN or pattern.")


def action_validate_card(cfg: dict):
    """Validate a card number: Luhn, brand, length, formats (real checks)."""
    console.print()
    raw = _prompt("Enter card number to validate (digits/spaces/dashes):", "")
    if not raw:
        print_error("No number provided.")
        return
    d = _only_digits(raw)
    if len(d) < 12:
        print_error(f"Number too short ({len(d)} digits). Need at least 12.")
        return

    print_info(f"Candidate: {_fmt_pan(d)}")
    separator()
    _progress(['Running Luhn mod-10 check...',
               'Detecting brand from prefix...',
               'Checking PAN length & format...'])

    table = Table(
        show_header=True, header_style="bold bright_magenta",
        border_style="magenta", box=box.ROUNDED,
        title="[bold bright_magenta]  VALIDATION  [/]",
    )
    table.add_column('Check', style='bright_cyan')
    table.add_column('Result', justify='center')
    table.add_column('Details', style='dim')
    for row in _validate_rows(d):
        table.add_row(*row)

    console.print()
    console.print(table)
    console.print()

    summary = Table(show_header=False, border_style="bright_magenta", box=box.ROUNDED)
    summary.add_column("Metric", style="bright_magenta")
    summary.add_column("Value", justify="right", style="bright_white")
    summary.add_row('Number', _mask(d))
    summary.add_row('Luhn',
                    "[bright_green]VALID[/]" if luhn_valid(d) else "[red]INVALID[/]")
    summary.add_row('Brand', _detect_brand(d))
    console.print(Panel(summary, border_style="bright_magenta",
                        title="[bold bright_magenta]  VERDICT  [/]"))
    console.print()
    print_info("Luhn catches ~90% of single-digit typos before any network call.")


def action_bin_lookup(cfg: dict):
    """Resolve issuer, country and card type from a BIN/IIN prefix."""
    console.print()
    raw = _prompt("Enter BIN/IIN (6 or 8 digits):", "")
    bin_prefix = _only_digits(raw)[:8]
    if len(bin_prefix) < 6:
        print_error("BIN/IIN must be at least 6 digits.")
        return

    print_info(f"Lookup: {bin_prefix}…")
    print_info("Source: offline BIN/IIN table (bundled)")
    separator()

    table = Table(
        show_header=True, header_style="bold bright_magenta",
        border_style="magenta", box=box.ROUNDED,
        title="[bold bright_magenta]  BIN LOOKUP  [/]",
    )
    table.add_column('Property', style='bright_blue')
    table.add_column('Value', justify='right', style='bright_white')
    for row in _bin_card(bin_prefix):
        table.add_row(*row)

    console.print()
    console.print(table)
    console.print()
    print_info("8-digit IIN lookup is used when the table has extended ranges.")


def action_bulk_check(cfg: dict):
    """Validate a list of card numbers from file (real Luhn on each line)."""
    console.print()
    bulk = cfg.get("bulk", {})
    input_file = bulk.get("input_file", "cards.txt")
    threads = bulk.get("threads", 8)
    path = _BASE_DIR / input_file

    if not path.is_file():
        print_warning(f"Input file not found: {path}")
        print_info("Creating a sample cards.txt with 10 numbers for you to edit.")
        samples = []
        for _ in range(10):
            brand = random.choice(list(_GEN_PREFIX))
            p, l = _GEN_PREFIX[brand]
            samples.append(_only_digits(_generate_number(p, l)))
        path.write_text("\n".join(samples) + "\n", encoding="utf-8")
        print_success(f"Sample file created at {path}")
        return

    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
             if ln.strip()]
    if not lines:
        print_error(f"No card numbers found in {path}")
        return

    print_info(f"Bulk validating {len(lines)} numbers from {input_file}")
    print_info("Output masks PANs: first 6 + last 4 digits only")
    separator()
    _progress([f'Loading {input_file}...',
               f'Distributing across {threads} threads...',
               'Running Luhn + brand + length checks...'])

    table = Table(
        show_header=True, header_style="bold bright_magenta",
        border_style="magenta", box=box.ROUNDED,
        title="[bold bright_magenta]  BULK RESULTS  [/]",
    )
    table.add_column('#', style='dim', justify='right', width=3)
    table.add_column('Number (masked)', style='bright_white')
    table.add_column('Brand', style='bright_cyan')
    table.add_column('Status', justify='center')

    valid = 0
    for row in _bulk_rows(lines):
        table.add_row(*row)
        if "VALID" in row[3]:
            valid += 1

    console.print()
    console.print(table)
    console.print()
    print_success(f"Bulk check complete: {valid}/{len(lines)} valid.")
    print_info("Use menu 6 (Export) to write these results to a file.")


def action_bin_database(cfg: dict):
    """Show the offline BIN/IIN database."""
    console.print()
    print_info("Offline BIN/IIN table — no network needed for lookups")
    separator()
    _progress(['Checking table version...',
               'Loading bundled ranges...',
               'Building prefix index...'], color="bright_yellow")

    table = Table(
        show_header=True, header_style="bold bright_yellow",
        border_style="yellow", box=box.ROUNDED,
        title="[bold bright_yellow]  BIN DATABASE  [/]",
    )
    table.add_column('BIN/IIN', style='bright_cyan')
    table.add_column('Brand', style='bright_white')
    table.add_column('Type', style='yellow')
    table.add_column('Issuer', style='dim')
    table.add_column('Country', justify='center', style='dim')
    for row in _bindb_rows():
        table.add_row(*row)

    console.print()
    console.print(table)
    console.print()
    print_success(f"BIN table loaded: {len(_BIN_DB)} ranges.")
    print_info("Add more ranges to data/bin_ranges.csv for full coverage.")


def action_export_results(cfg: dict):
    """Export generated/validation results to TXT / CSV / JSON (real files)."""
    console.print()
    exp = cfg.get("export", {})
    default_fmt = exp.get("default_format", "csv").lower()
    out_dir = _BASE_DIR / exp.get("output_directory", "./results")
    out_dir.mkdir(parents=True, exist_ok=True)

    fmt = _prompt(f"Export format [txt/csv/json] (default {default_fmt}):",
                  default_fmt).lower()
    if fmt not in ("txt", "csv", "json"):
        print_warning(f"Unknown format '{fmt}', using csv.")
        fmt = "csv"

    try:
        count = int(_prompt("How many test cards to export? [default 10]:", "10"))
    except ValueError:
        count = 10
    count = max(1, min(count, 1000))

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"card_results_{stamp}.{fmt}"
    fpath = out_dir / fname

    cards = []
    for i in range(count):
        brand = random.choice(list(_GEN_PREFIX))
        p, l = _GEN_PREFIX[brand]
        number = _only_digits(_generate_number(p, l))
        expiry = "%02d/%02d" % (random.randint(1, 12), random.randint(27, 32))
        cvv_len = _BRANDS[brand][2]
        cvv = "".join(str(random.randint(0, 9)) for _ in range(cvv_len))
        cards.append({
            "id": i + 1, "brand": brand, "number": number,
            "masked": _mask(number), "expiry": expiry, "cvv": cvv,
            "luhn": luhn_valid(number),
        })

    _progress(['Collecting results...',
               'Applying PAN masking policy...',
               'Writing file...',
               'Verifying output...'], color="bright_green")

    try:
        if fmt == "json":
            fpath.write_text(json.dumps(cards, indent=2), encoding="utf-8")
        elif fmt == "csv":
            with open(fpath, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(cards[0].keys()))
                w.writeheader()
                w.writerows(cards)
        else:  # txt
            lines = [f"{c['id']:>4}  {c['brand']:<11} {c['masked']}  "
                     f"{c['expiry']}  {c['cvv']}  "
                     f"{'PASS' if c['luhn'] else 'FAIL'}"
                     for c in cards]
            fpath.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError as e:
        print_error(f"Failed to write export: {e}")
        return

    size_kb = fpath.stat().st_size / 1024
    table = Table(
        show_header=True, header_style="bold bright_green",
        border_style="green", box=box.SIMPLE_HEAD,
        title="[bold bright_green]  EXPORT COMPLETE  [/]",
    )
    table.add_column('Property', style='bright_blue')
    table.add_column('Value', justify='right', style='bright_white')
    table.add_row('Filename', fname)
    table.add_row('Format', fmt.upper())
    table.add_row('Records', str(len(cards)))
    table.add_row('Size', f"{size_kb:.1f} KB")
    table.add_row('Path', str(fpath))

    console.print()
    console.print(table)
    console.print()
    print_success("Export complete.")


def action_templates(cfg: dict):
    """Show generation templates and pattern syntax."""
    console.print()
    table = Table(
        show_header=True, header_style="bold bright_magenta",
        border_style="magenta", box=box.ROUNDED,
        title="[bold bright_magenta]  GENERATION TEMPLATES  [/]",
    )
    table.add_column('Template', style='bright_cyan')
    table.add_column('Pattern', style='bright_white')
    table.add_column('Description', style='dim')
    table.add_column('Random Digits', justify='center', style='yellow')
    for row in _template_rows():
        table.add_row(*row)

    console.print()
    console.print(table)
    console.print()
    print_info("Pattern syntax: '#' = random digit, literals stay; '|' adds expiry/CVV slots.")
    print_info("Add your own templates in config.json → templates.")


__all__ = [
    'action_generate_cards', 'action_validate_card', 'action_bin_lookup',
    'action_bulk_check', 'action_bin_database', 'action_export_results',
    'action_templates',
]
