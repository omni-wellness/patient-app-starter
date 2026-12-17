const view = document.getElementById("view");
const account = document.getElementById("account");
const notice = document.getElementById("notice");
const error = document.getElementById("error");

const lifetime = new AbortController();

function el(tag, text, css) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (css) node.className = css;
  return node;
}

function button(label, click, css) {
  const node = el("button", label, css);
  node.type = "button";
  node.onclick = click;
  return node;
}

function clearView() {
  lifetime.abort();
  account.replaceChildren();
  view.replaceChildren();
  notice.textContent = error.textContent = "";
}

function unavailable(title, detail) {
  const card = el("section", undefined, "sheet unavailable");
  card.append(el("h1", title), el("p", detail));
  view.replaceChildren(card);
  view.setAttribute("aria-busy", "false");
}

function expired() {
  clearView();
  unavailable("Please sign in again", "Reload the page with a new invitation to continue.");
}

class Refusal extends Error {
  constructor(status) {
    super();
    this.status = status;
  }
}

async function request(path, body, access) {
  const headers = new Headers();
  if (access) headers.set("X-Patient-Session", access.handle);
  if (body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, {
    headers,
    method: body ? "POST" : "GET",
    body: body ? JSON.stringify(body) : undefined,
    credentials: "omit",
    cache: "no-store",
    referrerPolicy: "no-referrer",
    redirect: "error",
    signal: AbortSignal.any([lifetime.signal, AbortSignal.timeout(30000)]),
  });
  if (!response.ok) throw new Refusal(response.status);
  const result = await response.json();
  lifetime.signal.throwIfAborted();
  return result;
}

function failure(cause) {
  if (cause instanceof Refusal && [401, 403].includes(cause.status)) return expired();
  if (cause instanceof Refusal && [404, 409].includes(cause.status)) {
    error.textContent = "This form has changed. Refresh the page before continuing.";
  } else if (cause instanceof Refusal && [413, 422].includes(cause.status)) {
    error.textContent = "Check your answers and shorten any long responses before trying again.";
  } else {
    error.textContent = "We couldn’t confirm that change. Check your past responses before trying again.";
  }
}

function answerField(field, index) {
  const input =
    field.type === "boolean" ? el("select") : field.type === "number" ? el("input") : el("textarea");
  if (input instanceof HTMLSelectElement) {
    input.add(new Option("Choose an answer", ""));
    input.add(new Option("Yes", "yes"));
    input.add(new Option("No", "no"));
  } else if (input instanceof HTMLInputElement) {
    input.type = "number";
    input.step = "any";
    input.min = "-1000000000";
    input.max = "1000000000";
    input.inputMode = "decimal";
  } else {
    input.maxLength = 1000;
    input.rows = 3;
    input.spellcheck = false;
    input.oninput = () => input.setCustomValidity(input.value.trim() ? "" : "Enter an answer.");
  }
  input.required = true;
  input.id = "answer-" + index;
  return input;
}

function formFor(form, access) {
  const sheet = el("form", undefined, "sheet");
  sheet.autocomplete = "off";
  sheet.append(el("h2", access ? "Your answers" : "Form preview"));
  sheet.append(
    el(
      "p",
      access
        ? "Answer each question using fictional information. Your answers disappear when you sign out."
        : "Try the questions below. Your answers won’t be sent.",
    ),
  );
  const fields = el("fieldset");
  const inputs = form.fields.map((field, index) => {
    const input = answerField(field, index);
    const label = el("label", field.label);
    label.htmlFor = input.id;
    fields.append(label, input);
    return input;
  });
  sheet.append(fields);
  const send = el("button", "Save practice answers", "primary");
  send.type = "submit";
  send.disabled = !access;
  sheet.append(send);

  const requestId = crypto.randomUUID();
  sheet.onsubmit = async (event) => {
    event.preventDefault();
    if (!access || send.disabled) return;
    const values = Object.create(null);
    inputs.forEach((input, i) => {
      const field = form.fields[i];
      values[field.key] =
        field.type === "boolean"
          ? input.value === "yes"
          : field.type === "number"
            ? Number(input.value)
            : input.value.trim();
    });
    fields.disabled = send.disabled = true;
    error.textContent = "";
    notice.textContent = "Saving your practice answers…";
    try {
      await request(
        "/submit",
        { version: form.version, requestId, fields: values },
        access,
      );
    } catch (cause) {
      notice.textContent = "";
      failure(cause);
      fields.disabled = send.disabled = false;
      return;
    }
    sheet.replaceChildren(el("h2", "Answers saved"));
    notice.textContent = "Practice answers saved.";
    await refresh(access);
  };
  return sheet;
}

