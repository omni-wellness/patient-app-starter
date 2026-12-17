import datetime as dt
import hashlib
import re
import secrets
import sqlite3
import time
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from html import escape
from urllib.parse import urlsplit


def require(condition):
    if not condition:
        raise PermissionError("Feature unavailable")


def line(text, limit=200):
    require(type(text) is str and text.isprintable() and 0 < len(text.strip()) <= limit)
    return text.strip()


def mailbox(address):
    require(
        re.fullmatch(r"[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+[.][A-Za-z]{2,}", line(address))
    )
    return address.strip().lower()


def opaque(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value))
    return value


def fingerprint(value):
    return hashlib.sha256(value.encode()).hexdigest()


@dataclass(frozen=True)
class Operator:
    name: str
    street: str
    city: str
    state: str
    postal: str
    origin: str
    email: str
    approved_notice_hash: str | None = None

    def __post_init__(self):
        for field in (self.name, self.street, self.city):
            line(field)
        require(re.fullmatch("[A-Z]{2}", self.state))
        require(re.fullmatch("[0-9]{5}(-[0-9]{4})?", self.postal))
        if self.approved_notice_hash is not None:
            opaque(self.approved_notice_hash)
        require(re.fullmatch(r"https://[a-z0-9-]+(?:[.][a-z0-9-]+)+", self.origin))
        domain = mailbox(self.email).split("@")[1]
        host = urlsplit(self.origin).hostname
        require(host == domain or host.endswith("." + domain))

    @property
    def address(self):
        return f"{self.street}, {self.city}, {self.state} {self.postal}"


@dataclass(frozen=True)
class Registration:
    directory_id: str
    published_notice_hash: str
    verified_at: int
    expires: int
    repeat_infringer_policy: str
    staffed_contact: str

    def check(self, operator, now):
        line(self.directory_id)
        opaque(self.repeat_infringer_policy)
        opaque(self.staffed_contact)
        require(opaque(self.published_notice_hash) == operator.approved_notice_hash)
        require(type(self.verified_at) is int and type(self.expires) is int)
        require(
            0
            < self.verified_at
            <= now
            < self.expires
            <= self.verified_at + 1096 * 86400
        )


@dataclass(frozen=True)
class MarketingPermission:
    recipient_hash: str
    approval: str
    expires: int

    def check(self, recipient):
        opaque(self.approval)
        require(self.recipient_hash == fingerprint(recipient))
        require(type(self.expires) is int and time.time() < self.expires)


class InteractionConsent:
    def __init__(self):
        self.withdraw()

    def accept(self, receipt):
        self.receipt = opaque(receipt)

    def record(self, event):
        require(self.receipt and event in ("help-opened", "help-closed"))
        self.counts[event] = self.counts.get(event, 0) + 1

    def withdraw(self):
        self.receipt = None
        self.counts = {}


