<p align="center">
  <img src="docs/media/hero.webp" width="100%" alt="Tower // Hunter: the Ringmast4r top hat turns in the middle of three cell towers and one small mast in red, and the link from the hat goes from one to the next">
</p>

<p align="center"><b>RINGMAST4R</b>&nbsp;&nbsp;·&nbsp;&nbsp;V3.0 SIMTRACK&nbsp;&nbsp;·&nbsp;&nbsp;1 READING EVERY 6 SECONDS&nbsp;&nbsp;·&nbsp;&nbsp;25 LTE BANDS&nbsp;&nbsp;·&nbsp;&nbsp;3 KINDS OF ALERT</p>

<p align="center">
<a href="#-what_is_this"><img src="https://img.shields.io/badge/Version-3.0_SimTrack-1C6879?style=for-the-badge&labelColor=000000" alt="Version 3.0, SimTrack"></a>
<a href="#-what_you_need"><img src="https://img.shields.io/badge/Runs_on-Linux_%2B_ModemManager-000000?style=for-the-badge&labelColor=000000" alt="Runs on Linux with ModemManager"></a>
<a href="#-alerts"><img src="https://img.shields.io/badge/Alerts-3_kinds-1C6879?style=for-the-badge&labelColor=000000" alt="3 kinds of alert"></a>
<a href="#-database_schema"><img src="https://img.shields.io/badge/Log-SQLite_%2B_CSV-000000?style=for-the-badge&labelColor=000000" alt="The log is a SQLite database and CSV files"></a>
<a href="#-tech_stack---full"><img src="https://img.shields.io/badge/Python-standard_library_only-1C6879?style=for-the-badge&labelColor=000000" alt="Python, standard library only"></a>
<a href="#-license"><img src="https://img.shields.io/badge/Licence-view_only-000000?style=for-the-badge&labelColor=000000" alt="Licence: view only"></a>
</p>

<p align="center">
<a href="https://github.com/Ringmast4r/Tower-Hunter/stargazers"><img src="https://img.shields.io/github/stars/Ringmast4r/Tower-Hunter?style=flat-square&color=1C6879&labelColor=000000" alt="Stars"></a>
<a href="https://github.com/Ringmast4r/Tower-Hunter/network/members"><img src="https://img.shields.io/github/forks/Ringmast4r/Tower-Hunter?style=flat-square&color=1C6879&labelColor=000000" alt="Forks"></a>
<a href="https://github.com/Ringmast4r/Tower-Hunter/commits/main"><img src="https://img.shields.io/github/last-commit/Ringmast4r/Tower-Hunter?style=flat-square&color=1C6879&labelColor=000000" alt="Last commit"></a>
</p>

<br>

<a id="what-this-is"></a>
## `> what_is_this`

```text
you@handheld:~$ cat tower-hunter.txt

  NAME:      Tower // Hunter (TowerHunter v3.0, SimTrack)
  READS:     your own modem through ModemManager, and GPS
  WRITES:    every serving cell to a SQLite database and a CSV file for the day
  FLAGS:     rapid tower changes, a country code that is not a US one, a signal that is too strong
  SHOWS:     a live dashboard on port 8888 and a viewer for old data on port 8889
  STATUS:    [ 3.0 ] tested on a ClockworkPi DevTerm running Kali Linux
```

Tower // Hunter is a field tool for a Linux handheld with a cellular modem. Every six seconds it asks the modem which cell is serving it, puts the GPS fix next to the answer, and writes both down. It raises an alert when the pattern looks like something other than an ordinary tower, such as an IMSI catcher (a "Stingray").

It only listens to your own modem's connection. It sends nothing and it attacks nothing.

