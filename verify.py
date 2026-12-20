import http.client
import json
import re
import threading
import uuid
from contextlib import contextmanager
from copy import deepcopy

from app import Server
from template import ROOT, parse, receipt, verify


@contextmanager
def running(project=None):
    if project is None:
        project = parse((ROOT / "form.json").read_bytes())
    with Server(project, receipt(project)) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def exercise(server):
    def call(path, expected, data=None, handle="", origin=server.origin):
        headers = {
            "Origin": origin,
            "X-Patient-Session": handle,
            "Content-Type": "application/json",
        }
        conn = http.client.HTTPConnection(server.host, timeout=5)
        try:
            raw = (
                data
                if isinstance(data, bytes)
                else json.dumps(data).encode()
                if data is not None
                else None
            )
            conn.request("POST" if raw else "GET", path, raw, headers)
            response = conn.getresponse()
            body = response.read()
            assert response.status == expected, (path, response.status)
            assert response.headers["Cache-Control"] == "no-store"
            if path == "/":
                assert (
                    "connect-src 'self'" in response.headers["Content-Security-Policy"]
                )
                assert b"<input" not in body
                return
            return json.loads(body)
        finally:
            conn.close()

    host = server.practice
    call("/", 200)
    call("/data", 401)
    for route in [
        "/signup",
        "/upload",
        "/replay",
        "/checkout",
        "/subscribe",
        "/marketing",
    ]:
        call(route, 404, {})
    call("/session", 422, b'{"role":"adult","role":"guardian"}')
    for flag in (
        "auth",
        "fonts",
        "uploads",
        "replay",
        "marketing",
        "renewals",
        "template",
        "payment",
    ):
        altered = deepcopy(host.project)
        altered["contract"]["patient"][flag] = True
        try:
            receipt(altered)
        except ValueError:
            continue
        raise AssertionError(flag)
    changed = dict(host.project, title="Another appointment")
    try:
        verify(changed, host.checked)
    except ValueError:
        pass
    else:
        raise AssertionError("Stale receipt accepted")
    grant = dict(role="guardian", code=host.invite("guardian"), notice="patient-v1")
    call("/session", 403, grant, origin="https://example.invalid")
    call("/session", 401, dict(grant, role="adult"))
    guardian = call("/session", 200, grant)["handle"]
    call("/session", 401, grant)
    adult = call("/session", 200, dict(grant, role="adult", code=host.invite("adult")))[
        "handle"
    ]
    form = call("/data", 200, handle=guardian)
    values = {
        item["key"]: {"boolean": True, "number": 2, "text": "Example"}[item["type"]]
        for item in form["fields"]
    }
    body = dict(fields=values, requestId=str(uuid.uuid4()), version=form["version"])
    call("/submit", 422, dict(body, version="old"), guardian)
    call("/submit", 422, dict(body, fields={}), guardian)
    saved = call("/submit", 200, body, guardian)
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", saved["submittedAt"])
    assert call("/submit", 200, body, guardian) == saved
    assert len(call("/data", 200, handle=guardian)["items"]) == 1
    assert not call("/data", 200, handle=adult)["items"]
    with host.lock:
        for session in host.sessions.values():
            if session["grant"]["role"] == "guardian":
                del session["grant"]["authority"]
    call("/data", 401, handle=guardian)
    call("/logout", 200, {}, adult)
    call("/data", 401, handle=adult)
    assert not host.sessions


if __name__ == "__main__":
    with running() as local:
        exercise(local)
    print(
        "Template binding, role checks, session isolation, retry and revocation passed."
    )
