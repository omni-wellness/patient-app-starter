import argparse
import json
import re
import secrets
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from eligibility import digest, identity, valid
from template import ROOT, answers, assets, exact, parse, receipt, require, verify

POLICY = "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
TYPES = {"/": "text/html", "/patient.css": "text/css", "/patient.js": "text/javascript"}
SESSION_MINUTES = (5, 10, 15, 30, 50)


def token():
    return secrets.token_hex(32)


class Practice:
    def __init__(self, project, checked):
        verify(project, checked)
        self.project = project
        self.checked = checked
        self.version = checked["project"]
        self.app = secrets.token_hex(10)
        self.clinic = 1
        self.invites = {}
        self.sessions = {}
        self.lock = threading.Lock()

    def invite(self, role, minutes=15):
        require(role in ("adult", "guardian"))
        require(type(minutes) is int and 15 <= minutes <= 150)
        now = int(time.time())
        redeem_by = now + minutes * 60
        code = secrets.token_urlsafe(24)
        member = token()
        grant = dict(
            clinic=self.clinic,
            app=self.app,
            version=self.version,
            member=member,
            role=role,
            active=True,
            adultVerified=True,
            proof=token(),
            notice="patient-v1",
            issued=now,
            # The demo issues the grant up front. Redeeming a code never
            # extends or changes the grant, even for the longest time choice.
            expires=redeem_by + max(SESSION_MINUTES) * 60,
        )
        if role == "guardian":
            grant.update(dependent=token(), authority=token(), consent=token())
        self.invites[digest(code)] = (member, grant, redeem_by)
        return code

    def purge(self):
        now = time.monotonic()
        self.sessions = {k: v for k, v in self.sessions.items() if v["until"] > now}

    def call(self, path, handle, data):
        with self.lock:
            self.purge()
            verify(self.project, self.checked)
            if path == "/session":
                require(type(data) is dict)
                data.setdefault("minutes", SESSION_MINUTES[0])
                exact(data, "role", "notice", "code", "minutes")
                minutes = data["minutes"]
                require(type(minutes) is int and minutes in SESSION_MINUTES)
                require(type(data["code"]) is str and len(data["code"]) == 32)
                key = digest(data["code"])
                if key not in self.invites:
                    raise PermissionError
                member, grant, redeem_by = self.invites[key]
                if (
                    time.time() >= redeem_by
                    or data["role"] != grant["role"]
                    or data["notice"] != "patient-v1"
                    or not valid(grant, self.app, self.version, member, self.clinic)
                ):
                    raise PermissionError
                del self.invites[key]
                access = token()
                seconds = min(minutes * 60, grant["expires"] - int(time.time()))
                require(seconds > 0)
                self.sessions[digest(access)] = dict(
                    until=time.monotonic() + seconds,
                    member=member,
                    grant=grant,
                    enrollment=digest(grant),
                    actor=identity(grant, member),
                    items={},
                )
                return dict(handle=access, seconds=seconds)

            key = digest(handle)
            session = self.sessions.get(key)
            if not session:
                raise PermissionError
            if path == "/logout":
                exact(data)
                del self.sessions[key]
                return {}
            member, grant = session["member"], session["grant"]
            if (
                digest(grant) != session["enrollment"]
                or not valid(grant, self.app, self.version, member, self.clinic)
                or identity(grant, member) != session["actor"]
            ):
                del self.sessions[key]
                raise PermissionError
            fields = self.project["contract"]["patient"]["fields"]
            items = session["items"]
            if path == "/data":
                return dict(
                    title=self.project["title"],
                    version=self.version,
                    fields=fields,
                    items=list(items.values()),
                )
            require(path == "/submit")
            exact(data, "version", "requestId", "fields")
            require(data["version"] == self.version)
            uid = data["requestId"]
            require(
                type(uid) is str
                and re.fullmatch(
                    r"[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}",
                    uid,
                )
            )
            answers(fields, data["fields"])
            if uid in items:
                require(digest(items[uid]["values"]) == digest(data["fields"]))
            else:
                require(len(items) < 20)
                stamp = (
                    datetime.now(UTC)
                    .isoformat(timespec="milliseconds")
                    .replace("+00:00", "Z")
                )
                items[uid] = dict(
                    submittedAt=stamp, fields=fields, values=data["fields"]
                )
            return {"submittedAt": items[uid]["submittedAt"]}


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass

    def reply(self, status, result, kind="application/json"):
        body = result if isinstance(result, bytes) else json.dumps(result).encode()
        self.send_response(status)
        for key, value in {
            "Content-Type": kind + "; charset=utf-8",
            "Content-Length": str(len(body)),
            "Content-Security-Policy": POLICY,
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        }.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def route(self):
        if self.headers.get_all("Host") != [self.server.host]:
            return self.reply(403, {})
        if self.command == "GET" and self.path in TYPES:
            name = "patient.html" if self.path == "/" else self.path[1:]
            return self.reply(200, self.server.files[name], TYPES[self.path])
        data = None
        if self.command == "POST" and self.path in ("/submit", "/logout", "/session"):
            if self.headers.get_all("Origin") != [self.server.origin]:
                return self.reply(403, {})
            require(self.headers.get_all("Content-Type") == ["application/json"])
            require(not self.headers.get_all("Transfer-Encoding"))
            sizes = self.headers.get_all("Content-Length", [])
            require(len(sizes) == 1 and re.fullmatch("[0-9]{1,5}", sizes[0]))
            length = int(sizes[0])
            require(0 < length <= 16384)
            raw = self.rfile.read(length)
            require(len(raw) == length)
            data = parse(raw)
        elif self.command != "GET" or self.path != "/data":
            return self.reply(404, {})
        access = self.headers.get("X-Patient-Session", "")
        return self.reply(200, self.server.practice.call(self.path, access, data))

    def do_GET(self):
        try:
            self.route()
        except PermissionError:
            self.reply(401, {})
        except (KeyError, TypeError, ValueError, RecursionError):
            self.reply(422, {})

    do_POST = do_GET


class Server(ThreadingHTTPServer):
    def __init__(self, project, checked):
        self.practice = Practice(project, checked)
        self.files = assets()
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host

    def service_actions(self):
        with self.practice.lock:
            self.practice.purge()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("check", "demo"))
    parser.add_argument("--form", type=Path, default=ROOT / "form.json")
    parser.add_argument(
        "--invitation-minutes",
        type=int,
        default=15,
        help="Time to enter the code, from 15 to 150 minutes (default 15)",
    )
    options = parser.parse_args()
    if not 15 <= options.invitation_minutes <= 150:
        parser.error("--invitation-minutes must be between 15 and 150")
    project = parse(options.form.read_bytes())
    checked = receipt(project)
    if options.command == "check":
        print(json.dumps(checked, indent=2))
        return
    with Server(project, checked) as server:
        for role in ("adult", "guardian"):
            code = server.practice.invite(role, options.invitation_minutes)
            print(f"{role.title()} invitation: {code}")
        print(f"Enter a code within {options.invitation_minutes} minutes.")
        print(f"Open {server.origin}/ with fictional information only.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
