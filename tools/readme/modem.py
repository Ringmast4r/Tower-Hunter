"""A made-up modem, GPS, battery and tower database, so that the real towerhunter.py runs on any PC for the README's pictures.

towerhunter.py asks the outside world in five ways: it runs mmcli (ModemManager), gpspipe, systemctl and ip, it reads the battery
from /sys, and it asks OpenCellID where a tower stands. plug_in() answers all five from the drive written down below and lets
nothing else through: a command it does not know is written down as a fault, and so is any address but OpenCellID's lookup, which
is answered here and never called. It also gives the program a clock that moves six seconds with every reading, the pause
towerhunter.py makes itself, so "3 changes in 60 seconds" means the same in the film as on the road.

Nothing in the drive is real: not the carrier, the towers, the SIM, the phone number or the addresses. The road is a straight line
that starts at the middle of the contiguous United States, near Lebanon, Kansas.

The drive: 48 seconds on a tower's sector in band 66, 48 seconds on the next one in band 12, then a third in band 2. There a mast
that does not belong takes the modem twice for six seconds each: it sends the test network's code 001 01, it is far louder than
the towers, and nobody has it on a map.
"""
import datetime as dt
import json
import math
import pathlib
import types
import urllib.parse

STEP = 6                                                   # seconds from one reading to the next: towerhunter.py's poll_interval
START = dt.datetime(2026, 12, 10, 16, 20, 0)               # when the made-up drive begins
HOME = (39.8283, -98.5795)                                 # the middle of the contiguous United States
SPEED = 24.0                                               # metres a second, due east
NORTH, EAST = 111_320.0, 85_500.0                          # metres in a degree of latitude and of longitude, there

# east and north of the start in metres; the cell is the site number and the sector, as the network numbers it
SITES = {
    "A": dict(site=412857, sector=2, pci=301, band=66, earfcn=66786, width=5, tac="1A2B", east=900, north=420),
    "B": dict(site=412861, sector=1, pci=118, band=12, earfcn=5035, width=3, tac="1A2B", east=1900, north=-520),
    "C": dict(site=412866, sector=3, pci=77, band=2, earfcn=900, width=4, tac="1A2C", east=3100, north=380),
    "X": dict(site=1, sector=1, pci=5, band=2, earfcn=900, width=2, tac="0001", east=None, north=None),
}
DRIVE = "A" * 8 + "B" * 8 + "C" * 4 + "XCX" + "C" * 3      # which one serves the modem at each reading

MODEM = """  ----------------------------------
  General  |                 path: /org/freedesktop/ModemManager1/Modem/0
  ----------------------------------
  Hardware |         manufacturer: SIMCOM INCORPORATED
           |                model: SIMCOM_SIM7600G-H
           |    firmware revision: LE20B04SIM7600G22
           |       carrier config: default
           |         equipment id: 350000000000017
  ----------------------------------
  Status   |                state: connected
           |          power state: on
           |          access tech: lte
           |       signal quality: {quality}% (recent)
  ----------------------------------
  Modes    |            supported: allowed: 2g, 3g, 4g; preferred: none
           |              current: allowed: 2g, 3g, 4g; preferred: 4g
  ----------------------------------
  3GPP     |                 imei: 350000000000017
           |          operator id: {plmn}
           |        operator name: {operator}
           |         registration: home
           | packet service state: attached
  ----------------------------------
  3GPP EPS |   initial bearer apn: internet.example
  ----------------------------------
  Numbers  |                  own: +12025550142
  ----------------------------------
  SIM      |     primary sim path: /org/freedesktop/ModemManager1/SIM/0
  ----------------------------------
  Bearer   |                paths: /org/freedesktop/ModemManager1/Bearer/1
"""
SIM = """  -------------------------------
  General    |           path: /org/freedesktop/ModemManager1/SIM/0
  -------------------------------
  Properties |         active: yes
             |           imsi: 310990000000017
             |          iccid: 8901990000000000017
             |    operator id: 310990
             |  operator name: Example Mobile
"""
BEARER = """  ------------------------------------
  General            |           path: /org/freedesktop/ModemManager1/Bearer/1
  ------------------------------------
  Status             |      connected: yes
  ------------------------------------
  Properties         |            apn: internet.example
                     |        roaming: allowed
                     |        ip type: ipv4v6
  ------------------------------------
  Statistics         |     start date: {started}
                     |       duration: {seconds}
"""
LOCATION = """  --------------------------
  3GPP |       operator mcc: {mcc}
       |       operator mnc: {mnc}
       | location area code: 0000
       | tracking area code: {tac}
       |            cell id: {cell}
"""
SIGNAL = """  ---------------------------
  Refresh |   rate: 5 seconds
  ---------------------------
  LTE     |   rssi: {rssi:.2f} dBm
          |   rsrq: {rsrq:.2f} dB
          |   rsrp: {rsrp:.2f} dBm
          |    s/n: {sinr:.2f} dB
"""
BATTERY = {
    "/sys/class/power_supply/axp20x-battery/capacity": "78",
    "/sys/class/power_supply/axp20x-battery/status": "Discharging",
    "/sys/class/power_supply/axp20x-battery/voltage_now": "3912000",
    "/sys/class/power_supply/axp22x-ac/online": "0",
}
LOOKUP = "https://opencellid.org/cell/get?"


