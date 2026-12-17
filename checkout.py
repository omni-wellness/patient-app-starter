import re
from urllib.parse import urlencode

from eligibility import digest
from template import require


def request(reference, cents, origin, attempt):
    require(type(reference) is str and re.fullmatch("[0-9a-f]{64}", reference))
    require(type(cents) is int and 50 <= cents <= 99_999_999)
    require(type(attempt) is int and attempt >= 0)
    require(
        type(origin) is str
        and re.fullmatch(r"https://[a-z0-9-]+(?:[.][a-z0-9-]+)+", origin)
    )
    body = urlencode(
        {
            "mode": "payment",
            "client_reference_id": reference,
            "line_items[0][price_data][product_data][name]": "Account balance",
            "line_items[0][price_data][unit_amount]": cents,
            "line_items[0][price_data][currency]": "usd",
            "line_items[0][quantity]": 1,
            "success_url": origin + "/?checkout=return",
            "cancel_url": origin + "/?checkout=cancel",
        }
    ).encode("ascii")
    return {
        "Content-Type": "application/x-www-form-urlencoded",
        "Idempotency-Key": digest([reference, attempt]),
    }, body


def captured(session, session_id, reference, cents):
    require(type(session) is dict and type(cents) is int and 50 <= cents <= 99_999_999)
    require(type(reference) is str and re.fullmatch("[0-9a-f]{64}", reference))
    require(
        type(session_id) is str and re.fullmatch(r"cs_test_[A-Za-z0-9]+", session_id)
    )
    require(
        session.get("id") == session_id
        and session.get("client_reference_id") == reference
    )
    require(session.get("mode") == "payment" and session.get("status") == "complete")
    require(
        session.get("payment_status") == "paid" and session.get("livemode") is False
    )
    intent = session.get("payment_intent")
    require(type(intent) is dict and intent.get("status") == "succeeded")
    charge = intent.get("latest_charge")
    require(type(charge) is dict and charge.get("status") == "succeeded")
    require(charge.get("captured") is True and charge.get("paid") is True)
    require(charge.get("disputed") is False and charge.get("refunded") is False)
    require(
        type(charge.get("amount_refunded")) is int and charge["amount_refunded"] == 0
    )
    for obj, key in [
        (session, "amount_total"),
        (intent, "amount_received"),
        (charge, "amount_captured"),
    ]:
        require(obj.get("livemode") is False and obj.get("currency") == "usd")
        require(type(obj.get(key)) is int and obj[key] == cents)
    charge_id = charge.get("id")
    require(type(charge_id) is str and re.fullmatch(r"ch_[A-Za-z0-9]+", charge_id))
    return charge_id
