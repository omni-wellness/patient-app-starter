import hashlib
import json
import re
import time


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def valid(record, app, version, member, clinic):
    if type(record) is not dict:
        return False
    fields = {
        "clinic",
        "app",
        "version",
        "member",
        "role",
        "active",
        "adultVerified",
        "proof",
        "notice",
        "issued",
        "expires",
    }
    proof = ["proof"]
    if record.get("role") == "guardian":
        proof.extend(["dependent", "authority", "consent"])
    elif record.get("role") != "adult":
        return False
    if set(record) != fields.union(proof):
        return False
    if not all(
        type(record[k]) is str and re.fullmatch("[a-f0-9]{64}", record[k])
        for k in proof
    ):
        return False
    return (
        len({record[k] for k in proof}) == len(proof)
        and type(record["clinic"]) is int
        and record["clinic"] == clinic
        and record["app"] == app
        and record["version"] == version
        and record["member"] == member
        and record["active"] is True
        and record["adultVerified"] is True
        and record["notice"] == "patient-v1"
        and type(record["issued"]) is int
        and type(record["expires"]) is int
        and 0
        < record["issued"]
        <= time.time()
        < record["expires"]
        <= record["issued"] + 90 * 86400
    )


def identity(record, subject):
    if record["role"] == "guardian":
        return digest(["guardian", record["member"], record["dependent"]])
    return subject


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate enrollment field")
    return data
