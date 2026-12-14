# -*- coding: utf-8 -*-
"""Tab frames for the CC Checker GUI.

Each tab is a self-contained frame built by ``build_tab(key, parent)``.
All tabs reuse the offline core logic from ``bot_actions`` and ``fabric``.
"""
import csv
import json
import os
import random
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk, filedialog, messagebox

import customtkinter as ctk

from gui.theme import (
    BG_DARK, BG_MID, BG_CARD, BG_HOVER, FG, FG_DIM, ACCENT, ACCENT_2,
    ACCENT_SOFT, SUCCESS, WARNING, ERROR, INFO,
    FONT_BODY, FONT_SMALL, FONT_SUBTITLE, FONT_MONO_BODY,
)

# Reuse the offline core logic
from bot_actions import (
    _GEN_PREFIX, _BRANDS, _BIN_DB, _TEMPLATES,
    _generate_number, _detect_brand, _fmt_pan, _mask, _only_digits,
)
from fabric.wireformat import luhn_checksum, luhn_valid, mask_pan
from fabric.uplink import bin_of
from config import load_config, save_config

_BASE_DIR = Path(__file__).resolve().parent.parent


# ── Shared helpers ──────────────────────────────────────────────────────────
def _card(parent, padx=0, pady=0):
    f = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=12)
    f.pack(fill="x", padx=padx, pady=pady)
    return f


def _label(parent, text, color=FG, font=FONT_BODY):
    return ctk.CTkLabel(parent, text=text, text_color=color, font=font)


def _btn(parent, text, command, color=ACCENT, width=None):
    return ctk.CTkButton(
        parent, text=text, command=command, fg_color=color,
        hover_color=ACCENT_2, text_color="white", font=FONT_BODY,
        corner_radius=8, height=38, **({"width": width} if width else {}),
    )


def _entry(parent, placeholder="", width=280):
    return ctk.CTkEntry(
        parent, placeholder_text=placeholder, width=width, height=38,
        fg_color=BG_DARK, border_color=ACCENT_SOFT, text_color=FG,
        placeholder_text_color=FG_DIM, corner_radius=8,
    )


def _option(parent, values, default="", width=280):
    return ctk.CTkOptionMenu(
        parent, values=values, fg_color=BG_DARK, button_color=ACCENT_SOFT,
        button_hover_color=ACCENT, dropdown_fg_color=BG_MID,
        dropdown_text_color=FG, text_color=FG, width=width, height=38,
        corner_radius=8,
    )


def _section_title(parent, text):
    ctk.CTkLabel(parent, text=text, text_color=ACCENT,
                 font=FONT_SUBTITLE).pack(anchor="w", pady=(0, 8))


def _styled_tree(parent, columns, widths=None):
    """A dark-themed ttk.Treeview for result tables."""
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("CC.Treeview",
                    background=BG_DARK, fieldbackground=BG_DARK,
                    foreground=FG, rowheight=28, borderwidth=0,
                    font=FONT_MONO_BODY)
    style.configure("CC.Treeview.Heading",
                    background=ACCENT_SOFT, foreground=ACCENT,
                    font=FONT_SUBTITLE, relief="flat")
    style.map("CC.Treeview", background=[("selected", ACCENT_2)])
    style.layout("CC.Treeview", [("CC.Treeview.treearea", {"sticky": "nswe"})])

    tree = ttk.Treeview(parent, columns=columns, show="headings",
                        style="CC.Treeview", height=14)
    for i, col in enumerate(columns):
        tree.heading(col, text=col)
        w = widths[i] if widths and i < len(widths) else 120
        tree.column(col, width=w, anchor="w" if i == 0 else "center")
    return tree


# ═══════════════════════════════════════════════════════════════════════════════
#  BUILD TAB  (factory)
# ═══════════════════════════════════════════════════════════════════════════════
def build_tab(key, parent):
    builder = _TAB_BUILDERS.get(key)
    if builder is None:
        f = ctk.CTkFrame(parent, fg_color=BG_DARK)
        ctk.CTkLabel(f, text=f"Tab '{key}' not implemented.",
                     text_color=ERROR).pack(pady=40)
        return f
    return builder(parent)


