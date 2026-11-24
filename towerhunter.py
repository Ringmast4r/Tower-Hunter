#!/usr/bin/env python3
"""
TowerHunter v3.0 - SimTrack
Cell Tower Logger & Anomaly Detector for ClockworkPi
"""

import os
import subprocess
import json
import csv
import sqlite3
import time
import re
import threading
import urllib.request
import math
from datetime import datetime
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn

CONFIG = {
    'poll_interval': 6,
    'log_dir': Path('/home/kali/Desktop/TowerHunter/logs'),
    'export_dir': Path('/home/kali/Desktop/TowerHunter/exports'),
    'db_path': Path('/home/kali/Desktop/TowerHunter/towerhunter.db'),
    'web_port': 8888,
    'anomaly_threshold': 3,
}

current_data = {
    'cell': {}, 'gps': {}, 'signal': {}, 'tower_location': {},
    'device_info': {}, 'connection_info': {}, 'history': [], 'alerts': [],
    'stats': {'total_readings': 0, 'unique_towers': set(), 'tower_changes': 0, 'start_time': None}
}
data_lock = threading.Lock()

US_MCCS = {'310', '311', '312', '313', '314', '315', '316'}
LTE_BW = {'0': '1.4 MHz', '1': '3 MHz', '2': '5 MHz', '3': '10 MHz', '4': '15 MHz', '5': '20 MHz'}
# 3GPP 36.101: band -> (first EARFCN, last EARFCN, downlink MHz at the first channel, downlink minus uplink).
# None means the band is TDD and both directions use the same frequency.
LTE_BANDS = {
    1: (0, 599, 2110.0, 190.0),
    2: (600, 1199, 1930.0, 80.0),
    3: (1200, 1949, 1805.0, 95.0),
    4: (1950, 2399, 2110.0, 400.0),
    5: (2400, 2649, 869.0, 45.0),
    7: (2750, 3449, 2620.0, 120.0),
    8: (3450, 3799, 925.0, 45.0),
    12: (5010, 5179, 729.0, 30.0),
    13: (5180, 5279, 746.0, -31.0),
    14: (5280, 5379, 758.0, -30.0),
    17: (5730, 5849, 734.0, 30.0),
    18: (5850, 5999, 860.0, 45.0),
    19: (6000, 6149, 875.0, 45.0),
    20: (6150, 6449, 791.0, -41.0),
    25: (8040, 8689, 1930.0, 80.0),
    26: (8690, 9039, 859.0, 45.0),
    28: (9210, 9659, 758.0, 55.0),
    30: (9770, 9869, 2350.0, 45.0),
    34: (36200, 36349, 2010.0, None),
    38: (37750, 38249, 2570.0, None),
    39: (38250, 38649, 1880.0, None),
    40: (38650, 39649, 2300.0, None),
    41: (39650, 41589, 2496.0, None),
    66: (66436, 67335, 2110.0, 400.0),
    71: (68586, 68935, 617.0, -46.0),
}

def _tenths(value):
    try:
        return round(float(value) / 10.0, 1)
    except (TypeError, ValueError):
        return None

def _as_int(value):
    try:
        text = str(value).strip()
        return int(text, 16) if text.lower().startswith('0x') else int(text)
    except (TypeError, ValueError):
        return None

def parse_cpsi(text):
    """SIM7600 serving-cell line. LTE values for power are tenths of a dB."""
    match = re.search(r'\+CPSI:\s*([^\r\n]+)', text or '')
    if not match:
        return {}
    blob = match.group(1).strip().strip("'\"")
    parts = [p.strip().strip("'\"") for p in blob.split(',')]
    if len(parts) < 2 or parts[0] != 'LTE' or len(parts) < 14:
        return {'system_mode': parts[0] if parts else '', 'operation_mode': parts[1] if len(parts) > 1 else ''}
    return {
        'system_mode': parts[0],
        'operation_mode': parts[1],
        'pci': _as_int(parts[5]),
        'band': parts[6],
        'earfcn': _as_int(parts[7]),
        'dl_bandwidth': LTE_BW.get(parts[8], parts[8]),
        'ul_bandwidth': LTE_BW.get(parts[9], parts[9]),
        'cpsi_rsrq': _tenths(parts[10]),
        'cpsi_rsrp': _tenths(parts[11]),
        'cpsi_rssi': _tenths(parts[12]),
        'cpsi_sinr': _as_int(parts[13]),
    }

def lte_frequencies(band_name, earfcn):
    match = re.search(r'(\d+)', str(band_name or ''))
    if not match or earfcn is None:
        return None, None
    spec = LTE_BANDS.get(int(match.group(1)))
    if not spec or not (spec[0] <= earfcn <= spec[1]):
        return None, None
    downlink = round(spec[2] + 0.1 * (earfcn - spec[0]), 1)
    if spec[3] is None:
        return downlink, downlink
    return downlink, round(downlink - spec[3], 1)