`Linux` [`Python`](https://www.python.org/) [`ModemManager`](https://www.freedesktop.org/wiki/Software/ModemManager/) [`gpsd`](https://gpsd.gitlab.io/gpsd/) `SQLite` `LTE` `Cellular` `Monitoring` - Cell tower logger and anomaly detector for Linux mobile devices.

**What it is for**

- Security research, and looking for IMSI catchers
- Mapping towers and coverage
- Mobile network research and teaching
- Watching how handovers happen while you travel

<br>

## `> screens`

<p align="center"><img src="docs/media/demo.webp" width="100%" alt="The live dashboard during a drive: the line across the top changes band, channel, site and sector at each handover, then a mast takes the modem, the signal jumps to 100 percent and three kinds of alert appear; the list of towers and the scan history follow"></p>

The real `towerhunter.py` and the real `dashboard.html`, filmed on a made-up modem: 26 readings of a drive past three towers and one mast that does not belong, two and a half minutes on the program's clock. **Nothing in the pictures on this page is real:** the carrier, the towers, the SIM, the phone number, the addresses and the road are invented in [`tools/readme/modem.py`](tools/readme/modem.py), and the road starts at the middle of the contiguous United States.

<br>

<a id="features"></a>
## `> what_it_does`

<p align="center"><img src="docs/media/tile-serving-cell.webp" width="100%" alt="Every reading, down to the sector: the line across the top of the dashboard and the Current Tower card with band, channel, both frequencies, site and sector"></p>
<p align="center"><img src="docs/media/tile-signal-and-place.webp" width="100%" alt="How loud it was, and where you were: the Signal Strength card with RSRP, RSRQ, RSSI and SINR, and the GPS Position card"></p>
<p align="center"><img src="docs/media/tile-alerts.webp" width="100%" alt="Three things that look wrong: the Alerts card with RAPID_TOWER_CHANGE, UNUSUAL_MCC and STRONG_SIGNAL, over the Current Tower card of a mast that sends 001.01"></p>
<p align="center"><img src="docs/media/tile-towers.webp" width="100%" alt="Every tower it has met: the entry of one cell with its operator, first seen, last seen, times seen and average position"></p>
<p align="center"><img src="docs/media/tile-log.webp" width="100%" alt="Nothing is thrown away: the scan history with the alerts in red, and the last lines of the day's CSV file"></p>
<p align="center"><img src="docs/media/tile-viewer.webp" width="100%" alt="Read it back without the modem: viewer.py with the totals and the latest reading"></p>
<p align="center"><img src="docs/media/tile-terminal.webp" width="100%" alt="On the handheld, or from the next room: what towerhunter.py prints, one line for each reading and one for each alert"></p>

<br>

<a id="what-this-is-not"></a>
## `> what_this_is_not`

- **Not a hacking tool.** It passively watches your own device's cellular connection.
- **Not cross-platform.** It only runs on Linux with ModemManager.
- **Not a consumer app.** It needs specific hardware (a cellular modem, GPS) and some knowledge of Linux.
- **Not for Windows or macOS.** The viewer can show old data there, but collecting needs Linux.
- **Not proof.** An alert says where to look. See [`> alerts`](#-alerts).

<br>

<a id="hardware-requirements"></a>
<a id="software-dependencies"></a>
## `> what_you_need`

| | |
|:--|:--|
| **A Linux device** | Tested on a ClockworkPi DevTerm running Kali Linux |
| **A cellular modem** | One that ModemManager (`mmcli`) supports. The band, channel and bandwidth come from the SIM7600's `AT+CPSI?` command |
| **GPS** | gpsd with a receiver, or the modem's own GPS: when gpsd is not running the program reads the fix from the modem |
| **Root** | The program calls `sudo mmcli` |

```bash
# Required packages
sudo apt install modemmanager gpsd gpsd-clients python3

# For remote mode only
sudo apt install sshpass
```

There is nothing to `pip install`: the program uses the Python standard library only.

<br>

<a id="usage"></a>
## `> usage`

**On the device with the modem**

```bash
# ModemManager must be running. gpsd too, if you use it
sudo systemctl start ModemManager
sudo systemctl start gpsd

# Tower positions and distances need a key from OpenCellID. Without it everything else still works
export OPENCELLID_KEY=your-key

python3 towerhunter.py
```

The dashboard is at `http://localhost:8888`, and at the device's address from any other machine on the network.

**From another machine**

Set your device's address and login at the top of `towerhunter-remote.py`:

```python
REMOTE_HOST = "10.0.0.15"  # Your device's IP
REMOTE_USER = "kali"
REMOTE_PASS = "kali"
```

```bash
python3 towerhunter-remote.py
```

It asks the device over SSH for every reading and keeps the database and the logs on the machine it runs on. `remote-viewer.py` is smaller still: it shows the device's live dashboard locally and passes every request on to the device.

**Old data only**

```bash
python3 viewer.py
```

The viewer is at `http://localhost:8889`.

<a id="files"></a>
**The files**

| File | What it is |
|:--|:--|
| `towerhunter.py` | The program. Runs on the device with the modem and GPS |
| `dashboard.html` | The live dashboard that `towerhunter.py` serves on port 8888 |
| `towerhunter-remote.py` | Remote mode. Runs on another machine and pulls the readings over SSH |
| `remote-viewer.py` | Shows the device's dashboard on another machine |
| `viewer.py` | The viewer. Browses old data without collecting |
| `start-towerhunter.sh`, `start-remote.sh`, `start-viewer.sh` | Launch scripts for the three |
| [`tools/readme/`](tools/readme) | Makes the pictures on this page |

<br>

<a id="alerts"></a>
## `> alerts`

| Alert | When | Severity |
|:--|:--|:--|
| `RAPID_TOWER_CHANGE` | 3 or more tower changes within 60 seconds | HIGH |
| `UNUSUAL_MCC` | The tower's Mobile Country Code is not one of the US codes, 310 to 316 | MEDIUM |
| `STRONG_SIGNAL` | RSRP stronger than -80 dBm: an unusually close tower | LOW |

Rapid tower changes or an unusually strong signal *could* mean an IMSI catcher. They can also come from:

- Driving through an area with many towers
- Being near a small cell or a DAS (distributed antenna system)
- A busy network balancing its load
- A building that causes frequent handovers

**Always look at an alert in its context before drawing a conclusion.**

<br>

<a id="web-interface"></a>
## `> web_interface`

**Live dashboard, port 8888.** The page is `dashboard.html` in this repo. It asks for new data every three seconds.

- The serving band, channel, frequencies, site and sector in one line across the top, with how long the sector has been held and the last band changes
- GPS lock, position and satellites
- Cards for the device, the connection, the current tower, signal, power, GPS, statistics, alerts and recent history
- Click the statistics card for every tower met. Click the tower in the title for the last 500 readings. Click the title for an explanation of every term

**Data viewer, port 8889.**

- Totals and the latest reading
- Recent readings
- Towers
- Alert history
- Export as JSON or CSV

<br>

<a id="api-endpoints"></a>
## `> api_endpoints`

| Endpoint | Served by | What it returns |
|:--|:--|:--|
| `GET /` | both | The page |
| `GET /api/data` | `towerhunter.py`, port 8888 | The current reading: cell, signal, GPS, tower position, device, connection, power, alerts, recent history, statistics |
| `GET /api/towers` | both | Every tower met |
| `GET /api/logs` | `towerhunter.py`, port 8888 | The last 500 readings |
| `GET /api/stats` | `viewer.py`, port 8889 | Totals and the latest reading |
| `GET /api/recent` | `viewer.py`, port 8889 | The last 100 readings |
| `GET /api/alerts` | `viewer.py`, port 8889 | The last 100 alerts |
| `GET /api/export/json` | `viewer.py`, port 8889 | The last 10,000 readings as JSON |
| `GET /api/export/csv` | `viewer.py`, port 8889 | The last 10,000 readings as CSV |

<br>

<a id="database-schema"></a>
## `> database_schema`

`towerhunter.db` is a SQLite database with four tables.

| Table | One row for | What is in it |
|:--|:--|:--|
| `cell_logs` | Each reading | Time. MCC, MNC, LAC, TAC, cell ID. Operator, access technology. Signal quality, RSRP, RSRQ, RSSI, SINR. PCI, band, channel (EARFCN), bandwidth down and up, mode. GPS position, altitude, speed, heading, satellites. The tower's position from OpenCellID and the distance to it. Whether an alert fired |
| `towers` | Each cell met | Cell ID and operator. First seen, last seen, times seen. The average GPS position while it served |
| `alerts` | Each alert | Time, kind, description, the cell and the position |
| `tower_locations` | Each tower looked up | What OpenCellID answered, kept so the same tower is not asked for twice |

The same readings also go to `logs/towerhunter_YYYYMMDD.csv`, one file for each day.

<br>

<a id="configuration"></a>
## `> configuration`

Edit the `CONFIG` dictionary at the top of the Python files:

```python
CONFIG = {
    'poll_interval': 6,           # Seconds between readings
    'log_dir': Path('...'),       # CSV log directory
    'export_dir': Path('...'),    # Export directory
    'db_path': Path('...'),       # SQLite database path
    'web_port': 8888,             # Dashboard port
    'anomaly_threshold': 3,       # Tower changes before alert
}
```

The paths are written for `/home/kali/Desktop/TowerHunter`. `towerhunter.py` also opens `dashboard.html` from that folder, so keep the program there or change the paths in both places.

<br>

<a id="understanding-the-data"></a>
## `> understanding_the_data`

**Cell identifiers**

- **MCC** (Mobile Country Code): the country. 310 to 316 are the USA
- **MNC** (Mobile Network Code): the carrier
- **LAC** (Location Area Code): a group of cells in one area, on 2G and 3G
- **TAC** (Tracking Area Code): the same for LTE
- **Cell ID**: one cell. On LTE it holds the site number and the sector, and the dashboard shows both
- **PCI** (physical cell ID): the radio identity of the sector. It is not a count of phones on the tower
- **Band and channel**: the LTE band and the EARFCN the modem is camped on. The downlink and uplink frequencies are worked out from the two

**Signal**

- **Signal quality**: a percentage, 0 to 100
- **RSRP** (Reference Signal Received Power): typically -80 to -120 dBm
- **RSRQ** (Reference Signal Received Quality): typically -10 to -20 dB
- **RSSI**: the received strength of the whole channel, in dBm
- **SINR**: signal against interference and noise, in dB. Higher is cleaner

<br>

<a id="limitations"></a>
## `> limitations`

- Needs root for ModemManager
- Tower positions need `OPENCELLID_KEY` in the environment. The key is not stored in this repo
- A GPS fix is needed to put a position on a reading
- How exact a tower's position is varies: OpenCellID is crowdsourced
- The alerts rest on simple rules

<br>

## `> architecture`

```mermaid
%%{init: {"theme": "dark", "themeVariables": {"primaryColor": "#0d1a1f", "primaryBorderColor": "#1C6879", "lineColor": "#3fc4dc", "clusterBkg": "#0a1114", "clusterBorder": "#2f4a52"}}}%%
flowchart LR
    subgraph DEV["The Linux handheld"]
        M["cellular modem<br/>asked through mmcli"]
        G["GPS<br/>gpsd, or the modem's own"]
        T["towerhunter.py<br/>one reading every 6 seconds"]
        DB[("towerhunter.db<br/>SQLite")]
        CSV["logs/towerhunter_YYYYMMDD.csv"]
        M --> T
        G --> T
        T --> DB
        T --> CSV
    end
    O["OpenCellID<br/>only with a key"] -. "where the tower stands" .-> T
    T == "port 8888<br/>dashboard.html" ==> B["a browser"]
    DB --> V["viewer.py<br/>port 8889"]
    V ==> B
```

1. **The reading.** `towerhunter.py` runs `mmcli` for the serving cell, the signal and the SIM7600's serving-cell line, and reads the GPS fix from gpsd or from the modem.
2. **What is worked out.** The downlink and uplink frequencies come from the band and the channel, with a table of 25 LTE bands. The site and the sector come out of the cell ID. It keeps track of how long the sector has been held and when the band changed.
3. **The tower.** If `OPENCELLID_KEY` is set it asks OpenCellID where the tower stands, once for each tower, and works out the distance from the GPS fix.
4. **The rules.** Three checks run on every reading: see [`> alerts`](#-alerts).
5. **The log.** The reading goes into SQLite and into the day's CSV file.
6. **The pages.** A small web server in the same program hands the current reading to `dashboard.html`. `viewer.py` reads the same database later, with no modem.

<br>

## `> tech_stack --full`

| Layer | What | What it does here |
|:--|:--|:--|
| Language | [Python](https://www.python.org/) 3.7 or newer, standard library only | The whole program: `subprocess`, `sqlite3`, `csv`, `http.server`, `urllib`, `threading` |
| Modem | [ModemManager](https://www.freedesktop.org/wiki/Software/ModemManager/), through `mmcli` | `--location-get` for the cell, `--signal-get` for RSRP, RSRQ, RSSI and SINR, `AT+CPSI?` for band, channel and bandwidth |
| GPS | [gpsd](https://gpsd.gitlab.io/gpsd/) through `gpspipe`, or the modem's NMEA sentences and `AT+CGPSINFO` | The position, altitude, speed, heading and satellites of every reading |
| Storage | SQLite, CSV | `towerhunter.db` with four tables, and one CSV file for each day |
| Web | `http.server` with threads. One HTML file with its own CSS and JavaScript | The dashboard on port 8888 and the viewer on port 8889. No framework, and nothing is loaded from another server |
| Tower positions | [OpenCellID](https://opencellid.org/), optional | One lookup for each new tower, kept in `tower_locations` |
| Remote mode | `ssh` with `sshpass` | `towerhunter-remote.py` runs the same commands on the device from another machine |
| Power | `/sys/class/power_supply` | Battery, charge and power cord of the handheld, on the dashboard |
| Pictures | [three.js](https://threejs.org/) r180, [Playwright](https://playwright.dev/python/) 1.60, Pillow 13.0, NumPy 2.4, on Python 3.13 | [`tools/readme/`](tools/readme): the moving picture, the film and the tiles |

**Files worth opening**

| File | What is in it |
|:--|:--|
| [`towerhunter.py`](towerhunter.py) | Everything: the readings, the band table, the three rules, the log and the web server |
| [`dashboard.html`](dashboard.html) | The live page, in one file |
| [`viewer.py`](viewer.py) | The viewer and its page, in one file |
| [`tools/readme/modem.py`](tools/readme/modem.py) | The made-up modem behind the pictures: what `mmcli`, `gpspipe` and OpenCellID would answer on a made-up drive |
| [`tools/readme/console-run.txt`](tools/readme/console-run.txt) | What `towerhunter.py` printed on that drive |

**How it is built and run.** There is no build and nothing to install beyond the packages above: copy the folder to the device and run `towerhunter.py`. The pictures are made on any PC with `capture_demo.py`, `capture_tiles.py` and `render_hero.py` in `tools/readme/`. `capture_demo.py` runs the real program behind the made-up modem and films the real dashboard. It stops with an error if the program asks for a command the made-up modem does not know, or if the page asks for anything outside the PC.

<br>

<a id="license"></a>
## `> license`

**Copyright (c) 2025 Ringmast4r. All Rights Reserved.**

This software is proprietary and confidential. Unauthorized copying, distribution, modification, public display, or public performance of this software, via any medium, is strictly prohibited.

- You may **view** this code for educational purposes only
- You may **not** copy, fork, modify, or redistribute this code
- You may **not** use this code in any commercial or personal projects
- You may **not** claim this work as your own

For licensing inquiries, contact the repository owner. The full text is in [`LICENSE`](LICENSE).

three.js and the two typefaces used for the pictures are other people's work and keep their own licences: see [`tools/readme/LICENSE.txt`](tools/readme/LICENSE.txt).

<br>

<a id="acknowledgments"></a>
## `> acknowledgments`

- [OpenCellID](https://opencellid.org/) for cell tower location data
- [ModemManager](https://www.freedesktop.org/wiki/Software/ModemManager/) for modem abstraction
- [gpsd](https://gpsd.gitlab.io/gpsd/) for GPS handling

*This project is the result of independent security research. All code is original work by Ringmast4r.*

<br>

## `> related_projects`

| | |
|:--|:--|
| [**GNSS**](https://github.com/Ringmast4r/GNSS) | Which GPS satellites are over you right now: live sky plot, map, rises and sets |
| [**wardriving-converter**](https://github.com/Ringmast4r/wardriving-converter) | Universal wardriving file converter for 12+ formats |
| [**WiGLE-Vault**](https://github.com/Ringmast4r/WiGLE-Vault) | Download all your WiGLE wardriving data in one command |
| [**OUI-Master-Database**](https://github.com/Ringmast4r/OUI-Master-Database) | MAC address manufacturer lookup database combining IEEE, Nmap, Wireshark and HDM Mac-Tracker |

<p align="center"><img src="docs/media/foot.webp" width="100%" alt="Tower // Hunter · Ringmast4r · it only listens to your own modem"></p>
