# Batmon

A GTK4 battery monitor for Linux with a clear discharge and charge chart.

![Batmon window: discharge chart with forecast](docs/screenshot.png)

## Why it exists

The main idea, and the reason it was built: **see the whole discharge or charge on a single timeline** — how much time has passed since the start and how much is predicted to remain.

- The solid line is what has already happened.
- The dashed line is the forecast: down to 0% when discharging, up to 100% when charging.
- The dot and the vertical line where they meet mark "now".
- The header gives the same in numbers: `until empty: 1h 51m · on battery: 43m`.

The chart starts at the last full charge. The solid line left of "now" and the dashed line to the right show at a glance how far along you are.

## Other features

- Green segments are measured; gray ones are gaps in the data longer than 10 minutes (suspend, for example).
- History survives app restarts: it is stored in SQLite and backfilled from UPower's own history.
- Charge cycle count and battery health (current vs. design capacity).
- Optional line smoothing (**Smooth**) and measurement points (**Show points**).

## Requirements

Linux with UPower, Python 3.10+, GTK4 and PyGObject. On Ubuntu, Debian and Linux Mint:

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 upower
```

## Run

```bash
git clone https://github.com/Aleksandr-Kai/batmon.git
cd batmon
PYTHONPATH=src python3 -m batmon
```

## Add to the applications menu

Run this from the project folder. Do not move the folder afterwards: the app runs from the sources.

```bash
mkdir -p ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/scalable/apps
printf '#!/bin/sh\nPYTHONPATH="%s/src" exec python3 -m batmon "$@"\n' "$PWD" > ~/.local/bin/batmon
chmod +x ~/.local/bin/batmon
sed "s|^Exec=.*|Exec=$HOME/.local/bin/batmon|" data/applications/dev.batmon.Batmon.desktop > ~/.local/share/applications/dev.batmon.Batmon.desktop
cp data/icons/dev.batmon.Batmon.svg ~/.local/share/icons/hicolor/scalable/apps/
```

## Where data is stored

| File | Contents |
| --- | --- |
| `~/.local/share/batmon/history.sqlite3` | charge history |
| `~/.local/share/batmon/raw_poll.log` | debug log of every poll (grows without limit) |
| `~/.config/batmon/settings.json` | settings |