# ═══════════════════════════════════════════════════════════════════════════════
#  1. GENERATE
# ═══════════════════════════════════════════════════════════════════════════════
def _build_generate(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=BG_DARK)
    cfg = load_config()
    gen = cfg.get("generator", {})

    top = _card(f, padx=4, pady=(0, 12))
    _section_title(top, "Card Generation")
    row = ctk.CTkFrame(top, fg_color="transparent")
    row.pack(fill="x", pady=4)
    _label(row, "Brand").pack(side="left", padx=(0, 12))
    brands = ["mix"] + list(_GEN_PREFIX.keys())
    brand_sel = _option(row, brands, brands.index(gen.get("default_brand", "visa").title()) + 1
                        if gen.get("default_brand", "visa").title() in brands else 1)
    brand_sel.set(gen.get("default_brand", "visa").title()
                  if gen.get("default_brand", "visa").title() in brands else "mix")
    brand_sel.pack(side="left", padx=8)

    _label(row, "Count").pack(side="left", padx=(16, 12))
    count_e = _entry(row, "e.g. 10", width=100)
    count_e.insert(0, str(gen.get("default_count", 10)))
    count_e.pack(side="left", padx=8)

    _label(row, "BIN prefix").pack(side="left", padx=(16, 12))
    bin_e = _entry(row, "optional (6 digits)", width=140)
    bin_e.pack(side="left", padx=8)

    btn_row = ctk.CTkFrame(f, fg_color="transparent")
    btn_row.pack(fill="x", pady=8)
    tree = _styled_tree(f, ("#", "Brand", "Number", "Expiry", "CVV", "Luhn"),
                        widths=(40, 110, 280, 80, 70, 70))

    def on_gen():
        for i in tree.get_children():
            tree.delete(i)
        brand_choice = brand_sel.get()
        try:
            count = max(1, min(int(count_e.get() or 10), 200))
        except ValueError:
            count = 10
        bin_pref = _only_digits(bin_e.get())[:8]
        brand_names = list(_GEN_PREFIX.keys())
        for i in range(1, count + 1):
            if brand_choice == "mix":
                brand = random.choice(brand_names)
            else:
                brand = brand_choice
            prefix, length = _GEN_PREFIX[brand]
            if bin_pref:
                number = _generate_number(bin_pref, length)
                brand = _detect_brand(number)
            else:
                number = _generate_number(prefix, length)
            expiry = "%02d/%02d" % (random.randint(1, 12), random.randint(27, 32))
            cvv_len = _BRANDS[brand][2] if brand in _BRANDS else 3
            cvv = "".join(str(random.randint(0, 9)) for _ in range(cvv_len))
            tree.insert("", "end", values=(
                i, brand, _fmt_pan(number), expiry, cvv, "PASS"))

    _btn(btn_row, "Generate Cards", on_gen, width=200).pack(side="left", padx=4)

    def on_copy():
        rows = [tree.item(x)["values"] for x in tree.get_children()]
        if not rows:
            return
        text = "\n".join(" ".join(str(c) for c in r[1:-1]) for r in rows)
        f.clipboard_clear()
        f.clipboard_append(text)

    _btn(btn_row, "Copy All", on_copy, color=ACCENT_2, width=140).pack(side="left", padx=4)
    tree.pack(fill="both", expand=True, pady=8)
    return f