function answers(item) {
  const values = el("dl");
  for (const field of item.fields) {
    const value = item.values[field.key];
    const text = typeof value === "boolean" ? (value ? "Yes" : "No") : String(value);
    const detail = el("dd", text);
    detail.dir = "auto";
    values.append(el("dt", field.label), detail);
  }
  return values;
}

export function submittedTime(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}(Z|\+00:00)$/.test(value))
    return "Time unavailable";
  const instant = new Date(value);
  if (!Number.isFinite(instant.valueOf()) || instant.toISOString() !== value.replace("+00:00", "Z"))
    return "Time unavailable";
  return instant.toLocaleString(undefined, {
    year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short",
  });
}


async function refresh(access) {
  const form = await request("/data", null, access);
  const heading = el("h1", form.title, "heading");
  const history = el("section", undefined, "sheet");
  history.append(el("h2", "Your past responses"));
  if (!form.items.length) history.append(el("p", "No responses yet."));
  for (const item of form.items) {
    const row = el("details");
    row.append(el("summary", submittedTime(item.submittedAt)), answers(item));
    history.append(row);
  }
  const grid = el("div", undefined, "layout");
  grid.append(formFor(form, access), history);
  view.replaceChildren(heading, grid);
  view.setAttribute("aria-busy", "false");
}

function signIn(role) {
  const form = el("form", undefined, "sheet eligibility");
  form.autocomplete = "off";
  const input = el("input");
  input.id = "invitation";
  input.required = true;
  input.type = "password";
  input.maxLength = 64;
  const label = el("label", "One-time invitation code");
  label.htmlFor = input.id;
  const submit = el("button", "Open practice form", "primary");
  submit.type = "submit";
  form.append(el("h1", role === "adult" ? "Adult sign-in" : "Guardian sign-in"), label, input, submit);
  form.append(button("Back", eligibility));
  view.replaceChildren(form);
  input.focus();
  form.onsubmit = async (event) => {
    event.preventDefault();
    submit.disabled = true;
    error.textContent = "";
    try {
      const access = await request("/session", { role, code: input.value.trim(), notice: "patient-v1" });
      if (!/^[a-f0-9]{64}$/.test(access.handle) || !Number.isInteger(access.seconds) ||
          access.seconds < 1 || access.seconds > 300) throw new Error();
      input.value = "";
      const timer = setTimeout(expired, access.seconds * 1000);
      lifetime.signal.addEventListener("abort", () => clearTimeout(timer), { once: true });
      account.replaceChildren(button("Sign out", async () => {
        view.replaceChildren();
        try {
          await request("/logout", {}, access);
          clearView();
          unavailable("Signed out", "Your practice answers have been cleared.");
        } catch {
          expired();
        }
      }));
      await refresh(access);
    } catch {
      input.value = "";
      submit.disabled = false;
      error.textContent = "Unable to open the form. Check the invitation and your sign-in choice.";
    }
  };
}

function eligibility() {
  error.textContent = "";
  const sheet = el("section", undefined, "sheet eligibility");
  const choices = el("div", undefined, "actions");
  choices.append(
    button("I’m 18 or older", () => signIn("adult")),
    button("I’m a verified adult guardian", () => signIn("guardian")),
    button("Neither applies", () => unavailable("Please contact the clinic", "Ask the clinic how to get help without signing in.")),
  );
  sheet.append(
    el("h1", "Who’s signing in?"),
    el("p", "Use your own invitation. If you’re under 18, ask your parent or guardian to contact the clinic."),
    el("p", "Your practice session lasts up to five minutes. No answers are sent to a clinic."),
    choices,
  );
  view.replaceChildren(sheet);
  view.setAttribute("aria-busy", "false");
}

window.addEventListener("pagehide", clearView);
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});
eligibility();