def split_eci(cell_id):
    text = str(cell_id or '').strip()
    if not text or not re.fullmatch(r'[0-9A-Fa-f]+', text):
        return None, None
    eci = int(text, 16)
    return eci >> 8, eci & 0xFF

def format_held(since):
    if not since:
        return ''
    seconds = int((datetime.now() - since).total_seconds())
    if seconds < 0:
        seconds = 0
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f'{hours}h {minutes}m'
    if minutes:
        return f'{minutes}m {secs}s'
    return f'{secs}s'

def nmea_coord(value, hemisphere):
    if not value or not hemisphere:
        return None
    try:
        raw = float(value)
    except ValueError:
        return None
    degrees = int(raw / 100)
    minutes = raw - degrees * 100
    signed = degrees + minutes / 60.0
    if hemisphere in ('S', 'W'):
        signed = -signed
    return round(signed, 6)

def parse_cgpsinfo(text):
    """SIM7600 position line. Latitude and longitude are NMEA-style degrees and minutes."""
    match = re.search(r'\+CGPSINFO:\s*([^\r\n]+)', text or '')
    if not match:
        return None
    parts = [p.strip().strip("'\"") for p in match.group(1).split(',')]
    if len(parts) < 4 or not parts[0] or not parts[2]:
        return None
    latitude = nmea_coord(parts[0], parts[1])
    longitude = nmea_coord(parts[2], parts[3])
    if latitude is None or longitude is None:
        return None
    fix = {'latitude': latitude, 'longitude': longitude, 'altitude': None,
           'speed': None, 'heading': None, 'satellites': 0, 'fix': True}
    if len(parts) > 6 and parts[6]:
        try:
            fix['altitude'] = float(parts[6])
        except ValueError:
            pass
    if len(parts) > 7 and parts[7]:
        try:
            fix['speed'] = round(float(parts[7]) / 3.6, 2)
        except ValueError:
            pass
    if len(parts) > 8 and parts[8]:
        try:
            fix['heading'] = float(parts[8])
        except ValueError:
            pass
    return fix

def parse_nmea_fix(text):
    """A valid RMC or GGA sentence from the modem. Empty sentences stay a non-fix."""
    fix = {'latitude': None, 'longitude': None, 'altitude': None, 'speed': None, 'heading': None, 'satellites': 0, 'fix': False}
    for raw in (text or '').splitlines():
        start = raw.find('$')
        if start < 0:
            continue
        parts = raw[start:].split(',')
        kind = parts[0]
        if kind.endswith('RMC') and len(parts) > 8 and parts[2] == 'A':
            fix['latitude'] = nmea_coord(parts[3], parts[4])
            fix['longitude'] = nmea_coord(parts[5], parts[6])
            try:
                fix['speed'] = round(float(parts[7]) * 0.514444, 2) if parts[7] else None
            except ValueError:
                pass
            try:
                fix['heading'] = float(parts[8]) if parts[8] else None
            except ValueError:
                pass
            if fix['latitude'] is not None and fix['longitude'] is not None:
                fix['fix'] = True
        elif kind.endswith('GGA') and len(parts) > 9 and parts[6] not in ('', '0'):
            fix['latitude'] = nmea_coord(parts[2], parts[3])
            fix['longitude'] = nmea_coord(parts[4], parts[5])
            try:
                fix['satellites'] = int(parts[7])
            except ValueError:
                pass
            try:
                fix['altitude'] = float(parts[9]) if parts[9] else None
            except ValueError:
                pass
            if fix['latitude'] is not None and fix['longitude'] is not None:
                fix['fix'] = True
    return fix

def haversine_distance(lat1, lon1, lat2, lon2):
    if None in (lat1, lon1, lat2, lon2):
        return None
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1-a))

