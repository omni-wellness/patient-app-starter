import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path

from eligibility import digest, unique

ROOT = Path(__file__).resolve().parent
PROFILE = {
    "template": "patient-v1",
    "assets": "e2d62d57ea8d9fb38da352bf5577c7d04cd62e98720afaffcd4ed841f5603784",
    "access": "verified-adult-or-guardian",
    "fonts": "local",
    "replay": False,
    "marketing": False,
    "renewals": False,
    "uploads": False,
}
FILES = ("patient.html", "patient.css", "patient.js")


def require(value):
    if not value:
        raise ValueError("Invalid patient form or request")


def parse(raw):
    require(len(raw) <= 16384)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def assets():
    data = {name: (ROOT / "static" / name).read_bytes() for name in FILES}
    require(hashlib.sha256(b"\0".join(data.values())).hexdigest() == PROFILE["assets"])
    return data


def label(text):
    require(
        type(text) is str
        and text.strip() == text
        and 1 <= len(text) <= 80
        and text.isprintable()
    )
    plain = unicodedata.normalize("NFKC", text).casefold()
    require(
        not re.search(
            r"[<>@]|://|www\.|(?:mailto|javascript|data):|\w+\.\w{2,}|password|passcode|"
            r"one[ _-]?time[ _-]?code|security[ _-]?code|(?:card|bank|routing)[ _-]?(?:number|details)|\bcv[cv]\b",
            plain,
        )
    )
    return plain


def exact(obj, *keys):
    require(type(obj) is dict and set(obj) == set(keys))


def receipt(project):
    exact(project, "title", "contract")
    label(project["title"])
    contract = project["contract"]
    exact(contract, "patient")
    patient = contract["patient"]
    exact(patient, "destination", "fields")
    require(patient["destination"] == "review")
    fields = patient["fields"]
    require(type(fields) is list and 1 <= len(fields) <= 12)
    names, labels = set(), set()
    for field in fields:
        exact(field, "key", "label", "type")
        key = field["key"]
        require(type(key) is str and re.fullmatch("[a-z][a-zA-Z0-9_]{0,39}", key))
        require(key not in ("constructor", "prototype", "toString", "valueOf"))
        require(field["type"] in ("text", "boolean", "number"))
        title = label(field["label"])
        require(label(key) not in names and title not in labels)
        names.add(label(key))
        labels.add(title)
    assets()
    return {**PROFILE, "project": digest(project)}


def verify(project, checked):
    require(digest(receipt(project)) == digest(checked))


def answers(fields, values):
    exact(values, *(f["key"] for f in fields))
    for field in fields:
        value = values[field["key"]]
        if field["type"] == "boolean":
            require(type(value) is bool)
        elif field["type"] == "number":
            require(
                type(value) in (int, float)
                and abs(value) <= 10**9
                and math.isfinite(value)
            )
        else:
            require(
                type(value) is str
                and 1 <= len(value) <= 1000
                and value.strip()
                and value.replace("\n", " ").isprintable()
            )
