from copy import deepcopy
from urllib.parse import parse_qs

from checkout import captured, request


def exercise():
    reference = "a" * 64
    args = (reference, 5700, "https://clinic.invalid")
    headers, body = request(*args, 0)
    assert headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert request(*args, 0) == (headers, body)
    assert request(*args, 1)[0]["Idempotency-Key"] != headers["Idempotency-Key"]
    assert parse_qs(body.decode(), strict_parsing=True) == {
        "mode": ["payment"],
        "client_reference_id": [reference],
        "line_items[0][price_data][product_data][name]": ["Account balance"],
        "line_items[0][price_data][unit_amount]": ["5700"],
        "line_items[0][price_data][currency]": ["usd"],
        "line_items[0][quantity]": ["1"],
        "success_url": ["https://clinic.invalid/?checkout=return"],
        "cancel_url": ["https://clinic.invalid/?checkout=cancel"],
    }
    charge = dict(
        id="ch_example",
        livemode=False,
        status="succeeded",
        currency="usd",
        paid=True,
        captured=True,
        refunded=False,
        disputed=False,
        amount_captured=5700,
        amount_refunded=0,
    )
    intent = dict(
        status="succeeded",
        livemode=False,
        currency="usd",
        amount_received=5700,
        latest_charge=charge,
    )
    session = dict(
        id="cs_test_example",
        mode="payment",
        client_reference_id=reference,
        livemode=False,
        status="complete",
        payment_status="paid",
        currency="usd",
        amount_total=5700,
        payment_intent=intent,
    )
    expected = (session["id"], reference, 5700)
    assert captured(session, *expected) == "ch_example"
    for field, value in [
        ("amount_total", "5700"),
        ("status", "expired"),
        ("mode", "subscription"),
        ("payment_intent.amount_received", 5699),
        ("payment_intent.latest_charge.amount_captured", 5699),
        ("payment_intent.latest_charge.amount_refunded", 1),
        ("payment_intent.latest_charge.disputed", True),
        ("livemode", True),
        ("client_reference_id", "b" * 64),
    ]:
        changed = deepcopy(session)
        target = changed
        *path, key = field.split(".")
        for part in path:
            target = target[part]
        target[key] = value
        try:
            captured(changed, *expected)
        except ValueError:
            continue
        raise AssertionError(field)


if __name__ == "__main__":
    exercise()
    print(
        "Test checkout request encoding, exact capture and invalid provider responses passed."
    )