class TowerHunter:
    def __init__(self):
        self.db = None
        self.last_cell_id = None
        self.tower_change_times = []
        self.latched = set()
        self.modem = '0'
        self.last_nmea = ''
        self.sector_key = None
        self.sector_since = None
        self.band_now = None
        self.band_changes = []
        self.link = {}
        self.link_at = 0
        self.setup_database()
        CONFIG['log_dir'].mkdir(parents=True, exist_ok=True)
        CONFIG['export_dir'].mkdir(parents=True, exist_ok=True)
        self.discover_modem()
        self.seed_history()

    def setup_database(self):
        self.db = sqlite3.connect(str(CONFIG['db_path']), timeout=10, check_same_thread=False)
        self.db.execute('PRAGMA busy_timeout=10000')
        self.db.execute('''CREATE TABLE IF NOT EXISTS cell_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT,
            mcc TEXT, mnc TEXT, lac TEXT, tac TEXT, cell_id TEXT,
            operator_name TEXT, access_tech TEXT, signal_quality INTEGER,
            rsrp REAL, rsrq REAL, latitude REAL, longitude REAL,
            altitude REAL, speed REAL, heading REAL, satellites INTEGER,
            tower_lat REAL, tower_lon REAL, tower_distance REAL,
            is_anomaly INTEGER DEFAULT 0, notes TEXT)''')
        self.db.execute('''CREATE TABLE IF NOT EXISTS towers (
            cell_id TEXT PRIMARY KEY, mcc TEXT, mnc TEXT, lac TEXT,
            operator_name TEXT, first_seen TEXT, last_seen TEXT,
            times_seen INTEGER DEFAULT 1, avg_latitude REAL, avg_longitude REAL,
            tower_lat REAL, tower_lon REAL, tower_source TEXT)''')
        self.db.execute('''CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT,
            alert_type TEXT, description TEXT, cell_id TEXT,
            latitude REAL, longitude REAL)''')
        self.db.execute('''CREATE TABLE IF NOT EXISTS tower_locations (
            cell_key TEXT PRIMARY KEY, mcc TEXT, mnc TEXT, lac TEXT,
            cell_id TEXT, latitude REAL, longitude REAL, accuracy REAL,
            source TEXT, lookup_time TEXT)''')
        for col, typedef in (
            ('pci', 'INTEGER'), ('earfcn', 'INTEGER'), ('band', 'TEXT'),
            ('dl_bandwidth', 'TEXT'), ('ul_bandwidth', 'TEXT'),
            ('rssi', 'REAL'), ('sinr', 'REAL'), ('operation_mode', 'TEXT'),
        ):
            try:
                self.db.execute(f'ALTER TABLE cell_logs ADD COLUMN {col} {typedef}')
            except sqlite3.OperationalError:
                pass
        self.db.commit()

    def discover_modem(self):
        text = ''
        for cmd in (['mmcli', '-L'], ['sudo', 'mmcli', '-L']):
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                text = result.stdout or ''
                if '/Modem/' in text:
                    break
            except Exception:
                continue
        match = re.search(r'/Modem/(\d+)', text)
        self.modem = match.group(1) if match else '0'
        try:
            subprocess.run(['sudo', 'mmcli', '-m', self.modem, '--signal-setup=5'],
                           capture_output=True, text=True, timeout=10)
        except Exception as e:
            print(f"[!] Signal setup error: {e}")
        try:
            self.mm('--command=AT+CGPS=1', timeout=8)
        except Exception as e:
            print(f"[!] GPS start error: {e}")
        print(f"[*] Modem index {self.modem}")

    def seed_history(self):
        """Recover the current sector hold and band changes from rows already logged."""
        try:
            rows = self.db.execute(
                """SELECT timestamp, cell_id, band FROM cell_logs
                   WHERE band IS NOT NULL AND band != ''
                   ORDER BY id DESC LIMIT 400"""
            ).fetchall()
        except sqlite3.OperationalError:
            return
        if not rows:
            return
        cell = rows[0][1]
        held = rows[0][0]
        for ts, cid, _band in rows:
            if cid != cell:
                break
            held = ts
        self.sector_key = cell
        try:
            self.sector_since = datetime.fromisoformat(held)
        except ValueError:
            self.sector_since = None
        changes = []
        run_band = None
        for ts, _cid, band in reversed(rows):
            if band != run_band:
                if run_band:
                    changes.append({'at': ts, 'from': run_band, 'to': band})
                run_band = band
        self.band_now = run_band
        self.band_changes = changes[-12:]

    def note_sector(self, cell):
        now = datetime.now()
        key = cell.get('cell_id') or ''
        band = cell.get('band') or ''
        if key and key != self.sector_key:
            self.sector_key = key
            self.sector_since = now
        if band and band != self.band_now:
            if self.band_now:
                self.band_changes.append({
                    'at': now.isoformat(timespec='seconds'),
                    'from': self.band_now,
                    'to': band,
                })
                self.band_changes = self.band_changes[-12:]
            self.band_now = band
        downlink, uplink = lte_frequencies(band, cell.get('earfcn'))
        enb, sector = split_eci(cell.get('cell_id'))
        cell['dl_mhz'] = downlink
        cell['ul_mhz'] = uplink
        cell['enb_id'] = enb
        cell['sector'] = sector
        cell['held_for'] = format_held(self.sector_since)
        cell['held_since'] = self.sector_since.isoformat(timespec='seconds') if self.sector_since else ''
        cell['band_changes'] = list(self.band_changes)
        tac = str(cell.get('tac') or '')
        try:
            cell['tac_decimal'] = int(tac, 16) if re.fullmatch(r'[0-9A-Fa-f]+', tac) else None
        except ValueError:
            cell['tac_decimal'] = None

    def refresh_link(self):
        """Line name, addresses, radio mode, carrier profile, and battery. Cached for 30 seconds."""
        if self.link and time.time() - self.link_at < 30:
            return self.link
        info = {
            'registered_name': '', 'apn': '', 'ipv4': '', 'ipv6': '',
            'mode_allowed': '', 'mode_preferred': '', 'carrier_config': '',
            'modem_volts': None, 'battery_percent': None, 'battery_status': '',
            'battery_volts': None, 'ac_online': None,
        }
        try:
            cops = self.mm('--command=AT+COPS?', timeout=8).stdout or ''
            match = re.search(r'\+COPS:\s*\d+,\d+,"([^"]+)"', cops)
            if match:
                info['registered_name'] = match.group(1)
        except Exception:
            pass
        try:
            for line in (self.mm(timeout=8).stdout or '').splitlines():
                low = line.lower()
                if 'carrier config:' in low and 'revision' not in low:
                    info['carrier_config'] = line.split(':', 1)[-1].strip()
                elif 'initial bearer apn:' in low:
                    info['apn'] = line.split(':', 1)[-1].strip()
                elif 'preferred:' in low and 'allowed:' in low:
                    modes = re.search(r'allowed:\s*([^;]+);\s*preferred:\s*(\S+)', line, re.I)
                    if modes:
                        info['mode_allowed'] = modes.group(1).strip()
                        info['mode_preferred'] = modes.group(2).strip()
        except Exception:
            pass
        try:
            volts = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*V', self.mm('--command=AT+CBC', timeout=8).stdout or '', re.I)
            if volts:
                info['modem_volts'] = float(volts.group(1))
        except Exception:
            pass
        try:
            raw = subprocess.run(['ip', '-j', 'addr', 'show', 'wwan0'], capture_output=True, text=True, timeout=5)
            for iface in json.loads(raw.stdout or '[]'):
                for addr in iface.get('addr_info') or []:
                    local = addr.get('local') or ''
                    if addr.get('family') == 'inet' and not info['ipv4']:
                        info['ipv4'] = local
                    elif addr.get('family') == 'inet6' and not local.startswith('fe80') and not info['ipv6']:
                        info['ipv6'] = local
        except Exception:
            pass
        def read_sys(path):
            try:
                return Path(path).read_text().strip()
            except OSError:
                return ''
        capacity = read_sys('/sys/class/power_supply/axp20x-battery/capacity')
        if capacity.isdigit():
            info['battery_percent'] = int(capacity)
        info['battery_status'] = read_sys('/sys/class/power_supply/axp20x-battery/status')
        microvolts = read_sys('/sys/class/power_supply/axp20x-battery/voltage_now')
        if microvolts.isdigit():
            info['battery_volts'] = round(int(microvolts) / 1000000, 2)
        ac = read_sys('/sys/class/power_supply/axp22x-ac/online')
        if ac in ('0', '1'):
            info['ac_online'] = ac == '1'
        self.link = info
        self.link_at = time.time()
        return info

    def mm(self, *args, timeout=10):
        return subprocess.run(['sudo', 'mmcli', '-m', self.modem, *args],
                              capture_output=True, text=True, timeout=timeout)

    def get_device_info(self):
        info = {'imei': '', 'imsi': '', 'iccid': '', 'phone': '', 'apn': '',
                'sim_operator': '', 'firmware': '', 'manufacturer': '', 'model': ''}
        try:
            result = self.mm()
            sim = '0'
            sim_match = re.search(r'/SIM/(\d+)', result.stdout or '')
            if sim_match:
                sim = sim_match.group(1)
            for line in result.stdout.split('\n'):
                ll = line.lower()
                if 'equipment id:' in ll:
                    info['imei'] = line.split(':')[-1].strip()
                elif 'own:' in ll:
                    info['phone'] = line.split(':')[-1].strip()
                elif 'firmware revision:' in ll:
                    info['firmware'] = line.split(':')[-1].strip()
                elif 'manufacturer:' in ll:
                    info['manufacturer'] = line.split(':')[-1].strip()
                elif 'model:' in ll and 'modem' not in ll:
                    info['model'] = line.split(':')[-1].strip()
                elif 'initial bearer apn:' in ll:
                    info['apn'] = line.split(':')[-1].strip()
            result = subprocess.run(['sudo', 'mmcli', '-i', sim], capture_output=True, text=True, timeout=10)
            for line in result.stdout.split('\n'):
                ll = line.lower()
                if 'imsi:' in ll:
                    info['imsi'] = line.split(':')[-1].strip()
                elif 'iccid:' in ll:
                    info['iccid'] = line.split(':')[-1].strip()
                elif 'operator id:' in ll:
                    info['sim_operator'] = line.split(':')[-1].strip()
        except Exception as e:
            print(f"[!] Device info error: {e}")
        return info

    def get_connection_info(self):
        info = {'duration': 0, 'start_time': '', 'registration': '', 'ip_type': '',
                'roaming': '', 'power_state': '', 'packet_state': ''}
        try:
            modem = self.mm()
            bearer = re.search(r'/Bearer/(\d+)', modem.stdout or '')
            if bearer:
                result = subprocess.run(['sudo', 'mmcli', '-b', bearer.group(1)], capture_output=True, text=True, timeout=10)
                for line in result.stdout.split('\n'):
                    ll = line.lower()
                    if 'duration:' in ll:
                        m = re.search(r'(\d+)', line)
                        if m: info['duration'] = int(m.group(1))
                    elif 'start date:' in ll:
                        info['start_time'] = line.split(':', 1)[-1].strip()
                    elif 'ip type:' in ll:
                        info['ip_type'] = line.split(':')[-1].strip()
                    elif 'roaming:' in ll:
                        info['roaming'] = line.split(':')[-1].strip()
            result = modem
            for line in result.stdout.split('\n'):
                ll = line.lower()
                if 'registration:' in ll and 'network-rejection' not in ll:
                    info['registration'] = line.split(':')[-1].strip()
                elif 'power state:' in ll:
                    info['power_state'] = line.split(':')[-1].strip()
                elif 'packet service state:' in ll:
                    info['packet_state'] = line.split(':')[-1].strip()
        except Exception as e:
            print(f"[!] Connection info error: {e}")
        return info

    def get_cell_data(self):
        data = {'mcc': '', 'mnc': '', 'lac': '', 'tac': '', 'cell_id': '',
                'operator_name': '', 'access_tech': '', 'signal_quality': 0,
                'rsrp': None, 'rsrq': None, 'rssi': None, 'sinr': None,
                'pci': None, 'band': '', 'earfcn': None,
                'dl_bandwidth': '', 'ul_bandwidth': '', 'operation_mode': ''}
        try:
            result = self.mm('--location-get')
            self.last_nmea = result.stdout or ''
            for line in self.last_nmea.split('\n'):
                if 'operator mcc:' in line: data['mcc'] = line.split(':')[1].strip()
                elif 'operator mnc:' in line: data['mnc'] = line.split(':')[1].strip()
                elif 'location area code:' in line: data['lac'] = line.split(':')[1].strip()
                elif 'tracking area code:' in line: data['tac'] = line.split(':')[1].strip()
                elif 'cell id:' in line: data['cell_id'] = line.split(':')[1].strip()
            result = self.mm()
            for line in result.stdout.split('\n'):
                if 'operator name:' in line: data['operator_name'] = line.split(':')[1].strip()
                elif 'access tech:' in line: data['access_tech'] = line.split(':')[1].strip()
                elif 'signal quality:' in line:
                    m = re.search(r'(\d+)%', line)
                    if m: data['signal_quality'] = int(m.group(1))
            result = self.mm('--signal-get')
            for line in result.stdout.split('\n'):
                low = line.lower()
                if 'threshold' in low:
                    continue
                if 'rsrp:' in low:
                    m = re.search(r'(-?\d+\.?\d*)', line)
                    if m: data['rsrp'] = float(m.group(1))
                elif 'rsrq:' in low:
                    m = re.search(r'(-?\d+\.?\d*)', line)
                    if m: data['rsrq'] = float(m.group(1))
                elif 'rssi:' in low:
                    m = re.search(r'(-?\d+\.?\d*)', line)
                    if m: data['rssi'] = float(m.group(1))
                elif 's/n:' in low:
                    m = re.search(r'(-?\d+\.?\d*)', line)
                    if m: data['sinr'] = float(m.group(1))
            radio = parse_cpsi(self.mm('--command=AT+CPSI?').stdout or '')
            for key in ('pci', 'band', 'earfcn', 'dl_bandwidth', 'ul_bandwidth', 'operation_mode'):
                if radio.get(key) not in (None, ''):
                    data[key] = radio[key]
            if data['rsrp'] is None and radio.get('cpsi_rsrp') is not None:
                data['rsrp'] = radio['cpsi_rsrp']
            if data['rsrq'] is None and radio.get('cpsi_rsrq') is not None:
                data['rsrq'] = radio['cpsi_rsrq']
            if data['rssi'] is None and radio.get('cpsi_rssi') is not None:
                data['rssi'] = radio['cpsi_rssi']
            if data['sinr'] is None and radio.get('cpsi_sinr') is not None:
                data['sinr'] = radio['cpsi_sinr']
        except Exception as e:
            print(f"[!] Cell data error: {e}")
        return data

    def get_gps_data(self):
        data = {'latitude': None, 'longitude': None, 'altitude': None,
                'speed': None, 'heading': None, 'satellites': 0, 'fix': False}
        try:
            active = subprocess.run(['systemctl', 'is-active', 'gpsd'], capture_output=True, text=True, timeout=3)
            if active.stdout.strip() != 'active':
                raise RuntimeError('gpsd inactive')
            result = subprocess.run(['gpspipe', '-w', '-n', '5'],
                                    capture_output=True, text=True, timeout=3)
            for line in result.stdout.split('\n'):
                if line.startswith('{'):
                    try:
                        g = json.loads(line)
                        if g.get('class') == 'TPV':
                            data['latitude'] = g.get('lat')
                            data['longitude'] = g.get('lon')
                            data['altitude'] = g.get('alt')
                            data['speed'] = g.get('speed')
                            data['heading'] = g.get('track')
                            if data['latitude'] and data['longitude']:
                                data['fix'] = True
                        elif g.get('class') == 'SKY':
                            sats = g.get('satellites', [])
                            data['satellites'] = len([s for s in sats if s.get('used')])
                    except: pass
        except Exception as e:
            if 'gpsd inactive' not in str(e):
                print(f"[!] GPS error: {e}")
        if not data['fix'] and self.last_nmea:
            nmea = parse_nmea_fix(self.last_nmea)
            if nmea['fix']:
                data.update(nmea)
        if not data['fix']:
            try:
                parsed = parse_cgpsinfo(self.mm('--command=AT+CGPSINFO', timeout=8).stdout or '')
                if parsed:
                    data.update(parsed)
            except Exception as e:
                print(f"[!] GPS info error: {e}")
        return data

    def lookup_tower(self, mcc, mnc, lac, cell_id):
        if not all([mcc, mnc, lac, cell_id]): return None
        cell_key = f"{mcc}_{mnc}_{lac}_{cell_id}"
        cursor = self.db.execute('SELECT latitude, longitude, accuracy, source FROM tower_locations WHERE cell_key = ?', (cell_key,))
        row = cursor.fetchone()
        if row: return {'lat': row[0], 'lon': row[1], 'accuracy': row[2], 'source': row[3], 'cached': True}
        try:
            cid = int(cell_id, 16) if cell_id.startswith('0') else int(cell_id)
            opencellid_key = os.environ.get('OPENCELLID_KEY', '')
            if not opencellid_key:
                return None
            url = f"https://opencellid.org/cell/get?key={opencellid_key}&mcc={mcc}&mnc={mnc}&lac={lac}&cellid={cid}&format=json"
            req = urllib.request.Request(url, headers={'User-Agent': 'TowerHunter/3.0'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                d = json.loads(resp.read().decode())
                if d.get('lat') and d.get('lon'):
                    self.db.execute('INSERT OR REPLACE INTO tower_locations VALUES (?,?,?,?,?,?,?,?,?,?)',
                        (cell_key, mcc, mnc, lac, cell_id, d['lat'], d['lon'], d.get('range', 1000), 'OpenCellID', datetime.now().isoformat()))
                    self.db.commit()
                    return {'lat': d['lat'], 'lon': d['lon'], 'accuracy': d.get('range', 1000), 'source': 'OpenCellID', 'cached': False}
        except: pass
        return None

    def check_anomaly(self, cell_data, gps_data, tower_loc):
        alerts = []
        now = time.time()
        if cell_data['cell_id'] and cell_data['cell_id'] != self.last_cell_id:
            self.tower_change_times.append(now)
            self.tower_change_times = [t for t in self.tower_change_times if now - t < 60]
            if len(self.tower_change_times) >= CONFIG['anomaly_threshold']:
                alerts.append({'type': 'RAPID_TOWER_CHANGE', 'description': f"{len(self.tower_change_times)} changes in 60s", 'severity': 'HIGH'})
            self.last_cell_id = cell_data['cell_id']
            current_data['stats']['tower_changes'] += 1
        unusual = bool(cell_data['mcc']) and cell_data['mcc'] not in US_MCCS
        if unusual and 'UNUSUAL_MCC' not in self.latched:
            alerts.append({'type': 'UNUSUAL_MCC', 'description': f"Non-US MCC: {cell_data['mcc']}", 'severity': 'MEDIUM'})
        if unusual:
            self.latched.add('UNUSUAL_MCC')
        else:
            self.latched.discard('UNUSUAL_MCC')
        strong = cell_data['rsrp'] is not None and cell_data['rsrp'] > -80
        if strong and 'STRONG_SIGNAL' not in self.latched:
            alerts.append({'type': 'STRONG_SIGNAL', 'description': f"Unusual signal: {cell_data['rsrp']} dBm", 'severity': 'LOW'})
        if strong:
            self.latched.add('STRONG_SIGNAL')
        else:
            self.latched.discard('STRONG_SIGNAL')
        return alerts

    def log_reading(self, cell_data, gps_data, tower_loc, alerts):
        ts = datetime.now().isoformat()
        tower_lat = tower_loc['lat'] if tower_loc else None
        tower_lon = tower_loc['lon'] if tower_loc else None
        tower_dist = haversine_distance(gps_data['latitude'], gps_data['longitude'], tower_lat, tower_lon) if tower_loc and gps_data.get('fix') else None
        self.db.execute('''INSERT INTO cell_logs (timestamp, mcc, mnc, lac, tac, cell_id, operator_name, access_tech,
            signal_quality, rsrp, rsrq, latitude, longitude, altitude, speed, heading, satellites,
            tower_lat, tower_lon, tower_distance, is_anomaly, pci, earfcn, band, dl_bandwidth, ul_bandwidth,
            rssi, sinr, operation_mode) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (ts, cell_data['mcc'], cell_data['mnc'], cell_data['lac'], cell_data['tac'], cell_data['cell_id'],
             cell_data['operator_name'], cell_data['access_tech'], cell_data['signal_quality'],
             cell_data['rsrp'], cell_data['rsrq'], gps_data['latitude'], gps_data['longitude'],
             gps_data['altitude'], gps_data['speed'], gps_data['heading'], gps_data['satellites'],
             tower_lat, tower_lon, tower_dist, 1 if alerts else 0,
             cell_data.get('pci'), cell_data.get('earfcn'), cell_data.get('band') or None,
             cell_data.get('dl_bandwidth') or None, cell_data.get('ul_bandwidth') or None,
             cell_data.get('rssi'), cell_data.get('sinr'), cell_data.get('operation_mode') or None))
        if cell_data['cell_id']:
            self.db.execute('''INSERT INTO towers (cell_id, mcc, mnc, lac, operator_name, first_seen, last_seen, times_seen, avg_latitude, avg_longitude)
                VALUES (?,?,?,?,?,?,?,1,?,?) ON CONFLICT(cell_id) DO UPDATE SET last_seen=?, times_seen=times_seen+1,
                avg_latitude=(avg_latitude*times_seen+?)/(times_seen+1), avg_longitude=(avg_longitude*times_seen+?)/(times_seen+1)''',
                (cell_data['cell_id'], cell_data['mcc'], cell_data['mnc'], cell_data['lac'], cell_data['operator_name'],
                 ts, ts, gps_data['latitude'], gps_data['longitude'], ts, gps_data['latitude'], gps_data['longitude']))
            current_data['stats']['unique_towers'].add(cell_data['cell_id'])
        for a in alerts:
            self.db.execute('INSERT INTO alerts (timestamp, alert_type, description, cell_id, latitude, longitude) VALUES (?,?,?,?,?,?)',
                (ts, a['type'], a['description'], cell_data['cell_id'], gps_data['latitude'], gps_data['longitude']))
        self.db.commit()
        current_data['stats']['total_readings'] += 1
        csv_path = CONFIG['log_dir'] / f"towerhunter_{datetime.now().strftime('%Y%m%d')}.csv"
        exists = csv_path.exists()
        with open(csv_path, 'a', newline='') as f:
            w = csv.writer(f)
            if not exists:
                w.writerow(['timestamp','mcc','mnc','lac','tac','cell_id','operator','tech','signal','rsrp','rsrq',
                           'rssi','sinr','pci','band','earfcn','dl_bandwidth','ul_bandwidth','operation_mode',
                           'lat','lon','alt','speed','heading','sats','tower_lat','tower_lon','tower_dist','anomaly'])
            w.writerow([ts, cell_data['mcc'], cell_data['mnc'], cell_data['lac'], cell_data['tac'], cell_data['cell_id'],
                       cell_data['operator_name'], cell_data['access_tech'], cell_data['signal_quality'],
                       cell_data['rsrp'], cell_data['rsrq'], cell_data.get('rssi'), cell_data.get('sinr'),
                       cell_data.get('pci'), cell_data.get('band'), cell_data.get('earfcn'),
                       cell_data.get('dl_bandwidth'), cell_data.get('ul_bandwidth'), cell_data.get('operation_mode'),
                       gps_data['latitude'], gps_data['longitude'],
                       gps_data['altitude'], gps_data['speed'], gps_data['heading'], gps_data['satellites'],
                       tower_lat, tower_lon, tower_dist, 1 if alerts else 0])

    def collect_once(self):
        cell = self.get_cell_data()
        self.note_sector(cell)
        link = self.refresh_link()
        gps = self.get_gps_data()
        area = cell['tac'] if not cell['lac'] or set(cell['lac']) <= {'0'} else cell['lac']
        tower = self.lookup_tower(cell['mcc'], cell['mnc'], area, cell['cell_id'])
        alerts = self.check_anomaly(cell, gps, tower)
        conn = self.get_connection_info()
        dist = haversine_distance(gps['latitude'], gps['longitude'], tower['lat'], tower['lon']) if tower and gps.get('fix') else None
        with data_lock:
            current_data['cell'] = cell
            current_data['gps'] = gps
            current_data['signal'] = {'quality': cell['signal_quality'], 'rsrp': cell['rsrp'], 'rsrq': cell['rsrq'],
                'rssi': cell.get('rssi'), 'sinr': cell.get('sinr')}
            current_data['tower_location'] = {'lat': tower['lat'] if tower else None, 'lon': tower['lon'] if tower else None,
                'accuracy': tower.get('accuracy') if tower else None, 'source': tower.get('source') if tower else None, 'distance': dist}
            current_data['connection_info'] = conn
            current_data['link'] = link
            current_data['power'] = {
                'battery_percent': link.get('battery_percent'),
                'battery_status': link.get('battery_status'),
                'battery_volts': link.get('battery_volts'),
                'modem_volts': link.get('modem_volts'),
                'ac_online': link.get('ac_online'),
            }
            current_data['alerts'].extend(alerts)
            current_data['alerts'] = current_data['alerts'][-50:]
            current_data['history'].append({'timestamp': datetime.now().isoformat(), 'cell_id': cell['cell_id'],
                'signal': cell['signal_quality'], 'lat': gps['latitude'], 'lon': gps['longitude'], 'tower_distance': dist})
            current_data['history'] = current_data['history'][-100:]
        self.log_reading(cell, gps, tower, alerts)
        return cell, gps, tower, alerts

    def run(self):
        current_data['stats']['start_time'] = datetime.now().isoformat()
        dev = self.get_device_info()
        with data_lock:
            current_data['device_info'] = dev
        print(f"\n{'='*60}\n  TOWERHUNTER v3.0 - SimTrack\n  {dev['manufacturer']} {dev['model']}\n  Dashboard: http://0.0.0.0:{CONFIG['web_port']}\n{'='*60}\n")
        try:
            while True:
                cell, gps, tower, alerts = self.collect_once()
                gps_str = f"{gps['latitude']:.6f}, {gps['longitude']:.6f}" if gps['fix'] else "No Fix"
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Cell: {cell['cell_id'] or 'N/A'} | Signal: {cell['signal_quality']}% | GPS: {gps_str}")
                for a in alerts:
                    print(f"  ! {a['type']}: {a['description']}")
                time.sleep(CONFIG['poll_interval'])
        except KeyboardInterrupt:
            print("\n[*] Stopping...")

class DashboardHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            with open('/home/kali/Desktop/TowerHunter/dashboard.html', 'r') as f:
                self.wfile.write(f.read().encode())
        elif self.path == '/api/data':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            counts = {'logs': 0, 'towers': 0, 'alerts': 0}
            try:
                stats_db = sqlite3.connect(str(CONFIG['db_path']), timeout=10)
                stats_db.execute('PRAGMA busy_timeout=10000')
                counts['logs'] = stats_db.execute('SELECT COUNT(*) FROM cell_logs').fetchone()[0]
                counts['towers'] = stats_db.execute('SELECT COUNT(*) FROM towers').fetchone()[0]
                counts['alerts'] = stats_db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]
                stats_db.close()
            except sqlite3.OperationalError:
                pass
            with data_lock:
                resp = {'cell': current_data['cell'], 'gps': current_data['gps'], 'signal': current_data['signal'],
                    'tower_location': current_data['tower_location'], 'device_info': current_data['device_info'],
                    'connection_info': current_data['connection_info'],
                    'link': current_data.get('link') or {}, 'power': current_data.get('power') or {},
                    'alerts': current_data['alerts'][-10:],
                    'history': current_data['history'][-50:],
                    'stats': {'total_readings': current_data['stats']['total_readings'],
                        'db_total_readings': counts['logs'], 'db_unique_towers': counts['towers'],
                        'db_total_alerts': counts['alerts'],
                        'unique_towers': len(current_data['stats']['unique_towers']),
                        'tower_changes': current_data['stats']['tower_changes'],
                        'start_time': current_data['stats']['start_time']}}
            self.wfile.write(json.dumps(resp).encode())
        elif self.path == '/api/towers':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            db = sqlite3.connect(str(CONFIG['db_path']))
            cursor = db.execute('SELECT cell_id, mcc, mnc, lac, operator_name, first_seen, last_seen, times_seen, avg_latitude, avg_longitude FROM towers ORDER BY last_seen DESC')
            towers = [{'cell_id': r[0], 'mcc': r[1], 'mnc': r[2], 'lac': r[3], 'operator': r[4], 'first_seen': r[5], 'last_seen': r[6], 'times_seen': r[7], 'lat': r[8], 'lon': r[9]} for r in cursor]
            db.close()
            self.wfile.write(json.dumps(towers).encode())
        elif self.path.startswith('/api/logs'):
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            db = sqlite3.connect(str(CONFIG['db_path']))
            cursor = db.execute('''SELECT timestamp, mcc, mnc, lac, tac, cell_id, operator_name, access_tech,
                signal_quality, rsrp, latitude, longitude, tower_distance, is_anomaly, band, earfcn
                FROM cell_logs ORDER BY timestamp DESC LIMIT 500''')
            logs = []
            for r in cursor:
                downlink, uplink = lte_frequencies(r[14], r[15])
                enb, sector = split_eci(r[5])
                logs.append({'timestamp': r[0], 'mcc': r[1], 'mnc': r[2], 'lac': r[3], 'tac': r[4], 'cell_id': r[5],
                    'operator': r[6], 'tech': r[7], 'signal': r[8], 'rsrp': r[9], 'lat': r[10], 'lon': r[11],
                    'tower_dist': r[12], 'anomaly': r[13], 'band': r[14], 'earfcn': r[15],
                    'dl_mhz': downlink, 'ul_mhz': uplink, 'enb_id': enb, 'sector': sector})
            db.close()
            self.wfile.write(json.dumps(logs).encode())
        else:
            self.send_response(404)
            self.end_headers()
    def log_message(self, *args): pass

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer): pass

if __name__ == '__main__':
    hunter = TowerHunter()
    server = ThreadedHTTPServer(('0.0.0.0', CONFIG['web_port']), DashboardHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    hunter.run()