def cell_id(site):
    return f"{site['site'] << 8 | site['sector']:08X}"


class Clock(dt.datetime):
    """towerhunter.py's datetime: now() is the time of the made-up drive."""
    at = START

    @classmethod
    def now(cls, tz=None):
        t = cls.at
        return cls(t.year, t.month, t.day, t.hour, t.minute, t.second)


class Modem:
    def __init__(self):
        self.reading, self.faults, self.console = 0, [], []
        Clock.at = START

    # ---- the drive ----
    def step(self):
        self.reading += 1
        Clock.at = START + dt.timedelta(seconds=STEP * self.reading)

    @property
    def over(self):
        return self.reading >= len(DRIVE) - 1

    def state(self):
        east = SPEED * STEP * self.reading
        name = DRIVE[self.reading]
        site = SITES[name]
        if name == "X":
            radio = dict(rsrp=-58.0, rsrq=-6.0, sinr=24.0, quality=100, mcc="001", mnc="01", operator="001 01", plmn="00101")
        else:
            away = math.hypot(site["east"] - east, site["north"])
            rsrp = round(-84 - 20 * math.log10(max(away, 150) / 150) + 0.6 * math.sin(self.reading * 1.7), 1)
            radio = dict(rsrp=rsrp, rsrq=round(-9.5 - (rsrp + 84) / -9 + 0.4 * math.sin(self.reading), 1), sinr=round(17 + (rsrp + 84) / 1.9, 1),
                         quality=max(5, min(99, round(100 + (rsrp + 70) * 1.9))), mcc="310", mnc="990", operator="Example Mobile", plmn="310990")
        radio["rssi"] = round(radio["rsrp"] + 27.5, 1)
        return dict(site, **radio, name=name, cell=cell_id(site), lat=HOME[0], lon=HOME[1] + east / EAST,
                    seconds=22 * 60 + STEP * self.reading)

    # ---- what the programs towerhunter.py runs would print ----
    def run(self, command, **_):
        s, text = self.state(), None
        if command[:3] == ["sudo", "mmcli", "-m"]:
            rest = command[4:]
            if not rest:
                text = MODEM.format(**s)
            elif rest == ["--location-get"]:
                text = LOCATION.format(**s)
            elif rest == ["--signal-get"]:
                text = SIGNAL.format(**s)
            elif rest == ["--signal-setup=5"]:
                text = "Successfully setup signal quality information polling\n"
            elif rest == ["--command=AT+CPSI?"]:
                text = ("response: '+CPSI: LTE,Online,{mcc}-{mnc},0x{tac},{eci},{pci},EUTRAN-BAND{band},{earfcn},{width},{width},{q},{p},{i},{n}'\n"
                        .format(**s, eci=int(s["cell"], 16), q=round(s["rsrq"] * 10), p=round(s["rsrp"] * 10), i=round(s["rssi"] * 10), n=round(s["sinr"])))
            elif rest == ["--command=AT+COPS?"]:
                text = f"response: '+COPS: 0,0,\"{s['operator']}\",7'\n"
            elif rest == ["--command=AT+CBC"]:
                text = "response: '+CBC: 3.812V'\n"
            elif rest == ["--command=AT+CGPS=1"]:
                text = "response: ''\n"
        elif command in (["mmcli", "-L"], ["sudo", "mmcli", "-L"]):
            text = "    /org/freedesktop/ModemManager1/Modem/0 [SIMCOM INCORPORATED] SIMCOM_SIM7600G-H\n"
        elif command == ["sudo", "mmcli", "-i", "0"]:
            text = SIM
        elif command == ["sudo", "mmcli", "-b", "1"]:
            text = BEARER.format(started=(START - dt.timedelta(minutes=22)).isoformat() + "Z", **s)
        elif command == ["systemctl", "is-active", "gpsd"]:
            text = "active\n"
        elif command == ["gpspipe", "-w", "-n", "5"]:
            text = "\n".join(json.dumps(line) for line in (
                {"class": "VERSION", "release": "3.25"},
                {"class": "TPV", "mode": 3, "lat": round(s["lat"], 6), "lon": round(s["lon"], 6), "alt": 561.4, "speed": SPEED, "track": 90.0},
                {"class": "SKY", "satellites": [{"PRN": n, "used": n <= 9 + self.reading % 3} for n in range(1, 13)]})) + "\n"
        elif command == ["ip", "-j", "addr", "show", "wwan0"]:
            text = json.dumps([{"ifname": "wwan0", "addr_info": [{"family": "inet", "local": "192.0.2.47"},
                                                                  {"family": "inet6", "local": "2001:db8:66::47"},
                                                                  {"family": "inet6", "local": "fe80::47"}]}])
        if text is None:
            self.faults.append("a command the made-up modem does not know: " + " ".join(command))
            text = ""
        return types.SimpleNamespace(stdout=text, stderr="", returncode=0)

    # ---- the tower database: it knows the three towers, and not the mast ----
    def urlopen(self, request, timeout=None):
        url = request if isinstance(request, str) else request.full_url
        if not url.startswith(LOOKUP):
            self.faults.append("towerhunter.py asked for an address the pictures do not allow: " + url.split("?")[0])
            raise OSError("not allowed in the pictures")
        asked = urllib.parse.parse_qs(url[len(LOOKUP):])
        site = next((s for s in SITES.values() if s["east"] is not None and int(cell_id(s), 16) == int(asked["cellid"][0])), None)
        if site:
            answer = {"lat": round(HOME[0] + site["north"] / NORTH, 6), "lon": round(HOME[1] + site["east"] / EAST, 6), "range": 1000}
        else:
            answer = {"error": "Cell not found", "code": 1}
        return _Answer(json.dumps(answer).encode())

    def path(self, value):
        return _Sys(str(value)) if str(value).startswith("/sys/") else pathlib.Path(value)

    def say(self, *words):
        self.console.append(" ".join(str(w) for w in words))


class _Answer:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return self.body


class _Sys:
    def __init__(self, name):
        self.name = name

    def read_text(self):
        if self.name not in BATTERY:
            raise OSError(self.name)
        return BATTERY[self.name] + "\n"


def plug_in(towerhunter, folder, pace=None):
    """Puts the made-up modem behind a towerhunter module that has just been imported. folder is where its database and logs go."""
    import urllib.request
    modem = Modem()
    towerhunter.CONFIG.update(log_dir=folder / "logs", export_dir=folder / "exports", db_path=folder / "towerhunter.db")
    towerhunter.subprocess = types.SimpleNamespace(run=modem.run)
    towerhunter.urllib = types.SimpleNamespace(request=types.SimpleNamespace(Request=urllib.request.Request, urlopen=modem.urlopen))
    towerhunter.os = types.SimpleNamespace(environ={"OPENCELLID_KEY": "made-up"})
    towerhunter.Path = modem.path
    towerhunter.datetime = Clock
    towerhunter.time = types.SimpleNamespace(time=lambda: Clock.at.timestamp(), sleep=pace or (lambda seconds: None))
    towerhunter.print = modem.say
    return modem
