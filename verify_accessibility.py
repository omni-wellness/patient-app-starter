"""Reproduce the keyboard, timing and presentation issues in ACCESSIBILITY.md."""

import hashlib
import json
import os
import time
from pathlib import Path
from urllib.request import urlopen

from verify import running
from verify_browser import browser, devtools


def scanner():
    # Only the test driver reads this file. Never insert it in the shipped page.
    if path := os.getenv("AXE_JS"):
        source = Path(path).read_bytes()
    else:
        with urlopen(
            "https://cdn.jsdelivr.net/npm/axe-core@4.14.1/axe.min.js", timeout=30
        ) as response:
            source = response.read()
    if (
        hashlib.sha256(source).hexdigest()
        != "29348999450cdf2849a8e70b7912fc2da85a849da39c0d0d5394f51d4a9ed95c"
    ):
        raise ValueError("Unexpected axe-core file")
    return source.decode()


def exercise(server, socket, axe):
    call, js, wait, _ = devtools(socket)

    def key(name, shift=False):
        code = {"Tab": 9, "Enter": 13, "Space": 32}.get(name, ord(name[0].upper()))
        for action in ("keyDown", "keyUp"):
            call(
                "Input.dispatchKeyEvent",
                type=action,
                key=" " if name == "Space" else name,
                windowsVirtualKeyCode=code,
                modifiers=8 if shift else 0,
                text=(
                    {"Enter": "\r", "Space": " ", "Tab": ""}.get(name, name)
                    if action == "keyDown"
                    else ""
                ),
            )

    def focus(selector):
        assert js(f"document.activeElement.matches({json.dumps(selector)})"), (
            selector,
            js(
                "document.activeElement.tagName + ' ' + document.activeElement.id + ' ' + document.title"
            ),
        )
        assert js("""(() => {
          const el = document.activeElement, rect = el.getBoundingClientRect();
          return rect.bottom > 0 && rect.top < innerHeight &&
            getComputedStyle(el).outlineStyle !== 'none';
        })()"""), selector

    def scan(screen):
        assert js("document.documentElement.scrollWidth <= innerWidth"), screen
        problems = js("""axe.run(document, {runOnly: {type:'tag',
          values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}
        }).then(r => r.violations.map(v => v.id))""")
        assert problems == [], (screen, problems)

    call(
        "Emulation.setDeviceMetricsOverride",
        width=320,
        height=256,
        deviceScaleFactor=1,
        mobile=False,
    )
    call("Page.navigate", url=server.origin + "/")
    wait("!!document.querySelector('.eligibility')")
    js(axe + "\n;true")
    scan("Choose who is signing in")
    for _ in range(3):
        key("Tab")
    key("Enter")
    focus("h1")
    scan("Contact the clinic")
    key("Tab")
    key("Enter")
    focus("h1")
    key("Tab")
    key("Enter")
    focus("h1")
    key("Tab")
    focus("#invitation")
    call("Input.insertText", text="x" * 32)
    key("Enter")
    wait("!!document.querySelector('#invitation[aria-invalid=true]')")
    focus("#invitation")
    scan("Check the invitation")
    call("Input.insertText", text=server.practice.invite("adult"))
    key("Tab")
    focus("select")
    key("5")
    key("0")
    assert js("document.activeElement.value") == "50", js(
        "document.activeElement.value"
    )
    key("Tab")
    key("Enter")
    wait("!!document.querySelector('fieldset')")
    focus("h1")
    with server.practice.lock:
        (session,) = server.practice.sessions.values()
        assert 2900 < session["until"] - time.monotonic() <= 3000
    scan("Answer the questions")
    # A blank required field is not in error until the person tries to submit.
    tree = call("Accessibility.getFullAXTree")["nodes"]
    editors = [
        node
        for node in tree
        if node["role"]["value"] in ("combobox", "spinbutton", "textbox")
    ]
    assert len(editors) == 3
    for editor in editors:
        properties = {
            prop["name"]: prop["value"].get("value") for prop in editor["properties"]
        }
        assert editor["name"]["value"]
        if editor["role"]["value"] == "combobox":
            assert "Required" in editor["description"]["value"]
        else:
            assert properties["required"]
        assert properties.get("invalid", "false") == "false"
    # Text, borders and focus rings need independent contrast checks.
    assert js(r"""[...document.querySelectorAll('input, textarea, select')].every(el => {
      const rgb = getComputedStyle(el).borderTopColor.match(/\d+/g).map(Number);
      const [r,g,b] = rgb.map(n => n <= 10 ? n/3294.6 : ((n/255+.055)/1.055)**2.4);
      return 1.05 / (.05 + .2126*r + .7152*g + .0722*b) >= 3;
    })""")
    for _ in range(4):
        key("Tab")
    focus("button[type=submit]")
    key("Enter")
    focus("fieldset select")
    assert js("""[...document.querySelectorAll('fieldset [aria-invalid=true]')].length === 3 &&
      [...document.querySelectorAll('fieldset [aria-invalid=true]')].every(input =>
        input.getAttribute('aria-describedby').split(' ').some(id => document.getElementById(id)?.textContent))""")
    scan("Correct required answers")
    for index in (1, 2):
        key("y")
        key("Tab")
        focus("input[type=number]")
        call("Input.insertText", text="-2.5")
        key("Tab")
        focus("textarea")
        call("Input.insertText", text=f"Fictional answer {index}")
        key("Tab")
        key("Enter")
        wait(f"document.querySelectorAll('summary').length === {index}")
        focus("summary")
        key("Space")
        assert js("document.activeElement.parentElement.open")
        assert (
            js(
                "document.activeElement.parentElement.querySelector('dd:last-child').textContent"
            )
            == f"Fictional answer {index}"
        )
        scan("Check saved answers")
        if index == 1:
            for _ in range(4):
                key("Tab", shift=True)
            focus("fieldset select")
    assert js(
        "new Set([...document.querySelectorAll('summary')].map(el => el.textContent)).size === 2"
    )
    js("""document.styleSheets[0].insertRule('*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}');
          document.styleSheets[0].insertRule('p{margin-bottom:2em!important}');
          document.styleSheets[0].insertRule(':root{font-size:200%!important}')""")
    scan("Large text and increased spacing")
    with server.practice.lock:
        session["grant"]["active"] = False
    # A longer time choice must never override withdrawal of access.
    for _ in range(5):
        key("Tab", shift=True)
    focus("fieldset select")
    key("y")
    key("Tab")
    call("Input.insertText", text="1")
    key("Tab")
    call("Input.insertText", text="Fictional answer")
    key("Tab")
    key("Enter")
    wait("!document.querySelector('fieldset')")
    focus("h1")
    assert not js("!!document.querySelector('details, textarea, #account button')")
    assert not server.practice.sessions
    scan("Session expired")


if __name__ == "__main__":
    source = scanner()
    # Keep the scenario reproducible when a practice changes form.json.
    fields = [
        {"key": "visit", "label": "Is this a return visit?", "type": "boolean"},
        {
            "key": "change",
            "label": "How much did the reading change?",
            "type": "number",
        },
        {"key": "notes", "label": "What else would help?", "type": "text"},
    ]
    project = {
        "title": "Your visit",
        "contract": {"patient": {"destination": "review", "fields": fields}},
    }
    with running(project) as server, browser() as socket:
        exercise(server, socket, source)
    print(
        "Keyboard navigation, corrections, history, time choice and revoked access passed in Chrome."
    )
