# 💕 Love Counter App

A desktop app that counts the number of days you've been together, inspired by the
"inLove" app. Shows both partners' avatars, ages, zodiac signs, a love-day ring
counter, lets you manage anniversaries, and automatically sends notifications for
birthdays and anniversaries.

## Features

- Love-day ring counter (counting from a start date you set).
- Circular avatars and a custom background photo for both partners.
- Automatically computed age and zodiac sign from each birth date.
- A ☰ hamburger-style menu (like a mobile app) instead of a traditional menu bar:
  - **Settings**: names, birth dates, relationship start date, avatars, background photo.
  - **Anniversaries**: add / edit / delete any custom anniversary dates.
- Push notifications on birthdays or anniversaries, repeating every hour throughout
  that day.
- Runs in the background with a system tray icon: closing the window (X button)
  doesn't quit the app, it just hides it to the tray so reminders keep firing. The
  app only truly quits via **Quit** in the ☰ menu (or the tray icon's own menu).

## Requirements

- Python 3.9 or later.
- OS: Windows, macOS, or Linux (with a desktop environment for the window / tray icon).

## Installation

1. Download `love_counter_app7.py` and `requirements.txt` into the same folder.

2. (Recommended) Create a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   ```

3. Install the required packages:

   ```bash
   pip install -r requirements.txt
   ```

4. `tkinter` is **not** installed via `pip` - it ships with Python on Windows/macOS.
   On Linux (Ubuntu/Debian), if you get an error that `tkinter` is missing, install it
   with:

   ```bash
   sudo apt install python3-tk
   ```

## Running the app

```bash
python3 love_counter_app7.py
```

On first launch, the app shows placeholder values - tap the ☰ icon in the top-left
corner to open **Settings** and fill in your own information.

## Where your data is stored

The app creates a `love_app_assets/` folder next to the `.py` file to store:

- `config.json` - all your settings (names, birth dates, start date, list of
  anniversaries, image paths, etc.).
- Copies of any avatar / background images you choose through the **Settings** dialog.

To reset everything, just delete the `love_app_assets/` folder.

## Using the ☰ menu

- **Settings**: edit names, birth dates, relationship start date, avatars, background photo.
- **Anniversaries**: click **Add** to create a new entry (event title + date as
  `dd/mm/yyyy`), select a row and click **Edit** / **Delete** to modify it, and make
  sure to click **Save** to persist your changes.
- **Quit**: fully closes the app (also stops the tray icon if it's running).

## Notifications & background mode (tray icon)

- Install `plyer` for native system push notifications (already listed in
  `requirements.txt`). If not installed, the app falls back to `notify-send` on
  Linux, or an in-app popup.
- Install `pystray` so the app can keep running in the background with a system
  tray icon when the window is closed. If not installed, clicking the X button
  closes the app normally (no background mode).
- A notification for a given event (birthday/anniversary) repeats every hour
  throughout that day, as long as the app keeps running (even hidden in the tray).

### OS-specific notes

| OS | Notifications (plyer) | Tray icon (pystray) |
|---|---|---|
| Windows | Works out of the box | Works out of the box |
| macOS | Works out of the box | Works out of the box |
| Linux | Requires the `dbus-python` package, or the app automatically falls back to the `notify-send` command available on most desktops | Depends on the desktop environment - GNOME does **not** show tray icons by default unless you install the "AppIndicator and KStatusNotifierItem Support" extension; KDE/XFCE usually support it out of the box |

If you want `plyer` to use dbus directly on Linux instead of the `notify-send` fallback:

```bash
sudo apt install python3-dbus
# or inside a virtual environment:
pip install dbus-python
```

## Troubleshooting

- **No tray icon appears after closing the window (Linux/GNOME)**: install the
  AppIndicator extension, or switch to a different desktop environment (KDE,
  XFCE, etc.) - this is a GNOME limitation, not an app bug.
- **"Invalid format" error for dates**: always enter dates as `dd/mm/yyyy`, e.g.
  `14/02/2024`.
- **Images don't show up**: the app copies any image you pick in Settings into
  `love_app_assets/`, so moving/deleting the original file afterwards is fine -
  but make sure the file existed and was readable at the time you selected it.
- **Want the app to start automatically with your computer** (so it's always
  running and can notify you on time without opening it manually): add it to your
  OS's startup items (Startup folder on Windows, a LaunchAgent on macOS, or
  `systemd`/`crontab @reboot` on Linux).