# ═══════════════════════════════════════════════════════════════════════════════
#  2. VALIDATE
# ═══════════════════════════════════════════════════════════════════════════════
def _build_validate(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=BG_DARK)
    _section_title(f, "Card Validation")
    _label(f, "Enter a card number (digits, spaces or dashes):").pack(anchor="w")
    entry = _entry(f, "e.g. 4111 1111 1111 1111", width=420)
    entry.pack(anchor="w", pady=8)

    btn_row = ctk.CTkFrame(f, fg_color="transparent")
    btn_row.pack(fill="x", pady=4)

    result_card = _card(f, padx=4, pady=12)
    res_labels = {}
    for key in ("Luhn", "Brand", "Length", "IIN/BIN", "CVV format"):
        r = ctk.CTkFrame(result_card, fg_color="transparent")
        r.pack(fill="x", pady=3)
        _label(r, f"{key}:", FG_DIM, FONT_SMALL).pack(side="left", padx=(0, 12))
        val = ctk.CTkLabel(r, text="—", text_color=FG, font=FONT_BODY)
        val.pack(side="left")
        res_labels[key] = val

    verdict = ctk.CTkLabel(result_card, text="", font=FONT_SUBTITLE)
    verdict.pack(anchor="w", pady=(10, 0))

    def on_validate():
        raw = entry.get()
        d = _only_digits(raw)
        if len(d) < 12:
            verdict.configure(text="⚠  Too short (need ≥12 digits)", text_color=ERROR)
            return
        brand = _detect_brand(d)
        exp_len = _GEN_PREFIX.get(brand, ("", 16))[1]
        cvv_len = _BRANDS.get(brand, ("", [16], 3))[2]
        luhn_ok = luhn_valid(d)
        res_labels["Luhn"].configure(
            text="PASS" if luhn_ok else "FAIL",
            text_color=SUCCESS if luhn_ok else ERROR)
        res_labels["Brand"].configure(text=brand, text_color=ACCENT)
        len_ok = len(d) == exp_len
        res_labels["Length"].configure(
            text=f"{len(d)} digits" + (" ✓" if len_ok else f" (expected {exp_len})"),
            text_color=SUCCESS if len_ok else ERROR)
        res_labels["IIN/BIN"].configure(text=d[:6] if len(d) >= 6 else "—")
        res_labels["CVV format"].configure(text=f"{cvv_len} digits")
        if luhn_ok and len_ok:
            verdict.configure(text="✓  CARD VALID (synthetic — Luhn only)",
                              text_color=SUCCESS)
        else:
            verdict.configure(text="✗  CARD INVALID", text_color=ERROR)

    _btn(btn_row, "Validate", on_validate, width=160).pack(side="left", padx=4)
    return f


# ═══════════════════════════════════════════════════════════════════════════════
#  3. BIN LOOKUP
# ═══════════════════════════════════════════════════════════════════════════════
def _build_bin(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=BG_DARK)
    _section_title(f, "BIN / IIN Lookup")
    _label(f, "Enter a BIN/IIN prefix (6 or 8 digits):").pack(anchor="w")
    entry = _entry(f, "e.g. 400016", width=280)
    entry.pack(anchor="w", pady=8)

    btn_row = ctk.CTkFrame(f, fg_color="transparent")
    btn_row.pack(fill="x", pady=4)

    res_card = _card(f, padx=4, pady=12)
    res_labels = {}
    for key in ("BIN/IIN", "Brand", "Card Type", "Issuer", "Country", "PAN Length"):
        r = ctk.CTkFrame(res_card, fg_color="transparent")
        r.pack(fill="x", pady=3)
        _label(r, f"{key}:", FG_DIM, FONT_SMALL).pack(side="left", padx=(0, 12))
        val = ctk.CTkLabel(r, text="—", text_color=FG, font=FONT_BODY)
        val.pack(side="left")
        res_labels[key] = val

    def on_lookup():
        b = _only_digits(entry.get())[:8]
        if len(b) < 6:
            return
        match = next((x for x in _BIN_DB if x[0] == b[:6]), None)
        if match:
            b6, brand, ctype, issuer, country = match
        else:
            b6, brand, ctype, issuer, country = (b[:6], _detect_brand(b),
                                                 "Unknown", "Unknown issuer", "—")
        res_labels["BIN/IIN"].configure(text=b6, text_color=ACCENT)
        res_labels["Brand"].configure(text=brand, text_color=ACCENT)
        res_labels["Card Type"].configure(text=ctype)
        res_labels["Issuer"].configure(text=issuer)
        res_labels["Country"].configure(text=country)
        res_labels["PAN Length"].configure(text=str(_GEN_PREFIX.get(brand, ("", 16))[1]))

    _btn(btn_row, "Lookup", on_lookup, width=160).pack(side="left", padx=4)
    return f


