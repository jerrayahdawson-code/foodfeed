#!/usr/bin/env python3
"""Exports every app screen as a transparent phone mockup into "Screen Images/".

Each screen opens through the app's export mode (index.html#screen=<id>&export=1),
which drops the page chrome and background, and headless Chrome captures it on
transparency at 3x. The transparent margin around the phone is then trimmed off.

Run with `python3 tools/export-screens.py` (needs Google Chrome and Pillow).
"""
import functools
import http.server
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / 'foodfeed-app'
OUT = ROOT / 'Screen Images'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

# The phone body is 452 x 954. Headless Chrome lays out wider than the window
# it is given, so capture on a roomy canvas and let the trim find the phone.
WIDTH, HEIGHT, SCALE = 640, 1000, 3

SCREENS = {
    'splash': 'Splash',
    'signin': 'Sign In',
    'signup': 'Sign Up',
    'intro': 'Preferences Intro',
    'diet': 'Diet',
    'allergies': 'Allergies',
    'dislikes': 'Eating Goals',
    'home': 'Home',
    'detail': 'Recipe Detail',
    'discover': 'Discover',
    'assist': 'Assist',
    'bookmarks': 'Saved',
    'profile': 'Profile',
    'notifications': 'Notifications',
    'cooking': 'Cooking',
}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class QuietServer(http.server.ThreadingHTTPServer):
    # Killing Chrome mid-download (the splash video) breaks the pipe; that is expected.
    def handle_error(self, request, client_address):
        pass


def serve():
    handler = functools.partial(QuietHandler, directory=str(APP))
    server = QuietServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def capture(url, dest, profile):
    # Chrome writes the screenshot after --timeout ms but then lingers (the
    # looping splash video and live clock keep it busy), so wait for the file
    # and shut it down ourselves.
    dest.unlink(missing_ok=True)
    proc = subprocess.Popen([
        CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
        '--mute-audio', '--no-first-run', f'--user-data-dir={profile}',
        f'--window-size={WIDTH},{HEIGHT}', f'--force-device-scale-factor={SCALE}',
        '--default-background-color=00000000', '--timeout=6000',
        f'--screenshot={dest}', url,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 60
        last = -1
        while time.time() < deadline:
            size = dest.stat().st_size if dest.exists() else 0
            if size and size == last:
                return
            last = size
            time.sleep(1)
        raise RuntimeError(f'no screenshot for {url}')
    finally:
        proc.kill()
        proc.wait()


def trim(path):
    img = Image.open(path).convert('RGBA')
    box = img.getchannel('A').getbbox()
    if box:
        img = img.crop(box)
    img.save(path, optimize=True)
    return img.size


def main():
    OUT.mkdir(exist_ok=True)
    server = serve()
    port = server.server_address[1]
    try:
        with tempfile.TemporaryDirectory() as profile:
            for screen, name in SCREENS.items():
                dest = OUT / f'{name}.png'
                capture(f'http://127.0.0.1:{port}/index.html#screen={screen}&export=1', dest, profile)
                w, h = trim(dest)
                print(f'{name}.png  {w}x{h}')
    finally:
        server.shutdown()


if __name__ == '__main__':
    main()
