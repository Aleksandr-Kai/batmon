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

## Install

```bash
git clone https://github.com/Aleksandr-Kai/batmon.git
./batmon/install.sh
```

Then open **Batmon** from the applications menu. The downloaded folder is no longer needed.

If something is missing, the script prints the command to install it.

To update, download again and rerun the script. To remove:

```bash
./batmon/install.sh --uninstall
```

## Where data is stored

| File | Contents |
| --- | --- |
| `~/.local/share/batmon/history.sqlite3` | charge history |
| `~/.local/share/batmon/raw_poll.log` | debug log of every poll (grows without limit) |
| `~/.config/batmon/settings.json` | settings |
