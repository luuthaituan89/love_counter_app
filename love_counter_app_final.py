#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Love Counter App - a desktop love-day counter, inspired by "inLove".
Run with: python3 love_counter_app7.py
Requires: Pillow -> pip install pillow
Optional (for desktop push notifications): pip install plyer
Optional (to keep running in the system tray when the window is closed):
    pip install pystray
"""

import json
import math
import os
import platform
import shutil
import subprocess
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox
from datetime import datetime, date

from PIL import Image, ImageTk, ImageDraw, ImageEnhance, ImageFont

# Optional cross-platform desktop notifications.
# If plyer isn't installed (or fails, e.g. missing dbus on Linux), we fall
# back to the OS-native "notify-send" command on Linux, and finally to a
# simple in-app popup if nothing else works.
try:
    from plyer import notification as _plyer_notification
except Exception:
    _plyer_notification = None

# Optional system tray icon so the app can keep running in the background
# (and keep firing notifications) after the window is closed with the X
# button, and only really quits from the app's own "Quit" menu item.
try:
    import pystray
    _pystray_available = True
except Exception:
    pystray = None
    _pystray_available = False

# ------------------------------------------------------------------
# Storage paths
# ------------------------------------------------------------------
APP_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(APP_DIR, "love_app_assets")
CONFIG_PATH = os.path.join(ASSETS_DIR, "config.json")
os.makedirs(ASSETS_DIR, exist_ok=True)

DEFAULT_CONFIG = {
    "name_male": "Him",
    "name_female": "Her",
    "dob_male": "01/01/2000",  # dd/mm/yyyy
    "dob_female": "01/01/2000",
    "start_date": "01/01/2024",
    "avatar_male": "",
    "avatar_female": "",
    "background": "",
    "anniversaries": [],          # list of {"title": str, "date": "dd/mm/yyyy"}
    "last_notified_date": "",     # "YYYY-MM-DD" - the day notified_events_today applies to
    "notified_events_today": [],  # "event_id@YYYY-MM-DDTHH" keys already notified this hour/day
}

# ------------------------------------------------------------------
# Zodiac signs
# ------------------------------------------------------------------
ZODIAC_RANGES = [
    ((1, 20), (2, 18), "Aquarius"),
    ((2, 19), (3, 20), "Pisces"),
    ((3, 21), (4, 19), "Aries"),
    ((4, 20), (5, 20), "Taurus"),
    ((5, 21), (6, 20), "Gemini"),
    ((6, 21), (7, 22), "Cancer"),
    ((7, 23), (8, 22), "Leo"),
    ((8, 23), (9, 22), "Virgo"),
    ((9, 23), (10, 22), "Libra"),
    ((10, 23), (11, 21), "Scorpio"),
    ((11, 22), (12, 21), "Sagittarius"),
]

ZODIAC_SYMBOLS = {
    "Aries": "\u2648", "Taurus": "\u2649", "Gemini": "\u264A", "Cancer": "\u264B",
    "Leo": "\u264C", "Virgo": "\u264D", "Libra": "\u264E", "Scorpio": "\u264F",
    "Sagittarius": "\u2650", "Capricorn": "\u2651", "Aquarius": "\u2652", "Pisces": "\u2653",
}


def get_zodiac(day: int, month: int) -> str:
    """Return the Western zodiac sign name for a given day/month."""
    md = (month, day)
    for (sm, sd), (em, ed), name in ZODIAC_RANGES:
        if (sm, sd) <= md <= (em, ed):
            return name
    # Everything else falls into Capricorn (Dec 22 - Jan 19)
    return "Capricorn"


def get_age(dob: date, today: date = None) -> int:
    today = today or date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def parse_ddmmyyyy(s: str):
    return datetime.strptime(s.strip(), "%d/%m/%Y").date()


# ------------------------------------------------------------------
# Notification helper
# ------------------------------------------------------------------
def send_notification(title: str, message: str):
    """Send a desktop push notification. Tries, in order:
    1) plyer (cross-platform: Windows toast / macOS notification center / Linux dbus)
    2) the 'notify-send' command on Linux (works even without python-dbus installed)
    3) an in-app popup as a last resort (only visible while the app is open)."""
    if _plyer_notification is not None:
        try:
            _plyer_notification.notify(
                title=title,
                message=message,
                app_name="Love Counter",
                timeout=8,
            )
            return
        except Exception:
            pass

    if platform.system() == "Linux":
        try:
            subprocess.run(["notify-send", title, message], check=True, timeout=5)
            return
        except Exception:
            pass

    try:
        messagebox.showinfo(title, message)
    except Exception:
        pass


# ------------------------------------------------------------------
# Font helper (works even if Pillow is an older version without the
# `size=` argument on load_default, or if no bundled font is found)
# ------------------------------------------------------------------
def get_font(size, bold=False):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        pass
    names = (["DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf", "Verdana Bold.ttf"] if bold
             else ["DejaVuSans.ttf", "Arial.ttf", "arial.ttf", "Verdana.ttf"])
    search_dirs = [
        "", "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/liberation",
        "C:\\Windows\\Fonts", "/System/Library/Fonts", "/System/Library/Fonts/Supplemental",
    ]
    for name in names:
        for d in search_dirs:
            try:
                return ImageFont.truetype(os.path.join(d, name) if d else name, size)
            except Exception:
                continue
    return ImageFont.load_default()


# ------------------------------------------------------------------
# Circular avatar helper
# ------------------------------------------------------------------
def make_circle_image(path, size):
    """Open an image, center-crop to a square, resize, and mask to a circle."""
    try:
        img = Image.open(path).convert("RGBA")
    except Exception:
        img = Image.new("RGBA", (size, size), (200, 200, 200, 255))
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side)).resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size, size), fill=255)
    circular = Image.new("RGBA", (size, size))
    circular.paste(img, (0, 0), mask)
    # thin white outline
    border = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bd = ImageDraw.Draw(border)
    bd.ellipse((2, 2, size - 3, size - 3), outline=(255, 255, 255, 255), width=5)
    circular = Image.alpha_composite(circular, border)
    return ImageTk.PhotoImage(circular)


def make_background_image(path, w, h):
    """Resize/crop cover-style and darken slightly for text readability."""
    try:
        img = Image.open(path).convert("RGB")
    except Exception:
        img = Image.new("RGB", (w, h), (255, 182, 193))
    src_w, src_h = img.size
    scale = max(w / src_w, h / src_h)
    new_w, new_h = int(src_w * scale) + 1, int(src_h * scale) + 1
    img = img.resize((new_w, new_h), Image.LANCZOS)
    left = (new_w - w) // 2
    top = (new_h - h) // 2
    img = img.crop((left, top, left + w, top + h))
    overlay = Image.new("RGB", (w, h), (0, 0, 0))
    img = Image.blend(img, overlay, 0.28)
    img = ImageEnhance.Color(img).enhance(1.05)
    return ImageTk.PhotoImage(img)


# ------------------------------------------------------------------
# Ring widget: a soft, semi-transparent disc with a pink/purple ring
# border (small gap, like the inLove counter), with the day-count text
# rendered directly into the same RGBA image so it blends into the
# background photo instead of sitting on top as a solid opaque block.
# ------------------------------------------------------------------
def make_love_ring(size, fall_text="", number_text="", sub_text="",
                    thickness=16, gap_deg=26,
                    ring_color=(214, 128, 214, 235),
                    disc_color=(255, 255, 255, 150)):
    scale = 4  # supersample for smooth anti-aliased shapes/text
    big = size * scale
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = thickness * scale // 2 + 2 * scale
    bbox = (pad, pad, big - pad, big - pad)

    # inner translucent disc (slightly inset from the ring)
    inset = thickness * scale
    disc_bbox = (bbox[0] + inset * 0.35, bbox[1] + inset * 0.35,
                 bbox[2] - inset * 0.35, bbox[3] - inset * 0.35)
    draw.ellipse(disc_bbox, fill=disc_color)

    # ring arc: full circle minus a small gap at the bottom-left
    start_angle = 90 + gap_deg / 2  # PIL angles: 0 = 3 o'clock, clockwise
    end_angle = 90 - gap_deg / 2 + 360
    draw.arc(bbox, start=start_angle, end=end_angle, fill=ring_color, width=thickness * scale)

    # rounded caps at both ends of the arc
    cx, cy = big / 2, big / 2
    r = (bbox[2] - bbox[0]) / 2
    cap_r = thickness * scale / 2
    for ang_deg in (start_angle, end_angle):
        rad = math.radians(ang_deg)
        px = cx + r * math.cos(rad)
        py = cy + r * math.sin(rad)
        draw.ellipse((px - cap_r, py - cap_r, px + cap_r, py + cap_r), fill=ring_color)

    # --- text, baked into the same translucent layer ---
    def centered_text(y, text, font, fill):
        if not text:
            return
        tb = draw.textbbox((0, 0), text, font=font)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        draw.text((cx - tw / 2 - tb[0], y - th / 2 - tb[1]), text, font=font, fill=fill)

    f_fall = get_font(15 * scale, bold=False)
    f_number = get_font(46 * scale, bold=True)
    f_sub = get_font(16 * scale, bold=False)

    centered_text(cy - 58 * scale, fall_text, f_fall, (196, 120, 196, 210))
    centered_text(cy - 2 * scale, number_text, f_number, (75, 75, 80, 220))
    centered_text(cy + 46 * scale, sub_text, f_sub, (130, 95, 150, 210))

    img = img.resize((size, size), Image.LANCZOS)
    return img


def make_tray_icon_image(size=64, color=(255, 77, 109, 255)):
    """Simple pink heart icon (drawn with two circles + a triangle) used
    for the system tray. Avoids needing a bundled .ico/.png asset file."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r = size // 4
    draw.ellipse((0, 0, 2 * r, 2 * r), fill=color)
    draw.ellipse((size - 2 * r, 0, size, 2 * r), fill=color)
    draw.polygon([(0, r), (size, r), (size // 2, size)], fill=color)
    return img


# ------------------------------------------------------------------
# Settings dialog
# ------------------------------------------------------------------
class SettingsDialog(tk.Toplevel):
    def __init__(self, master, config, on_save):
        super().__init__(master)
        self.title("Couple Settings")
        self.resizable(False, False)
        self.config_data = dict(config)
        self.on_save = on_save
        self.configure(bg="#fff0f5")
        self.grab_set()

        pad = {"padx": 10, "pady": 6}
        row = 0

        ttk.Label(self, text="Boyfriend's name:").grid(row=row, column=0, sticky="w", **pad)
        self.e_name_male = ttk.Entry(self, width=28)
        self.e_name_male.insert(0, self.config_data.get("name_male", ""))
        self.e_name_male.grid(row=row, column=1, **pad)
        row += 1

        ttk.Label(self, text="Girlfriend's name:").grid(row=row, column=0, sticky="w", **pad)
        self.e_name_female = ttk.Entry(self, width=28)
        self.e_name_female.insert(0, self.config_data.get("name_female", ""))
        self.e_name_female.grid(row=row, column=1, **pad)
        row += 1

        ttk.Label(self, text="His birthday (dd/mm/yyyy):").grid(row=row, column=0, sticky="w", **pad)
        self.e_dob_male = ttk.Entry(self, width=28)
        self.e_dob_male.insert(0, self.config_data.get("dob_male", ""))
        self.e_dob_male.grid(row=row, column=1, **pad)
        row += 1

        ttk.Label(self, text="Her birthday (dd/mm/yyyy):").grid(row=row, column=0, sticky="w", **pad)
        self.e_dob_female = ttk.Entry(self, width=28)
        self.e_dob_female.insert(0, self.config_data.get("dob_female", ""))
        self.e_dob_female.grid(row=row, column=1, **pad)
        row += 1

        ttk.Label(self, text="Start date (dd/mm/yyyy):").grid(row=row, column=0, sticky="w", **pad)
        self.e_start = ttk.Entry(self, width=28)
        self.e_start.insert(0, self.config_data.get("start_date", ""))
        self.e_start.grid(row=row, column=1, **pad)
        row += 1

        ttk.Separator(self, orient="horizontal").grid(row=row, column=0, columnspan=2, sticky="ew", pady=8)
        row += 1

        ttk.Button(self, text="Choose his photo", command=self.pick_avatar_male).grid(row=row, column=0, **pad)
        ttk.Button(self, text="Choose her photo", command=self.pick_avatar_female).grid(row=row, column=1, **pad)
        row += 1

        ttk.Button(self, text="Choose background photo", command=self.pick_background).grid(
            row=row, column=0, columnspan=2, **pad)
        row += 1

        ttk.Separator(self, orient="horizontal").grid(row=row, column=0, columnspan=2, sticky="ew", pady=8)
        row += 1

        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=row, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text="Save", command=self.save).pack(side="left", padx=8)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(side="left", padx=8)

    def _copy_asset(self, src_path, prefix):
        ext = os.path.splitext(src_path)[1] or ".png"
        dest = os.path.join(ASSETS_DIR, f"{prefix}{ext}")
        try:
            shutil.copy(src_path, dest)
            return dest
        except Exception as e:
            messagebox.showerror("Error", f"Could not copy image: {e}")
            return ""

    def pick_avatar_male(self):
        path = filedialog.askopenfilename(title="Choose his photo",
                                           filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp")])
        if path:
            self.config_data["avatar_male"] = self._copy_asset(path, "avatar_male")

    def pick_avatar_female(self):
        path = filedialog.askopenfilename(title="Choose her photo",
                                           filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp")])
        if path:
            self.config_data["avatar_female"] = self._copy_asset(path, "avatar_female")

    def pick_background(self):
        path = filedialog.askopenfilename(title="Choose background photo",
                                           filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp")])
        if path:
            self.config_data["background"] = self._copy_asset(path, "background")

    def save(self):
        try:
            parse_ddmmyyyy(self.e_dob_male.get())
            parse_ddmmyyyy(self.e_dob_female.get())
            parse_ddmmyyyy(self.e_start.get())
        except ValueError:
            messagebox.showerror("Invalid format", "Please enter dates as dd/mm/yyyy (e.g. 14/02/2024).")
            return

        self.config_data["name_male"] = self.e_name_male.get().strip() or "Him"
        self.config_data["name_female"] = self.e_name_female.get().strip() or "Her"
        self.config_data["dob_male"] = self.e_dob_male.get().strip()
        self.config_data["dob_female"] = self.e_dob_female.get().strip()
        self.config_data["start_date"] = self.e_start.get().strip()

        self.on_save(self.config_data)
        self.destroy()


# ------------------------------------------------------------------
# Anniversary entry dialog (add / edit a single event)
# ------------------------------------------------------------------
class AnniversaryEntryDialog(tk.Toplevel):
    def __init__(self, master, initial=None):
        super().__init__(master)
        self.title("Anniversary")
        self.resizable(False, False)
        self.configure(bg="#fff0f5")
        self.result = None
        initial = initial or {}

        pad = {"padx": 10, "pady": 6}
        ttk.Label(self, text="Event title:").grid(row=0, column=0, sticky="w", **pad)
        self.e_title = ttk.Entry(self, width=26)
        self.e_title.insert(0, initial.get("title", ""))
        self.e_title.grid(row=0, column=1, **pad)

        ttk.Label(self, text="Date (dd/mm/yyyy):").grid(row=1, column=0, sticky="w", **pad)
        self.e_date = ttk.Entry(self, width=26)
        self.e_date.insert(0, initial.get("date", ""))
        self.e_date.grid(row=1, column=1, **pad)

        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text="OK", command=self._ok).pack(side="left", padx=8)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(side="left", padx=8)

        self.grab_set()
        self.wait_window(self)

    def _ok(self):
        title = self.e_title.get().strip()
        date_str = self.e_date.get().strip()
        if not title:
            messagebox.showerror("Missing information", "Please enter an event title.")
            return
        try:
            parse_ddmmyyyy(date_str)
        except ValueError:
            messagebox.showerror("Invalid format", "Please enter the date as dd/mm/yyyy (e.g. 14/02/2024).")
            return
        self.result = {"title": title, "date": date_str}
        self.destroy()


# ------------------------------------------------------------------
# Anniversary list dialog (add / edit / delete events), opened from
# the hamburger menu. Purely a management screen - nothing from here
# is drawn on the main screen.
# ------------------------------------------------------------------
class AnniversaryDialog(tk.Toplevel):
    def __init__(self, master, config, on_save):
        super().__init__(master)
        self.title("Anniversaries")
        self.resizable(False, False)
        self.configure(bg="#fff0f5")
        self.grab_set()
        self.config_data = config
        self.on_save = on_save
        self.items = [dict(it) for it in config.get("anniversaries", [])]

        frame = ttk.Frame(self)
        frame.pack(padx=12, pady=12, fill="both", expand=True)

        columns = ("title", "date")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", height=8)
        self.tree.heading("title", text="Event")
        self.tree.heading("date", text="Date (dd/mm/yyyy)")
        self.tree.column("title", width=190)
        self.tree.column("date", width=130)
        self.tree.pack(side="top", fill="both", expand=True)
        self._reload_tree()

        action_frame = ttk.Frame(frame)
        action_frame.pack(pady=8)
        ttk.Button(action_frame, text="Add", command=self.add_item).pack(side="left", padx=4)
        ttk.Button(action_frame, text="Edit", command=self.edit_item).pack(side="left", padx=4)
        ttk.Button(action_frame, text="Delete", command=self.delete_item).pack(side="left", padx=4)

        bottom = ttk.Frame(self)
        bottom.pack(pady=(0, 12))
        ttk.Button(bottom, text="Save", command=self.save).pack(side="left", padx=8)
        ttk.Button(bottom, text="Close", command=self.destroy).pack(side="left", padx=8)

    def _reload_tree(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        for it in self.items:
            self.tree.insert("", "end", values=(it.get("title", ""), it.get("date", "")))

    def add_item(self):
        result = AnniversaryEntryDialog(self).result
        if result:
            self.items.append(result)
            self._reload_tree()

    def edit_item(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Please select an item to edit.")
            return
        idx = self.tree.index(sel[0])
        result = AnniversaryEntryDialog(self, initial=self.items[idx]).result
        if result:
            self.items[idx] = result
            self._reload_tree()

    def delete_item(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Please select an item to delete.")
            return
        idx = self.tree.index(sel[0])
        if messagebox.askyesno("Confirm", "Delete this anniversary?"):
            del self.items[idx]
            self._reload_tree()

    def save(self):
        self.config_data["anniversaries"] = self.items
        self.on_save(self.config_data)
        self.destroy()


# ------------------------------------------------------------------
# Main App
# ------------------------------------------------------------------
class LoveCounterApp(tk.Tk):
    CANVAS_W = 480
    CANVAS_H = 720
    AVATAR_SIZE = 100
    RING_SIZE = 300

    def __init__(self):
        super().__init__()
        self.title("Love Counter")
        self.geometry(f"{self.CANVAS_W}x{self.CANVAS_H}")
        self.resizable(False, False)
        self.configure(bg="#fff0f5")

        self.config_data = self.load_config()

        # Tray-related state
        self.tray_icon = None
        self._tray_notice_shown = False
        self._quitting = False

        # Popup menu that appears from the hamburger (☰) icon instead of a
        # native OS menu bar, so it feels more like a mobile app.
        self.popup_menu = tk.Menu(self, tearoff=0)
        self.popup_menu.add_command(label="⚙️  Settings", command=self.open_settings)
        self.popup_menu.add_command(label="💞  Anniversaries", command=self.open_anniversaries)
        self.popup_menu.add_separator()
        self.popup_menu.add_command(label="Quit", command=self.quit_app)

        self.canvas = tk.Canvas(self, width=self.CANVAS_W, height=self.CANVAS_H,
                                 highlightthickness=0, bg="#fff0f5")
        self.canvas.pack(fill="both", expand=True)

        self._img_refs = []  # keep references so images aren't garbage collected
        self.render()

        # Check birthdays / anniversaries once on startup, then re-check
        # every hour together with the day-count auto-refresh (a guard
        # inside check_and_notify prevents duplicate notifications on the
        # same day).
        self.check_and_notify()

        # auto-refresh once an hour so the day count stays current
        self.after(3600_000, self._auto_refresh)

        # Clicking the window's X button hides to the system tray instead
        # of closing the app - the app only truly quits via the ☰ menu's
        # "Quit" item (or the tray icon's own "Quit").
        self.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self._setup_tray()

    # ---------------- config ----------------
    def load_config(self):
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                cfg = dict(DEFAULT_CONFIG)
                cfg.update(data)
                return cfg
            except Exception:
                pass
        return dict(DEFAULT_CONFIG)

    def save_config(self):
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(self.config_data, f, ensure_ascii=False, indent=2)

    def open_settings(self):
        SettingsDialog(self, self.config_data, self.on_settings_saved)

    def open_anniversaries(self):
        AnniversaryDialog(self, self.config_data, self.on_settings_saved)

    def on_settings_saved(self, new_config):
        self.config_data = new_config
        self.save_config()
        self.render()
        self.check_and_notify()

    def _auto_refresh(self):
        self.render()
        self.check_and_notify()
        self.after(3600_000, self._auto_refresh)

    # ---------------- menu ----------------
    def show_menu(self, event=None):
        try:
            x = self.winfo_rootx() + 20
            y = self.winfo_rooty() + 50
            self.popup_menu.tk_popup(x, y)
        finally:
            self.popup_menu.grab_release()

    # ---------------- system tray (run in background) ----------------
    def _setup_tray(self):
        """Start a system tray icon in a background thread so the app can
        keep running (and keep notifying) after the window is closed.
        No-op if the optional 'pystray' package isn't installed."""
        if not _pystray_available:
            return
        try:
            image = make_tray_icon_image()
            menu = pystray.Menu(
                pystray.MenuItem("Open Love Counter", self._tray_show, default=True),
                pystray.MenuItem("Quit", self._tray_quit),
            )
            self.tray_icon = pystray.Icon("love_counter", image, "Love Counter", menu)
            threading.Thread(target=self.tray_icon.run, daemon=True).start()
        except Exception:
            # If the tray backend fails to start (e.g. no tray support on
            # this Linux desktop environment), just fall back to a normal
            # window - hide_to_tray() will detect tray_icon is None/broken.
            self.tray_icon = None

    def _tray_show(self, icon=None, item=None):
        # Runs on the tray/pystray thread - hop back to the Tk main thread.
        self.after(0, self._show_window)

    def _show_window(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def _tray_quit(self, icon=None, item=None):
        self.after(0, self.quit_app)

    def hide_to_tray(self):
        """Called when the user clicks the window's X button."""
        if not _pystray_available or self.tray_icon is None:
            # No tray support available: closing the window is the app's
            # only way to stop, so behave like a normal app in that case
            # (after letting the user know how to get background mode).
            messagebox.showinfo(
                "Background mode unavailable",
                "To let the app run in the background with a system tray "
                "icon, install:\n\npip install pystray\n\n"
                "For now, the app will close normally."
            )
            self.quit_app()
            return

        self.withdraw()
        if not self._tray_notice_shown:
            send_notification(
                "Love Counter is running in the background 💌",
                "The app keeps running so it can notify you on time. "
                "Click the tray icon to open it again."
            )
            self._tray_notice_shown = True

    def quit_app(self):
        """The only path that truly closes the app - via the ☰ menu's
        'Quit' item, or the tray icon's own 'Quit' item."""
        if self._quitting:
            return
        self._quitting = True
        if self.tray_icon is not None:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.destroy()

    # ---------------- notifications ----------------
    def check_and_notify(self):
        """Compare today's day/month against both birthdays and every saved
        anniversary. Unlike a simple once-per-day flag, this tracks
        "already notified" per HOUR (e.g. '2026-07-30T14'), so as long as
        the app keeps running and refreshing hourly, a matching event will
        notify again every hour throughout that whole day - exactly like a
        reminder that repeats until the day is over. The tracker resets
        automatically when the calendar day changes."""
        cfg = self.config_data
        now = datetime.now()
        today = now.date()
        today_key = today.strftime("%Y-%m-%d")
        hour_key = f"{today_key}T{now.hour:02d}"

        # Reset the "already notified" tracker whenever the day rolls over.
        if cfg.get("last_notified_date") != today_key:
            cfg["last_notified_date"] = today_key
            cfg["notified_events_today"] = []

        already_notified = set(cfg.get("notified_events_today", []))
        new_events = []       # display labels not yet notified this hour
        new_keys = []         # matching "event_id@hour" keys to record

        birthday_checks = (
            ("birthday_male", f"{cfg.get('name_male', 'Him')}'s birthday", cfg.get("dob_male", "")),
            ("birthday_female", f"{cfg.get('name_female', 'Her')}'s birthday", cfg.get("dob_female", "")),
        )
        for event_id, label, dob_str in birthday_checks:
            try:
                d = parse_ddmmyyyy(dob_str)
                if (d.month, d.day) == (today.month, today.day):
                    key = f"{event_id}@{hour_key}"
                    if key not in already_notified:
                        new_events.append(label)
                        new_keys.append(key)
            except Exception:
                pass

        for idx, item in enumerate(cfg.get("anniversaries", [])):
            event_id = f"anniv_{idx}_{item.get('title', '')}_{item.get('date', '')}"
            try:
                d = parse_ddmmyyyy(item.get("date", ""))
                if (d.month, d.day) == (today.month, today.day):
                    key = f"{event_id}@{hour_key}"
                    if key not in already_notified:
                        new_events.append(item.get("title", "an anniversary"))
                        new_keys.append(key)
            except Exception:
                pass

        if new_events:
            message = "Today is " + ", ".join(new_events) + "! 💕"
            send_notification("Love Counter 💌", message)
            already_notified.update(new_keys)
            cfg["notified_events_today"] = list(already_notified)

        self.save_config()

    # ---------------- pill badge helper ----------------
    def _pill_size(self, text, font):
        tw = font.measure(text)
        th = font.metrics("linespace")
        return tw + 26, th + 13

    def _draw_pill(self, cx, cy, text, fill, font, text_color="white"):
        tw = font.measure(text)
        th = font.metrics("linespace")
        w, h = tw + 26, th + 13
        r = h / 2
        x0, y0 = cx - w / 2, cy - h / 2
        x1, y1 = cx + w / 2, cy + h / 2
        self.canvas.create_rectangle(x0 + r, y0, x1 - r, y1, fill=fill, outline="")
        self.canvas.create_oval(x0, y0, x0 + 2 * r, y1, fill=fill, outline="")
        self.canvas.create_oval(x1 - 2 * r, y0, x1, y1, fill=fill, outline="")
        self.canvas.create_text(cx, cy + 1, text=text, fill=text_color, font=font)
        return w

    # ---------------- rendering ----------------
    def render(self):
        self.canvas.delete("all")
        self._img_refs.clear()
        cfg = self.config_data

        # --- Background ---
        bg_path = cfg.get("background") or ""
        if bg_path and os.path.exists(bg_path):
            bg_img = make_background_image(bg_path, self.CANVAS_W, self.CANVAS_H)
        else:
            bg_img = self._default_gradient_bg()
        self._img_refs.append(bg_img)
        self.canvas.create_image(0, 0, anchor="nw", image=bg_img)

        # --- Title ---
        self.canvas.create_text(self.CANVAS_W // 2, 36, text="OUR LOVE STORY",
                                 font=("Segoe UI", 15, "bold"), fill="white")

        # --- Hamburger menu button (top-left), replaces the native menu bar ---
        hx, hy = 28, 30
        for i in range(3):
            self.canvas.create_line(hx - 10, hy - 6 + i * 6, hx + 10, hy - 6 + i * 6,
                                     fill="white", width=2, tags="hamburger_btn",
                                     capstyle="round")
        # invisible larger hit-area so the icon is easy to tap
        self.canvas.create_rectangle(hx - 18, hy - 18, hx + 18, hy + 18,
                                      fill="", outline="", tags="hamburger_btn")
        self.canvas.tag_bind("hamburger_btn", "<Button-1>", self.show_menu)

        # --- Avatars: him (left) & her (right) ---
        avatar_y = 100
        left_x = 100
        right_x = self.CANVAS_W - 100

        male_avatar_path = cfg.get("avatar_male") or ""
        female_avatar_path = cfg.get("avatar_female") or ""
        male_img = make_circle_image(male_avatar_path if os.path.exists(male_avatar_path) else "",
                                      self.AVATAR_SIZE)
        female_img = make_circle_image(female_avatar_path if os.path.exists(female_avatar_path) else "",
                                        self.AVATAR_SIZE)
        self._img_refs.extend([male_img, female_img])
        self.canvas.create_image(left_x, avatar_y, image=male_img)
        self.canvas.create_image(right_x, avatar_y, image=female_img)

        # --- Names ---
        name_y = avatar_y + self.AVATAR_SIZE // 2 + 22
        self.canvas.create_text(left_x, name_y, text=cfg.get("name_male", ""),
                                 font=("Segoe UI", 12, "bold"), fill="white")
        self.canvas.create_text(right_x, name_y, text=cfg.get("name_female", ""),
                                 font=("Segoe UI", 12, "bold"), fill="white")

        # --- Age + zodiac pill badges, with a heart in the middle ---
        badge_y = name_y + 34
        heart_y = badge_y - 16

        try:
            dob_male = parse_ddmmyyyy(cfg.get("dob_male", ""))
            age_male = get_age(dob_male)
            zodiac_male = get_zodiac(dob_male.day, dob_male.month)
        except Exception:
            age_male, zodiac_male = None, None

        try:
            dob_female = parse_ddmmyyyy(cfg.get("dob_female", ""))
            age_female = get_age(dob_female)
            zodiac_female = get_zodiac(dob_female.day, dob_female.month)
        except Exception:
            age_female, zodiac_female = None, None

        pill_font = tkfont.Font(family="Segoe UI", size=11, weight="bold")

        self.canvas.create_text(self.CANVAS_W // 2, heart_y, text="\u2764",
                                 font=("Segoe UI", 20), fill="#ff4d6d")

        gap = 8
        if age_male is not None:
            age_m_text = f"\u2642 {age_male}"
            zod_m_text = f"{ZODIAC_SYMBOLS.get(zodiac_male, '')} {zodiac_male}"
            w_am = self._pill_size(age_m_text, pill_font)[0]
            w_zm = self._pill_size(zod_m_text, pill_font)[0]
            block_w = w_am + gap + w_zm
            left_edge = left_x - block_w / 2
            self._draw_pill(left_edge + w_am / 2, badge_y, age_m_text, "#54c9dc", pill_font)
            self._draw_pill(left_edge + w_am + gap + w_zm / 2, badge_y, zod_m_text, "#b18be0", pill_font)

        if age_female is not None:
            age_f_text = f"\u2640 {age_female}"
            zod_f_text = f"{ZODIAC_SYMBOLS.get(zodiac_female, '')} {zodiac_female}"
            w_af = self._pill_size(age_f_text, pill_font)[0]
            w_zf = self._pill_size(zod_f_text, pill_font)[0]
            block_w = w_af + gap + w_zf
            left_edge = right_x - block_w / 2
            self._draw_pill(left_edge + w_af / 2, badge_y, age_f_text, "#ff9f80", pill_font)
            self._draw_pill(left_edge + w_af + gap + w_zf / 2, badge_y, zod_f_text, "#b18be0", pill_font)

        # --- Love ring counter (center of the app), text baked in with
        # partial transparency so it sinks into the background photo ---
        try:
            start = parse_ddmmyyyy(cfg.get("start_date", ""))
            today = date.today()
            days = (today - start).days
        except Exception:
            days = None

        if days is None:
            fall_text, number_text, sub_text = "", "--", "set your start date"
        elif days < 0:
            fall_text, number_text, sub_text = "counting down", f"{abs(days)}", "days to go"
        else:
            fall_text, number_text, sub_text = "fall in love", f"{days}", "days"

        ring_img = make_love_ring(self.RING_SIZE, fall_text=fall_text,
                                   number_text=number_text, sub_text=sub_text)
        ring_photo = ImageTk.PhotoImage(ring_img)
        self._img_refs.append(ring_photo)
        ring_cx = self.CANVAS_W // 2
        ring_cy = badge_y + 40 + self.RING_SIZE // 2
        self.canvas.create_image(ring_cx, ring_cy, image=ring_photo)

        # --- Hint ---
        self.canvas.create_text(self.CANVAS_W // 2, self.CANVAS_H - 22,
                                 text="Tap the ☰ icon to edit",
                                 font=("Segoe UI", 9), fill="#eeeeee")

    def _default_gradient_bg(self):
        img = Image.new("RGB", (self.CANVAS_W, self.CANVAS_H), (255, 255, 255))
        top = (255, 154, 158)
        bottom = (250, 208, 196)
        for y in range(self.CANVAS_H):
            ratio = y / self.CANVAS_H
            r = int(top[0] + (bottom[0] - top[0]) * ratio)
            g = int(top[1] + (bottom[1] - top[1]) * ratio)
            b = int(top[2] + (bottom[2] - top[2]) * ratio)
            for x in range(0, self.CANVAS_W, 4):  # step by 4px for speed
                img.paste((r, g, b), (x, y, min(x + 4, self.CANVAS_W), y + 1))
        return ImageTk.PhotoImage(img)


if __name__ == "__main__":
    app = LoveCounterApp()
    try:
        app.mainloop()
    finally:
        # Make sure the background tray thread doesn't linger if the
        # process exits some other way (e.g. Ctrl+C in the terminal).
        if getattr(app, "tray_icon", None) is not None:
            try:
                app.tray_icon.stop()
            except Exception:
                pass
