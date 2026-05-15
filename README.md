# 📺 YTShow

A cinematic, native Linux app for managing and watching YouTube playlists — with offline download support and a fully featured media player.

---

## Features

- **Show Library** — Add YouTube playlists as "shows" with thumbnail art
- **Episode Browser** — Grid view of all episodes with thumbnail backgrounds and watch progress
- **Streaming** — Watch any episode directly from YouTube via yt-dlp stream extraction
- **Offline Mode** — Download individual episodes or entire shows for offline viewing
- **Media Player** — Embedded libmpv player with seek bar, volume, pause, ±10s jump, fullscreen
- **Watch Tracking** — Progress saved per episode, "watched" badge shown on completion
- **Animated Navigation** — Slide transitions between shows → episodes → player
- **Cinematic Design** — Dark theme, thumbnail backdrop on every screen

---

## Stack

| Layer | Technology |
|---|---|
| UI Framework | GTK4 + libadwaita (Python) |
| YouTube | yt-dlp |
| Media Player | libmpv via python-mpv |
| Database | SQLite |
| Language | Python 3.10+ |

---

## Installation

### 1. System dependencies

```bash
# Ubuntu / Debian
sudo apt install \
    python3 python3-pip \
    python3-gi python3-gi-cairo \
    gir1.2-gtk-4.0 gir1.2-adw-1 \
    libmpv-dev mpv

# Fedora
sudo dnf install \
    python3 python3-pip \
    python3-gobject \
    gtk4 libadwaita \
    mpv-libs-devel mpv
```

### 2. Python packages

```bash
pip3 install --user yt-dlp mpv
```

### 3. Clone and run

```bash
git clone <repo>
cd ytshow
chmod +x run.sh
./run.sh
```

---

## Project Structure

```
ytshow/
├── main.py                  # App entry point
├── run.sh                   # Install + launch script
├── setup.py                 # Packaging
├── ytshow.desktop           # Linux desktop integration
└── src/
    ├── core/
    │   ├── database.py      # SQLite storage
    │   └── youtube.py       # yt-dlp integration
    ├── ui/
    │   ├── main_window.py   # Navigation stack
    │   ├── shows_view.py    # Home screen
    │   ├── add_show_dialog.py
    │   ├── episodes_view.py # Episode grid
    │   ├── player_view.py   # MPV player
    │   └── thumbnail_box.py # Reusable thumbnail widget
    └── assets/
        └── style.css        # Cinematic dark theme
```

---

## Adding a Show

1. Click **＋ Add Show**
2. Paste a YouTube playlist URL like:
   `https://www.youtube.com/playlist?list=PLxxxxxx`
3. The app fetches all episode metadata automatically

---

## Data Storage

All data is stored in `~/.local/share/ytshow/`:
- `ytshow.db` — SQLite database
- `downloads/` — Offline episode files
- `thumbs/` — Cached thumbnails

---

## Controls

| Action | Control |
|---|---|
| Play/Pause | ⏸ button |
| Seek | Drag seek bar |
| Jump ±10s | ⏪ / ⏩ |
| Volume | Slider |
| Fullscreen | ⛶ button |

---

## Troubleshooting

**No video in player** — Ensure `libmpv` is installed: `sudo apt install mpv libmpv-dev` and `pip3 install mpv`

**Playlist not found** — Make sure the playlist is public or unlisted (not private)

**Download fails** — Check disk space in `~/.local/share/ytshow/downloads/`
