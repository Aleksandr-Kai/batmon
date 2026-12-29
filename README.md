# Batmon

A GTK4 battery monitor for Linux with a clear discharge and charge chart.

![Batmon window: discharge chart with forecast](docs/screenshot.png)

## Why it exists

The main idea, and the reason it was built: **see the whole discharge or charge on a single timeline** — how much time has passed since the start and how much is predicted to remain.

- The solid line is what has already happened.
- The dashed line is the forecast: down to 0% when discharging, up to 100% when charging.
- The dot and the vertical line where they meet mark "now".
- The header gives the same in numbers: `until empty: 1h 51m · on battery: 43m`.

The chart starts when you unplug after the last full charge; time spent sitting at 100% on the charger is not drawn. The solid line left of "now" and the dashed line to the right show at a glance how far along you are.

## Other features

- Green segments are measured; gray ones are gaps in the data longer than 10 minutes (suspend, for example).
- History survives app restarts: it is stored in SQLite and backfilled from UPower's own history.
- Charge cycle count and battery health (current vs. design capacity).
- Optional line smoothing (**Smooth**) and measurement points (**Show points**).

## Install

### Any distribution (Flatpak)

```bash
curl -fLo /tmp/batmon.flatpak https://github.com/Aleksandr-Kai/batmon/releases/latest/download/batmon.flatpak && flatpak install --user /tmp/batmon.flatpak
```

You need [Flatpak](https://flatpak.org/setup/) and UPower. The GNOME runtime with Python and GTK is downloaded from Flathub automatically. To remove: `flatpak uninstall dev.batmon.Batmon`.

### Debian, Ubuntu, Linux Mint (.deb)

Download [batmon.deb](https://github.com/Aleksandr-Kai/batmon/releases/latest/download/batmon.deb), then:

```bash
sudo apt install ./batmon.deb
```

To remove: `sudo apt remove batmon`.

After installing, open **Batmon** from the applications menu.

## Development

Run from a source checkout:

```bash
PYTHONPATH=src python3 -m batmon
```

Build the package into `dist/`:

```bash
packaging/build-deb.sh 0.2.1
```

Pushing a `v*` tag builds both packages on GitHub Actions and publishes a release.

## Where data is stored

The Flatpak version keeps the same files under `~/.var/app/dev.batmon.Batmon/`.

| File | Contents |
| --- | --- |
| `~/.local/share/batmon/history.sqlite3` | charge history |
| `~/.local/share/batmon/raw_poll.log` | debug log of every poll (grows without limit) |
| `~/.config/batmon/settings.json` | settings |