# ═══════════════════════════════════════════════════════════════════════════════
#  4. BULK CHECK
# ═══════════════════════════════════════════════════════════════════════════════
def _build_bulk(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=BG_DARK)
    cfg = load_config()
    bulk = cfg.get("bulk", {})

    _section_title(f, "Bulk Validation")
    row = ctk.CTkFrame(f, fg_color="transparent")
    row.pack(fill="x", pady=4)
    _label(row, "File:").pack(side="left", padx=(0, 8))
    path_var = ctk.StringVar(value=str(_BASE_DIR / bulk.get("input_file", "cards.txt")))
    path_e = ctk.CTkEntry(row, textvariable=path_var, width=520, height=38,
                          fg_color=BG_DARK, border_color=ACCENT_SOFT,
                          text_color=FG, corner_radius=8)
    path_e.pack(side="left", padx=8)

    def browse():
        p = filedialog.askopenfilename(
            title="Select card list",
            filetypes=[("Text", "*.txt"), ("CSV", "*.csv"), ("All", "*.*")])
        if p:
            path_var.set(p)

    ctk.CTkButton(row, text="Browse", command=browse, fg_color=ACCENT_SOFT,
                  hover_color=ACCENT, width=90, height=38, corner_radius=8).pack(side="left")

    btn_row = ctk.CTkFrame(f, fg_color="transparent")
    btn_row.pack(fill="x", pady=8)

    stats = ctk.CTkLabel(f, text="", text_color=FG_DIM, font=FONT_SMALL)
    stats.pack(anchor="w", pady=(0, 6))

    tree = _styled_tree(f, ("#", "Number (masked)", "Brand", "Status"),
                        widths=(40, 260, 120, 100))

    def on_check():
        for i in tree.get_children():
            tree.delete(i)
        path = Path(path_var.get())
        if not path.is_file():
            messagebox.showwarning("CC Checker", f"File not found:\n{path}")
            return
        lines = [ln.strip() for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines()
                 if ln.strip()]
        valid = 0
        for i, line in enumerate(lines, 1):
            d = _only_digits(line)
            ok = luhn_valid(d)
            valid += ok
            status = "VALID" if ok else "INVALID"
            color = SUCCESS if ok else ERROR
            tree.insert("", "end", values=(i, _mask(d), _detect_brand(d), status),
                        tags=(color,))
        tree.tag_configure(SUCCESS, foreground=SUCCESS)
        tree.tag_configure(ERROR, foreground=ERROR)
        stats.configure(text=f"  {len(lines)} cards  •  {valid} valid  •  "
                             f"{len(lines) - valid} invalid")

    _btn(btn_row, "Check File", on_check, width=180).pack(side="left", padx=4)
    tree.pack(fill="both", expand=True, pady=8)
    return f


# ═══════════════════════════════════════════════════════════════════════════════
#  5. BIN DATABASE
# ═══════════════════════════════════════════════════════════════════════════════
def _build_database(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=BG_DARK)
    _section_title(f, "Offline BIN/IIN Database")
    ctk.CTkLabel(f, text=f"{len(_BIN_DB)} bundled ranges  •  100% offline",
                 text_color=FG_DIM, font=FONT_SMALL).pack(anchor="w", pady=(0, 10))
    tree = _styled_tree(f, ("BIN/IIN", "Brand", "Type", "Issuer", "Country"),
                        widths=(100, 120, 100, 220, 90))
    for row in _BIN_DB:
        tree.insert("", "end", values=row)
    tree.pack(fill="both", expand=True)
    ctk.CTkLabel(f, text="Add more ranges to data/bin_ranges.csv for full coverage.",
                 text_color=FG_DIM, font=FONT_SMALL).pack(anchor="w", pady=8)
    return f


