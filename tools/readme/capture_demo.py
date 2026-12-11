"""Films the dashboard for the README: docs/media/demo.webp. Also takes the photographs the tiles show (frames/) and writes down
what the program printed (console-run.txt).

  py -3.13 -B capture_demo.py

The real towerhunter.py runs on this PC behind the made-up modem of modem.py, and the real dashboard.html is opened in a browser
without a window. The program's own loop takes the readings. Where it pauses for six seconds, the film lets it go on when it is
ready for the next reading, so those six seconds pass on the program's clock and not in the film: 26 readings, two and a half
minutes of a drive, in half a minute of film. The page asks for new data every three seconds by itself; the film also has it ask
(with its own updateDashboard) as soon as a reading is taken. The page is photographed 10 times a second of film, with the mouse
drawn in, because a browser without a window has none.

The browser may talk to the program on this PC and to nothing else. A page error, a request to anywhere else or a command the
made-up modem does not know ends the run with exit code 1. The database of the run is made in a temporary folder and deleted
with it; a towerhunter.db next to the program is never opened.
"""
import io
import math
import pathlib
import shutil
import sys
import tempfile
import threading

from PIL import Image
from playwright.sync_api import sync_playwright

from render_hero import HERE, MEDIA, quiet

ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
import modem as made_up                                                         # noqa: E402
import towerhunter                                                              # noqa: E402
import viewer                                                                   # noqa: E402

FPS, SIZE = 10, {"width": 1200, "height": 740}
FRAMES = HERE / "frames"
MOUSE = """() => {
  const m = document.createElement('div');
  m.style.cssText = 'position:fixed;left:0;top:0;z-index:2000;pointer-events:none;width:22px;height:22px;transform:translate(-99px,-99px)';
  m.innerHTML = '<svg viewBox="0 0 22 22" width="22" height="22"><path d="M3 2l14 8.2-6.1 1.3-3.2 5.6z" fill="#3fc4dc" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  document.body.append(m);
  addEventListener('pointermove', e => { m.style.transform = `translate(${e.clientX - 3}px,${e.clientY - 2}px)`; }, true);
}"""


def ease(t):
    return t * t * (3 - 2 * t)


class Pace:
    """towerhunter.py pauses after every reading. Here the pause ends when the film asks for the next reading."""

    def __init__(self):
        self.taken, self.go, self.end = threading.Event(), threading.Event(), False

    def sleep(self, seconds):
        self.taken.set()
        self.go.wait()
        self.go.clear()
        if self.end:
            raise KeyboardInterrupt

    def next(self):
        self.taken.clear()
        self.go.set()
        if not self.taken.wait(120):
            sys.exit("towerhunter.py did not take its next reading")


class Film:
    def __init__(self, page):
        self.page, self.frames, self.at = page, [], (930, 250)

    def shoot(self):
        self.frames.append(Image.open(io.BytesIO(self.page.screenshot())).convert("RGB"))

    def hold(self, seconds):
        x, y = self.at
        for i in range(1, round(seconds * FPS) + 1):                           # a hand is never quite still
            self.page.mouse.move(x + 3 * math.sin(i * 0.21), y + 2 * math.sin(i * 0.34))
            self.shoot()

    def move(self, x, y, seconds):
        (x0, y0), n = self.at, round(seconds * FPS)
        for i in range(1, n + 1):
            t = ease(i / n)
            self.page.mouse.move(x0 + (x - x0) * t, y0 + (y - y0) * t)
            self.shoot()
        self.at = (x, y)

    def to(self, selector, fx, fy, seconds):
        box = self.page.locator(selector).bounding_box()
        self.move(box["x"] + box["width"] * fx, box["y"] + box["height"] * fy, seconds)

    def scroll(self, to, seconds, inside=None):
        get = "s => s ? document.querySelector(s).scrollTop : scrollY"
        put = "([s, y]) => s ? document.querySelector(s).scrollTop = y : scrollTo(0, y)"
        start, n = self.page.evaluate(get, inside), round(seconds * FPS)
        for i in range(1, n + 1):
            self.page.evaluate(put, [inside, round(start + (to - start) * ease(i / n))])
            self.shoot()

    def click(self):
        self.page.mouse.down()
        self.page.mouse.up()


def local_only(page, origin, front, problems):
    """The page comes from this repository, its data from the program on this PC. Nothing else is let through."""
    def route(r):
        url = r.request.url
        if front is not None and url == origin + "/":
            r.fulfill(status=200, content_type="text/html; charset=utf-8", body=front.read_bytes())
        elif url == origin + "/favicon.ico":
            r.fulfill(status=204, body="")
        elif url.startswith(origin + "/"):
            r.continue_()
        else:
            problems.append("the page asked for " + url)
            r.abort()
    page.route("**/*", route)
    page.on("pageerror", lambda e: problems.append("page error: " + str(e)))
    page.on("response", lambda r: problems.append(f"{r.status} {r.url}") if r.status >= 400 else None)


def photograph(browser, origin, front, problems, name, selector, before=None, width=600, height=700):
    """One part of the page for a tile, twice as fine as it is shown. At this width the dashboard puts its cards in one column."""
    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=2, locale="en-US")
    page.set_default_timeout(180_000)
    local_only(page, origin, front, problems)
    page.clock.set_fixed_time(made_up.Clock.at)
    page.goto(origin + "/")
    page.wait_for_load_state("networkidle")
    if before:
        page.evaluate(before)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(600)
    FRAMES.mkdir(exist_ok=True)
    page.locator(selector).first.screenshot(path=FRAMES / f"{name}.png")
    page.close()


