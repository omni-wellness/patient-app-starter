# Patient app starter

A local practice form for adults and verified guardians. Define the questions in [form.json](form.json). The same checked page handles eligibility, a one-time invitation, responses and sign-out. It runs on Python 3.13 with no application dependencies or JavaScript build step.

**Use fictional information only.** The demo creates fictional approvals and prints invitations in your terminal. It cannot verify a real identity, guardian relationship or clinical authorization. It binds to a random loopback port and uses HTTP. Do not expose the server on a network, share terminal output or enter health information.

## Try it

```sh
python3.13 app.py check
python3.13 app.py demo
```

Open the printed address in your browser. Choose the adult or guardian option and paste the matching invitation. Try a fictional response, expand its history and sign out. Each code works once and expires after 15 minutes. Sessions last up to five minutes. Closing a tab leaves the in-memory session to expire. Signing out clears its answers immediately. Stop the server with Ctrl+C.

## Make a form

Copy [form.json](form.json) and change the title and questions. Use one to twelve required fields with unique keys and labels. Supported types are `text`, `boolean` and `number`. A key starts with a lowercase letter and contains at most 40 letters, digits or underscores. Keep questions short and free of links, credentials and payment details.

```sh
cp form.json visit.json
python3.13 app.py check --form visit.json
python3.13 app.py demo --form visit.json
```

The [template](template.py) rejects unexpected options and checks a SHA-256 digest over the three ordered assets with a zero byte between files. The receipt covers the form and the current policy. An edited form needs a new check. Review changes to the assets and their pin together. The local receipt detects mismatches within the trusted application. It provides no external attestation or identity proof. Protect changes to validation code, CI and asset pins with independent review.

## Boundaries

- The [server](app.py) serves an allowlist of same-origin routes and checks grants at sign-in and on each protected request. The [eligibility checks](eligibility.py) require separate evidence for guardian authority and consent. An age selection alone cannot start a session.
- One-time invites and session handles are random. Only their hashes are kept on the server. Responses are held in memory per session, capped at 20 and deduplicated by request ID. The demo does not deliver them to a clinic. A real service needs an authenticated, auditable review queue.
- The browser uses installed fonts and no third-party scripts, session recording or analytics. The server has no public signup, email delivery, file upload, chart, payment or subscription endpoint.
- [Checkout examples](checkout.py) exercise form encoding and checks on a synthetic expanded test payment. They use the [Checkout Session request](https://docs.stripe.com/api/checkout/sessions/create), [response fields](https://docs.stripe.com/api/checkout/sessions/object) and [idempotency key](https://docs.stripe.com/api/idempotent_requests) formats. No provider is contacted. An actual settlement process must use an authenticated server-side provider response, bind a stored invoice and attempt, reconcile refunds and disputes and atomically prevent double credit.
- [Optional examples](patient_starters.py) exercise consent for two aggregate events, marketing suppression, recurring terms and cancellation, and quarantine of small text samples. They are offline exercises. The demo never imports them. Never treat user-supplied evidence as proof.

Before adapting this code for a clinical service, replace the fictional invitations with a clinic-controlled identity and authorization system. Establish age and proxy verification, revocation, confidentiality rules, TLS, tenant isolation, abuse controls, secure storage, retention, recovery, incident response and accessibility review. Review tracking, legal duties and vendor agreements with the responsible organization. This repository does not certify compliance or authorize clinical use.

## Run the checks

```sh
python3.13 verify.py
python3.13 verify_checkout.py
python3.13 verify_patient_starters.py
python3.13 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r assurance/requirements.txt
.venv/bin/python verify_browser.py
bash formal/check.sh
bash assurance/trivy.sh
```

The browser check uses Chrome at phone width. Set `CHROME_BIN` if `google-chrome` is absent from PATH. CI runs the browser fixture on Linux x86-64 and Python 3.13. The browser test is the only Python step with a third-party dependency. Trivy scans the checkout and test requirement for all HIGH and CRITICAL findings, including unfixed findings. Run it from a clean checkout. The script supports Linux x86-64 and macOS ARM64.

The [TLA+ suite](formal) uses Java 21, curl and sha256sum. It verifies a pinned TLC jar, downloads it if needed, checks the bounded models, confirms important states are reachable and reproduces six deliberately disabled protections.

| Model | Scope |
| --- | --- |
| [AppCreator](formal/AppCreator.tla) | Two revisions, the checked project and template, edits, rehearsal and save |
| [PatientEligibility](formal/PatientEligibility.tla) | Adult and guardian grants, withdrawal and release |
| [PatientIntake](formal/PatientIntake.tla) | Review ownership, screening and one-time handoff |
| [PatientBalance](formal/PatientBalance.tla) | Exact capture, stale replies and settlement |

The models cover selected protocol properties. They include review and billing operations beyond the loopback demo. TLC does not prove the Python server, browser or provider implementations correct.

## License

[Apache License 2.0](LICENSE)