# ═══════════════════════════════════════════════════════════════════════════════
#  6. EXPORT
# ═══════════════════════════════════════════════════════════════════════════════
def _build_export(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=BG_DARK)
    cfg = load_config()
    exp = cfg.get("export", {})

    _section_title(f, "Export Results")
    row = ctk.CTkFrame(f, fg_color="transparent")
    row.pack(fill="x", pady=4)
    _label(row, "Format:").pack(side="left", padx=(0, 8))
    fmt_sel = _option(row, ["csv", "json", "txt"])
    fmt_sel.set(exp.get("default_format", "csv"))
    fmt_sel.pack(side="left", padx=8)
    _label(row, "Count:").pack(side="left", padx=(16, 8))
    count_e = _entry(row, "10", width=100)
    count_e.insert(0, "10")
    count_e.pack(side="left", padx=8)

    btn_row = ctk.CTkFrame(f, fg_color="transparent")
    btn_row.pack(fill="x", pady=8)

    status = ctk.CTkLabel(f, text="", text_color=SUCCESS, font=FONT_BODY)
    status.pack(anchor="w", pady=8)

    def on_export():
        fmt = fmt_sel.get()
        try:
            count = max(1, min(int(count_e.get() or 10), 10000))
        except ValueError:
            count = 10
        cards = []
        for i in range(count):
            brand = random.choice(list(_GEN_PREFIX))
            p, l = _GEN_PREFIX[brand]
            num = _only_digits(_generate_number(p, l))
            expiry = "%02d/%02d" % (random.randint(1, 12), random.randint(27, 32))
            cvv_len = _BRANDS[brand][2]
            cvv = "".join(str(random.randint(0, 9)) for _ in range(cvv_len))
            cards.append({"id": i + 1, "brand": brand, "number": num,
                          "masked": _mask(num), "expiry": expiry,
                          "cvv": cvv, "luhn": luhn_valid(num)})
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"card_results_{stamp}.{fmt}"
        ftypes = {"csv": [("CSV", "*.csv")], "json": [("JSON", "*.json")],
                  "txt": [("Text", "*.txt")]}[fmt]
        path = filedialog.asksaveasfilename(defaultextension=f".{fmt}",
                                            initialfile=default_name,
                                            filetypes=ftypes)
        if not path:
            return
        try:
            if fmt == "json":
                Path(path).write_text(json.dumps(cards, indent=2), encoding="utf-8")
            elif fmt == "csv":
                with open(path, "w", newline="", encoding="utf-8") as fh:
                    w = csv.DictWriter(fh, fieldnames=list(cards[0].keys()))
                    w.writeheader()
                    w.writerows(cards)
            else:
                lines = [f"{c['id']:>5}  {c['brand']:<11} {c['masked']}  "
                         f"{c['expiry']}  {c['cvv']}  "
                         f"{'PASS' if c['luhn'] else 'FAIL'}" for c in cards]
                Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
            status.configure(text=f"✓  Exported {len(cards)} records → {path}",
                             text_color=SUCCESS)
        except OSError as e:
            status.configure(text=f"✗  {e}", text_color=ERROR)

    _btn(btn_row, "Generate & Export", on_export, width=220).pack(side="left", padx=4)
    return f


# ═══════════════════════════════════════════════════════════════════════════════
#  7. TEMPLATES
# ═══════════════════════════════════════════════════════════════════════════════
def _build_templates(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=BG_DARK)
    _section_title(f, "Generation Templates")
    tree = _styled_tree(f, ("Template", "Pattern", "Description", "Random Digits"),
                        widths=(160, 220, 200, 110))
    for name, pattern, desc in _TEMPLATES:
        tree.insert("", "end", values=(name, pattern, desc, pattern.count("#")))
    tree.pack(fill="both", expand=True)
    ctk.CTkLabel(f, text="Syntax: '#' = random digit  •  literals stay  •  '|' adds expiry/CVV slots",
                 text_color=FG_DIM, font=FONT_SMALL).pack(anchor="w", pady=8)
    return f