def main():
    quiet()
    problems = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, sync_playwright() as p:
        folder = pathlib.Path(folder)
        pace = Pace()
        modem = made_up.plug_in(towerhunter, folder, pace.sleep)
        hunter = towerhunter.TowerHunter()
        server = towerhunter.ThreadedHTTPServer(("127.0.0.1", 0), towerhunter.DashboardHandler)
        server.handle_error = lambda request, client: None                     # a page closed while it was asking: not a fault
        origin = f"http://127.0.0.1:{server.server_address[1]}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        program = threading.Thread(target=hunter.run, daemon=True)
        program.start()
        if not pace.taken.wait(120):
            sys.exit("towerhunter.py did not take its first reading")
        dashboard = ROOT / "dashboard.html"

        browser = p.chromium.launch()
        page = browser.new_page(viewport=SIZE, locale="en-US")
        page.set_default_timeout(180_000)                                      # the PC may be busy with other work
        local_only(page, origin, dashboard, problems)
        page.clock.set_fixed_time(made_up.Clock.at)
        page.goto(origin + "/")
        shown = "n => document.getElementById('totalReadings').textContent === String(n)"
        page.wait_for_function(shown, arg=1)
        page.evaluate(MOUSE)
        film = Film(page)
        page.mouse.move(*film.at)

        def reading(seconds=0.4):
            """The program takes its next reading and the page asks for it."""
            modem.step()
            pace.next()
            page.clock.set_fixed_time(made_up.Clock.at)
            page.evaluate("updateDashboard()")
            page.wait_for_function(shown, arg=modem.reading + 1)
            film.hold(seconds)

        def stills(tag):
            for name, selector in (("tower", ".card:nth-child(3)"), ("signal", ".card:nth-child(4)"), ("position", ".card:nth-child(6)"),
                                   ("alerts", ".card:nth-child(8)"), ("radio", "#radioBar"), ("fix", "#gpsStatusBar")):
                photograph(browser, origin, dashboard, problems, f"{name}-{tag}", selector)

        film.hold(1.2)
        for _ in range(3):
            reading()
        film.to("#radioBar", 0.60, 0.72, 0.8)
        for _ in range(4):
            reading()
        reading(1.3)                                                           # 8: the next tower, in band 12
        for _ in range(2):
            reading()
        stills("road")
        film.move(960, 420, 0.5)
        end = page.evaluate("document.documentElement.scrollHeight - innerHeight")
        film.scroll(end, 1.3)
        for _ in range(5):
            reading()
        reading(0.9)                                                           # 16: the third tower, in band 2
        for _ in range(3):
            reading()
        film.to(".card:nth-child(8)", 0.55, 0.45, 0.7)
        reading(1.5)                                                           # 20: the mast that does not belong
        reading(1.1)
        reading(1.3)
        stills("mast")
        reading(1.1)
        for _ in range(2):
            reading(0.5)
        if not modem.over:
            sys.exit("the film ended before the drive did")

        film.to(".card:nth-child(7)", 0.5, 0.5, 0.7)                           # every tower it has met
        film.click()
        page.wait_for_selector("#towerList .tower-item >> nth=3")
        film.hold(1.6)
        film.to("#towerList", 0.6, 0.6, 0.4)
        film.scroll(page.evaluate("(() => { const l = document.querySelector('#towerList'), e = l.querySelector('.tower-item:nth-child(2)'); "
                                  "return e.getBoundingClientRect().top - l.getBoundingClientRect().top + l.scrollTop - 6; })()"), 1.2, "#towerList")
        film.hold(1.8)
        film.to("#towerModal .close-btn", 0.5, 0.5, 0.6)
        film.click()
        film.hold(0.3)
        film.scroll(0, 0.9)
        film.to(".tower-emoji", 0.5, 0.5, 0.7)                                 # every reading it has taken
        film.click()
        page.wait_for_selector("#logsTableBody tr >> nth=20")
        film.move(840, 420, 0.6)
        film.hold(3.0)

        photograph(browser, origin, dashboard, problems, "towers", "#towerList .tower-item:nth-child(2)", "showTowerModal()", width=640)
        photograph(browser, origin, dashboard, problems, "history", "#logsModal .modal-content", "showLogsModal()", width=1240, height=760)

        viewer.DB_PATH = folder / "towerhunter.db"                             # the second page: viewer.py, on the database of this drive
        second = viewer.ThreadedHTTPServer(("127.0.0.1", 0), viewer.ViewerHandler)
        threading.Thread(target=second.serve_forever, daemon=True).start()
        there = f"http://127.0.0.1:{second.server_address[1]}"
        photograph(browser, there, None, problems, "viewer", "body", width=700, height=560)
        photograph(browser, there, None, problems, "viewer-alerts", "body", "document.querySelectorAll('.tab')[3].click()", width=700, height=560)
        browser.close()

        pace.end = True                                                        # Ctrl+C, as far as the program can tell
        pace.go.set()
        program.join(10)
        hunter.db.close()
        server.shutdown()
        second.shutdown()
        log = next((folder / "logs").glob("towerhunter_*.csv"))
        shutil.copy(log, FRAMES / "log.csv")
        (HERE / "console-run.txt").write_text("\n".join(modem.console).strip("\n") + "\n", encoding="utf-8", newline="\n")
        problems += modem.faults
    if problems:
        sys.exit("the run had problems: " + "; ".join(dict.fromkeys(problems)))
    first, rest, out = film.frames[0], film.frames[1:], MEDIA / "demo.webp"
    MEDIA.mkdir(parents=True, exist_ok=True)
    first.save(out, save_all=True, append_images=rest, duration=round(1000 / FPS), loop=0, quality=76, method=4)
    print(f"{out.name}: {len(film.frames)} pictures, {len(film.frames) / FPS:.1f} seconds, {first.width} x {first.height}, {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
