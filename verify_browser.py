import errno
import json
import os
import shutil
import subprocess
import time
from contextlib import contextmanager, suppress
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect

from verify import running


@contextmanager
def profile():
    directory = TemporaryDirectory(prefix="patient-browser-")
    try:
        yield directory.name
    finally:
        end = time.monotonic() + 5
        while True:
            try:
                directory.cleanup()
                break
            except OSError as error:
                if error.errno != errno.ENOTEMPTY or time.monotonic() >= end:
                    raise
                time.sleep(0.1)


@contextmanager
def browser():
    binary = os.getenv("CHROME_BIN") or shutil.which("google-chrome")
    if not binary:
        raise RuntimeError("Set CHROME_BIN to a Chrome or Chromium executable.")
    with profile() as directory:
        proc = subprocess.Popen(
            [
                binary,
                "--headless",
                "--no-first-run",
                "--disable-background-networking",
                "--no-proxy-server",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                "--remote-debugging-port=0",
                "--user-data-dir=" + directory,
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            port_file = Path(directory) / "DevToolsActivePort"
            end = time.monotonic() + 15
            while not port_file.exists():
                if proc.poll() is not None or time.monotonic() > end:
                    raise RuntimeError("Chrome did not start.")
                time.sleep(0.05)
            port = int(port_file.read_text().splitlines()[0])
            with urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as response:
                page = next(p for p in json.load(response) if p["type"] == "page")
            with connect(page["webSocketDebuggerUrl"], proxy=None) as sock:
                try:
                    yield sock
                finally:
                    with suppress(ConnectionClosed, subprocess.TimeoutExpired):
                        sock.send(json.dumps({"id": 0, "method": "Browser.close"}))
                        proc.wait(timeout=5)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def devtools(socket):
    sequence = 0
    requests = []

    def call(method, **params):
        nonlocal sequence
        sequence += 1
        socket.send(json.dumps(dict(id=sequence, method=method, params=params)))
        while True:
            msg = json.loads(socket.recv(timeout=10))
            if msg.get("method") == "Network.requestWillBeSent":
                requests.append(msg["params"]["request"]["url"])
            if msg.get("id") == sequence:
                assert "error" not in msg and "exceptionDetails" not in msg["result"]
                return msg["result"]

    def js(expression):
        return call(
            "Runtime.evaluate",
            expression=expression,
            returnByValue=True,
            awaitPromise=True,
        )["result"].get("value")

    def wait(expression):
        end = time.monotonic() + 10
        while not js(expression):
            if time.monotonic() > end:
                raise RuntimeError("Expected page state was not reached.")
            time.sleep(0.05)

    return call, js, wait, requests


def exercise(server, socket):
    call, js, wait, requests = devtools(socket)
    call("Network.enable")
    call(
        "Emulation.setDeviceMetricsOverride",
        width=390,
        height=844,
        deviceScaleFactor=1,
        mobile=True,
    )
    call("Page.navigate", url=server.origin + "/")
    wait("document.querySelectorAll('.eligibility button').length === 3")
    assert js("""import(location.origin + '/patient.js').then(({submittedTime}) =>
        submittedTime('2024-02-29T12:30:01.002Z') !== 'Time unavailable' &&
        submittedTime('2024-02-29T12:30:01.002Z') === submittedTime('2024-02-29T12:30:01.002+00:00') &&
        ['2026-02-29T12:00:00.000Z', '2026-12-17T12:00:00', '2026-12-17', 1710000000000]
          .every(value => submittedTime(value) === 'Time unavailable'))""")
    assert js("!document.querySelector('input,textarea,select')")
    js("document.querySelectorAll('.eligibility button')[1].click()")
    code = server.practice.invite("guardian")
    js("document.querySelector('#invitation').value=" + json.dumps(code))
    js("document.querySelector('form').requestSubmit()")
    wait("!!document.querySelector('fieldset')")
    assert js("document.documentElement.scrollWidth <= innerWidth + 1")
    assert js("!document.cookie && !localStorage.length && !sessionStorage.length")
    before = len(requests)
    js("""document.querySelectorAll('fieldset :is(input,textarea,select)').forEach(input => {
      input.value = input.tagName === 'SELECT' ? 'yes' : input.type === 'number' ? '2' : 'Example';
      input.dispatchEvent(new Event('input', { bubbles: true }));
    })""")
    time.sleep(0.25)
    assert (
        js("document.querySelector('form').checkValidity()") and len(requests) == before
    )
    js("document.querySelector('form').requestSubmit()")
    wait("!!document.querySelector('details')")
    assert js(
        "!document.querySelector('summary').textContent.includes('Time unavailable')"
    )
    js("document.querySelector('#account button').click()")
    wait("document.querySelector('h1')?.textContent === 'Signed out'")
    assert not server.practice.sessions
    assert all(url.startswith(server.origin + "/") for url in requests)


if __name__ == "__main__":
    with running() as server, browser() as socket:
        exercise(server, socket)
    print(
        "Guardian sign-in, private inputs, response history and sign-out passed in Chrome."
    )