class Starter:
    def __init__(
        self, db, operator, *, campaigns=False, monthly=False, registration=None
    ):
        self.db = db
        self.operator = operator
        self.campaigns = campaigns is True
        self.monthly = monthly is True
        self.registration = registration
        db.executescript("""
            CREATE TABLE IF NOT EXISTS optout (recipient TEXT PRIMARY KEY, at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS links (token TEXT PRIMARY KEY, recipient TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS offers (
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, terms TEXT NOT NULL,
                cents INTEGER NOT NULL, until INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS memberships (
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, terms TEXT NOT NULL,
                cents INTEGER NOT NULL, accepted INTEGER NOT NULL, cancelled INTEGER
            );
            CREATE UNIQUE INDEX IF NOT EXISTS active ON memberships(owner) WHERE cancelled IS NULL;
            CREATE TABLE IF NOT EXISTS quarantine (
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, body TEXT NOT NULL,
                received INTEGER NOT NULL, state TEXT NOT NULL, policy TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS blocked (owner TEXT PRIMARY KEY, decision TEXT NOT NULL);
        """)

    def advertisement(self, recipient, subject, body, permission):
        require(self.campaigns)
        require(isinstance(permission, MarketingPermission))
        address = mailbox(recipient)
        permission.check(address)
        identity = fingerprint(address)
        line(subject, 100)
        line(body, 2000)
        token = secrets.token_urlsafe(32)
        with self.db:
            self.db.execute(
                "INSERT INTO links VALUES (?, ?)", (fingerprint(token), identity)
            )
            require(
                not self.db.execute(
                    "SELECT 1 FROM optout WHERE recipient=?", (identity,)
                ).fetchone()
            )
        operator = self.operator
        url = operator.origin + "/unsubscribe/" + token
        message = EmailMessage()
        message["Subject"] = "Advertisement — " + subject
        message["From"] = mailbox(operator.email)
        message["To"] = address
        message["Date"] = formatdate(localtime=False, usegmt=True)
        message["Message-ID"] = make_msgid(domain=urlsplit(operator.origin).hostname)
        message["List-Unsubscribe"] = "<" + url + ">"
        message["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
        footer = operator.name + " · " + operator.address
        message.set_content(
            f"Advertisement\n\n{body}\n\n{footer}\nUnsubscribe from all marketing: {url}"
        )
        message.add_alternative(
            f"<p>Advertisement</p><p>{escape(body)}</p><p>{escape(footer)}</p>"
            f'<a href="{url}">Unsubscribe from all marketing</a>',
            subtype="html",
        )
        return message

    def unsubscribe(self, token, method, body=b""):
        require(re.fullmatch("[A-Za-z0-9_-]{43}", token))
        result = self.db.execute(
            "SELECT recipient FROM links WHERE token=?", (fingerprint(token),)
        ).fetchone()
        require(result)
        if method == "GET":
            return (
                '<form method="post"><button name="List-Unsubscribe" value="One-Click">'
                "Unsubscribe from all marketing</button></form>"
            )
        require(method == "POST" and body == b"List-Unsubscribe=One-Click")
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO optout VALUES (?,?)",
                (result[0], int(time.time())),
            )
        return "You’ve unsubscribed from all marketing."

    def offer(self, owner, cents):
        require(self.monthly and type(cents) is int and 50 <= cents <= 1000000)
        price = f"${cents // 100}.{cents % 100:02d}"
        terms = (
            f"{self.operator.name} charges {price} today and automatically renews at {price} "
            "every month until you cancel. There is no minimum commitment. Cancel online "
            f"at {self.operator.origin}/cancel before the next charge to stop future payments, "
            f"or email {self.operator.email}."
        )
        token = secrets.token_hex(32)
        with self.db:
            self.db.execute(
                "INSERT INTO offers VALUES (?,?,?,?,?)",
                (token, opaque(owner), terms, cents, int(time.time()) + 600),
            )
        return (
            f'<form method="post" action="/subscribe"><input type="hidden" name="offer" value="{token}">'
            f"<p><strong>{escape(terms)}</strong></p>"
            '<label><input type="checkbox" name="agree" value="yes" required>'
            "I agree to recurring monthly charges.</label>"
            f'<button type="submit">Subscribe for {price} a month</button></form>'
        )

    def accept(self, owner, token, agree):
        require(self.monthly and agree == "yes")
        now = int(time.time())
        with self.db:
            row = self.db.execute(
                "DELETE FROM offers WHERE id=? AND owner=? AND until>? RETURNING terms,cents",
                (opaque(token), opaque(owner), now),
            ).fetchone()
            require(row)
            try:
                self.db.execute(
                    "INSERT INTO memberships VALUES (?,?,?,?,?,NULL)",
                    (token, owner, row[0], row[1], now),
                )
            except sqlite3.IntegrityError:
                raise PermissionError("Subscription already active") from None
        return (
            f"Accepted {dt.datetime.fromtimestamp(now, dt.UTC).isoformat()}\n{row[0]}"
        )

    def reminder(self, owner):
        row = self.db.execute(
            "SELECT terms,accepted FROM memberships WHERE owner=? AND cancelled IS NULL",
            (opaque(owner),),
        ).fetchone()
        require(row)
        return f"Your monthly subscription remains active. Here are the terms you accepted.\n{row[0]}"

    def cancel(self, owner):
        with self.db:
            self.db.execute(
                "UPDATE memberships SET cancelled=? WHERE owner=? AND cancelled IS NULL",
                (int(time.time()), opaque(owner)),
            )
            self.db.execute("DELETE FROM offers WHERE owner=?", (owner,))
        return "Future renewals are cancelled."

    def stage_text(self, owner, body, accepted_policy):
        now = int(time.time())
        require(isinstance(self.registration, Registration))
        self.registration.check(self.operator, now)
        require(accepted_policy == self.registration.repeat_infringer_policy)
        require(type(body) is bytes and 0 < len(body) <= 4096)
        content = line(body.decode("utf-8"), 4096)
        item = secrets.token_hex(32)
        with self.db:
            self.db.execute(
                "INSERT INTO quarantine VALUES (?,?,?,?,?,?)",
                (item, opaque(owner), content, now, "held", accepted_policy),
            )
            require(
                not self.db.execute(
                    "SELECT 1 FROM blocked WHERE owner=?", (owner,)
                ).fetchone()
            )
        return item

    def takedown(self, item, decision, *, terminate=False):
        with self.db:
            row = self.db.execute(
                "UPDATE quarantine SET state=? WHERE id=? RETURNING owner",
                ("removed-" + opaque(decision), opaque(item)),
            ).fetchone()
            require(row)
            if terminate is True:
                self.db.execute(
                    "INSERT OR REPLACE INTO blocked VALUES (?,?)", (row[0], decision)
                )
