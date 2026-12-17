import re
import sqlite3
import time
from contextlib import closing
from dataclasses import replace
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory

from patient_starters import (
    InteractionConsent,
    MarketingPermission,
    Operator,
    Registration,
    Starter,
    fingerprint,
)


def denied(action):
    try:
        action()
    except PermissionError:
        return
    raise AssertionError("Unsafe action succeeded")


def workflow():
    operator = Operator(
        "Example Clinic",
        "100 Example Street",
        "Example",
        "CA",
        "90001",
        "https://clinic.invalid",
        "contact@clinic.invalid",
        fingerprint("approved public notice"),
    )
    member = fingerprint("user")
    opt_in = fingerprint("permission")
    now = int(time.time())
    permission = MarketingPermission(
        fingerprint("person@example.invalid"), opt_in, now + 3600
    )
    registration = Registration(
        "synthetic",
        operator.approved_notice_hash,
        now,
        now + 3600,
        fingerprint("notice"),
        fingerprint("contact"),
    )
    with TemporaryDirectory() as directory:
        path = Path(directory) / "starter.db"
        with closing(sqlite3.connect(path)) as db:
            closed = Starter(db, operator)
            denied(
                lambda: closed.advertisement(
                    "person@example.invalid", "Hello", "News", permission
                )
            )
            denied(lambda: closed.offer(member, 899))
            denied(
                lambda: closed.stage_text(
                    member, b"example", registration.repeat_infringer_policy
                )
            )
            consent = InteractionConsent()
            denied(lambda: consent.record("help-opened"))
            consent.accept(opt_in)
            denied(lambda: consent.record("person@example.invalid"))
            consent.record("help-opened")
            consent.withdraw()
            assert not consent.counts
            denied(lambda: consent.record("help-closed"))
            starter = Starter(
                db, operator, campaigns=True, monthly=True, registration=registration
            )
            email = starter.advertisement(
                "person@example.invalid", "News", "Offer <test>", permission
            )
            message = BytesParser(policy=policy.default).parsebytes(email.as_bytes())
            link = str(message["List-Unsubscribe"]).strip("<>")
            assert link.startswith(operator.origin + "/unsubscribe/")
            for part in message.iter_parts():
                content = part.get_content()
                assert (
                    operator.address in content
                    and link in content
                    and "Advertisement" in content
                )
            assert "&lt;test&gt;" in message.get_body().get_content()
            token = link.rsplit("/", 1)[1]
            assert "Unsubscribe" in closed.unsubscribe(token, "GET")
            closed.unsubscribe(token, "POST", b"List-Unsubscribe=One-Click")
            offer = starter.offer(member, 899)
            assert (
                "$8.99" in offer
                and "automatically renews" in offer
                and "/cancel" in offer
            )
            assert (
                offer.index("every month")
                < offer.index("checkbox")
                < offer.index("Subscribe for")
            )
            assert "checked" not in offer and "required" in offer
            order = re.search('name="offer" value="([a-f0-9]+)"', offer)[1]
            denied(lambda: starter.accept(member, order, None))
            denied(lambda: starter.accept(fingerprint("peer"), order, "yes"))
            receipt = starter.accept(member, order, "yes")
            assert "$8.99" in receipt and "/cancel" in receipt
            denied(lambda: starter.accept(member, order, "yes"))
            expired = Starter(
                db, operator, registration=replace(registration, expires=now)
            )
            rules = registration.repeat_infringer_policy
            denied(lambda: expired.stage_text(member, b"example", rules))
            for expected in (None, fingerprint("changed notice")):
                mismatch = Starter(
                    db,
                    replace(operator, approved_notice_hash=expected),
                    registration=registration,
                )
                denied(lambda: mismatch.stage_text(member, b"example", rules))
            item = starter.stage_text(member, b"example", rules)
            assert db.execute(
                "SELECT state FROM quarantine WHERE id=?", (item,)
            ).fetchone() == ("held",)
            starter.takedown(item, fingerprint("operator-decision"), terminate=True)
        with closing(sqlite3.connect(path)) as db:
            sender = Starter(db, operator, campaigns=True, registration=registration)
            denied(
                lambda: sender.advertisement(
                    "PERSON@example.invalid", "Hello", "Offer", permission
                )
            )
            denied(lambda: sender.stage_text(member, b"example", rules))
            assert "/cancel" in sender.reminder(member)
            sender.cancel(member)
            denied(lambda: sender.reminder(member))
            row = db.execute(
                "SELECT terms,accepted,cancelled FROM memberships WHERE id=?", (order,)
            ).fetchone()
            assert row[0] in receipt and now <= row[1] <= row[2]


if __name__ == "__main__":
    workflow()
    print(
        "Email opt-out, recurring consent and cancellation, privacy and quarantined upload passed."
    )