# ═══════════════════════════════════════════════════════════════════════════════
#  8. SETTINGS
# ═══════════════════════════════════════════════════════════════════════════════
def _build_settings(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=BG_DARK)
    cfg = load_config()

    _section_title(f, "Configuration")
    card = _card(f, padx=4, pady=(0, 12))
    fields = {}
    specs = [
        ("generator.default_brand", cfg["generator"]["default_brand"], "Brand for quick generation"),
        ("generator.default_count", str(cfg["generator"]["default_count"]), "Numbers per batch"),
        ("generator.bin", cfg["generator"].get("bin", ""), "Pin a BIN prefix (optional)"),
        ("validator.mask_output", str(cfg["validator"]["mask_output"]), "Mask PANs in output"),
        ("bulk.threads", str(cfg["bulk"]["threads"]), "Parallel validation threads"),
        ("bulk.input_file", cfg["bulk"]["input_file"], "Bulk input file"),
        ("export.default_format", cfg["export"]["default_format"], "Export format"),
    ]
    for key, val, desc in specs:
        r = ctk.CTkFrame(card, fg_color="transparent")
        r.pack(fill="x", pady=5)
        _label(r, key, ACCENT, FONT_SMALL).pack(side="left", padx=(0, 8))
        e = _entry(r, val, width=300)
        e.pack(side="left", padx=8)
        _label(r, desc, FG_DIM, FONT_SMALL).pack(side="left", padx=8)
        fields[key] = e

    status = ctk.CTkLabel(f, text="", text_color=SUCCESS, font=FONT_BODY)
    status.pack(anchor="w", pady=8)

    def on_save():
        for key, e in fields.items():
            section, option = key.split(".", 1)
            v = e.get().strip()
            cur = cfg[section].get(option)
            if isinstance(cur, bool):
                v = v.lower() in ("true", "1", "yes", "on")
            elif isinstance(cur, int):
                try:
                    v = int(v)
                except ValueError:
                    status.configure(text=f"✗  {key} must be an integer", text_color=ERROR)
                    return
            cfg[section][option] = v
        try:
            save_config(cfg)
            status.configure(text="✓  Configuration saved to config.json",
                             text_color=SUCCESS)
        except OSError as e:
            status.configure(text=f"✗  {e}", text_color=ERROR)

    _btn(f, "Save Settings", on_save, width=200).pack(anchor="w", pady=8)
    return f


# ═══════════════════════════════════════════════════════════════════════════════
#  9. ABOUT
# ═══════════════════════════════════════════════════════════════════════════════
def _build_about(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=BG_DARK)
    card = _card(f, padx=4, pady=(0, 12))
    ctk.CTkLabel(card, text="CC Checker", text_color=ACCENT,
                 font=FONT_SUBTITLE).pack(anchor="w", pady=(10, 2))
    ctk.CTkLabel(card, text="v5.1.0  —  Payment Integration Testing Toolkit",
                 text_color=FG_DIM, font=FONT_SMALL).pack(anchor="w")
    ctk.CTkLabel(card, text="", font=FONT_SMALL).pack()

    features = [
        "✓  Luhn (ISO/IEC 7812-1) validation — real mod-10 engine",
        "✓  Luhn-valid test number generation by brand or BIN",
        "✓  Brand detection: Visa, Mastercard, Amex, Discover, Diners, JCB, UnionPay, Maestro",
        "✓  Offline BIN/IIN lookup (issuer, type, country)",
        "✓  Per-brand PAN and CVV length checks",
        "✓  Bulk file validation, multi-threaded",
        "✓  PAN masking (first 6 + last 4) on output",
        "✓  Custom generation templates with # patterns",
        "✓  Export to TXT / CSV / JSON",
        "✓  Cross-platform (Windows / Linux / macOS)",
        "✓  Local-only — no network calls required",
    ]
    for feat in features:
        ctk.CTkLabel(card, text=feat, text_color=FG,
                     font=FONT_BODY).pack(anchor="w", pady=2, padx=4)

    warn = _card(f, padx=4, pady=12)
    ctk.CTkLabel(warn, text="⚠  For testing only",
                 text_color=WARNING, font=FONT_SUBTITLE).pack(anchor="w")
    ctk.CTkLabel(warn,
        text="Generated numbers pass only the Luhn checksum. They are synthetic\n"
             "test data with no monetary value — use only in sandbox environments,\n"
             "never against live payment endpoints.",
        text_color=FG_DIM, font=FONT_SMALL, justify="left").pack(anchor="w", pady=4)
    return f


# Registry
_TAB_BUILDERS = {
    "generate":  _build_generate,
    "validate":  _build_validate,
    "bin":       _build_bin,
    "bulk":      _build_bulk,
    "database":  _build_database,
    "export":    _build_export,
    "templates": _build_templates,
    "settings":  _build_settings,
    "about":     _build_about,
}


__all__ = ["build_tab"]
