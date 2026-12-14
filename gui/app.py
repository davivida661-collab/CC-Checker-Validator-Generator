# -*- coding: utf-8 -*-
"""Main application window for CC Checker GUI.

Builds the modern dark-themed window with a sidebar navigator and a
content area that swaps tab frames.  Each tab lives in ``gui.tabs``.
"""
import customtkinter as ctk
import tkinter as tk

from gui.theme import (
    BG_DARK, BG_MID, BG_CARD, BG_HOVER, FG, FG_DIM, ACCENT, ACCENT_2,
    ACCENT_SOFT, WARNING,
    FONT_TITLE, FONT_SUBTITLE, FONT_BODY, FONT_SMALL,
    WIN_W, WIN_H, SIDEBAR_W,
)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# Sidebar items: (key, icon, label)
SIDEBAR_ITEMS = [
    ("generate",  "◆", "Generate"),
    ("validate",  "✓", "Validate"),
    ("bin",       "⌖", "BIN Lookup"),
    ("bulk",      "▤", "Bulk Check"),
    ("database",  "▦", "BIN Database"),
    ("export",    "⇪", "Export"),
    ("templates", "❖", "Templates"),
    ("settings",  "⚙", "Settings"),
    ("about",     "ⓘ", "About"),
]


class App(ctk.CTk):
    """Main CC Checker application window."""

    def __init__(self):
        super().__init__()
        self.title("CC Checker — Payment QA Toolkit")
        self.geometry(f"{WIN_W}x{WIN_H}")
        self.minsize(960, 620)
        self.configure(fg_color=BG_DARK)

        self._tab_frames = {}
        self._active_btn = None

        self._build_sidebar()
        self._build_content()

        # Defer tab creation until first shown (lazy) for snappy startup.
        self._show("generate")

    # ── Sidebar ────────────────────────────────────────────────────────────
    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=SIDEBAR_W, corner_radius=0,
                                    fg_color=BG_MID)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # Logo / title
        title_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        title_box.pack(fill="x", padx=18, pady=(22, 6))
        ctk.CTkLabel(title_box, text="CC Checker", font=FONT_TITLE,
                     text_color=ACCENT).pack(anchor="w")
        ctk.CTkLabel(title_box, text="Payment QA Toolkit", font=FONT_SMALL,
                     text_color=FG_DIM).pack(anchor="w")

        # Decorative line
        ctk.CTkFrame(self.sidebar, height=1, fg_color=ACCENT_SOFT).pack(
            fill="x", padx=18, pady=12)

        # Nav buttons
        self.nav_buttons = {}
        for key, icon, label in SIDEBAR_ITEMS:
            btn = ctk.CTkButton(
                self.sidebar, text=f"  {icon}   {label}",
                font=FONT_BODY, anchor="w", height=40,
                fg_color="transparent", hover_color=BG_HOVER,
                text_color=FG_DIM, corner_radius=8,
                command=lambda k=key: self._show(k),
            )
            btn.pack(fill="x", padx=10, pady=2)
            self.nav_buttons[key] = btn

        # Footer
        footer = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=18, pady=16)
        ctk.CTkLabel(footer, text="v5.1.0  •  offline",
                     font=FONT_SMALL, text_color=FG_DIM).pack(anchor="w")
        ctk.CTkLabel(footer, text="sandbox use only",
                     font=FONT_SMALL, text_color=WARNING).pack(anchor="w")

    # ── Content area ───────────────────────────────────────────────────────
    def _build_content(self):
        self.content = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        self.content.pack(side="right", fill="both", expand=True)
        self.content.pack_propagate(False)

        # Header bar
        self.header = ctk.CTkFrame(self.content, height=64, corner_radius=0,
                                   fg_color=BG_MID)
        self.header.pack(fill="x")
        self.header.pack_propagate(False)
        self.header_title = ctk.CTkLabel(
            self.header, text="", font=FONT_SUBTITLE, text_color=FG)
        self.header_title.pack(side="left", padx=24)
        self.header_sub = ctk.CTkLabel(
            self.header, text="", font=FONT_SMALL, text_color=FG_DIM)
        self.header_sub.pack(side="left", padx=(6, 0))

        # Tab container
        self.tab_holder = ctk.CTkFrame(self.content, fg_color=BG_DARK)
        self.tab_holder.pack(fill="both", expand=True, padx=2, pady=2)

    def _show(self, key):
        """Switch to a tab, building it lazily on first visit."""
        # Update header
        label = next((l for k, _, l in SIDEBAR_ITEMS if k == key), key)
        self.header_title.configure(text=label)
        self.header_sub.configure(text=self._subtitle(key))

        # Highlight nav button
        if self._active_btn:
            self._active_btn.configure(fg_color="transparent", text_color=FG_DIM)
        btn = self.nav_buttons[key]
        btn.configure(fg_color=ACCENT_SOFT, text_color=ACCENT)
        self._active_btn = btn

        # Hide existing tabs
        for f in self._tab_frames.values():
            f.pack_forget()

        # Build tab if needed
        if key not in self._tab_frames:
            from gui.tabs import build_tab
            self._tab_frames[key] = build_tab(key, self.tab_holder)

        self._tab_frames[key].pack(fill="both", expand=True, padx=16, pady=16)

    @staticmethod
    def _subtitle(key):
        subs = {
            "generate":  "Luhn-valid test numbers by brand or BIN",
            "validate":  "Luhn, brand, length & format checks",
            "bin":       "Issuer, country & type from BIN/IIN",
            "bulk":      "Validate lists from a file",
            "database":  "Offline BIN/IIN ranges",
            "export":    "TXT / CSV / JSON export",
            "templates": "Custom generation patterns",
            "settings":  "Defaults, masking & preferences",
            "about":     "Project info & features",
        }
        return subs.get(key, "")


def run():
    """Launch the GUI application."""
    app = App()
    app.mainloop()


if __name__ == "__main__":
    run()
