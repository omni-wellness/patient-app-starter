const view = document.getElementById("view");
const account = document.getElementById("account");
const notice = document.getElementById("notice");
const error = document.getElementById("error");
const warning = document.getElementById("warning");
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

function show(content, { initial = false } = {}) {
  notice.textContent = error.textContent = "";
  view.replaceChildren(content);
  view.setAttribute("aria-busy", "false");
  const heading = view.querySelector("h1");
  document.title = heading.textContent + " · Example Clinic";
  if (!initial) {
    heading.tabIndex = -1;
    heading.focus();
  }
}

function clearView() {
  lifetime.abort();
  account.replaceChildren();
  view.replaceChildren();
  notice.textContent = error.textContent = warning.textContent = "";
}

function unavailable(title, detail, action) {
  const card = el("section", undefined, "sheet unavailable");
  card.append(el("h1", title), el("p", detail));
  if (action) card.append(action);
  show(card);
}

function restart() {
  return button("Use another invitation", () => location.reload());
}

function expired() {
  clearView();
  unavailable("Please sign in again", "Your session ended. Use a new invitation to start over.", restart());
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
  const timeout = AbortSignal.timeout(30000);
  const signal = path === "/logout" ? timeout : AbortSignal.any([lifetime.signal, timeout]);
  const response = await fetch(path, {
    headers,
    method: body ? "POST" : "GET",
    body: body ? JSON.stringify(body) : undefined,
    credentials: "omit",
    cache: "no-store",
    referrerPolicy: "no-referrer",
    redirect: "error",
    signal,
  });
  if (!response.ok) throw new Refusal(response.status);
  const result = await response.json();
  signal.throwIfAborted();
  return result;
}

function accessEnded(cause) {
  if (lifetime.signal.aborted) return true;
  if (cause instanceof Refusal && [401, 403].includes(cause.status)) {
    expired();
    return true;
  }
  return false;
}

function reportError(text) {
  error.textContent = text;
  error.tabIndex = -1;
  error.focus();
}

function addField(parent, input, question, hint, required = true) {
  // Native required fields can announce an error on first focus in Firefox.
  // Mark required questions up front and expose errors only on submit.
  if (required) input.setAttribute("aria-required", "true");
  const label = el("label", question);
  label.htmlFor = input.id;
  parent.append(label);
  const help = el("p", hint, "hint");
  help.id = input.id + "-hint";
  if (hint) parent.append(help);
  const message = el("p", "", "problem");
  message.id = input.id + "-error";
  parent.append(input, message);
  function describe(text) {
    message.textContent = text;
    if (text) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
    const ids = [text && message.id, hint && help.id].filter(Boolean);
    if (ids.length) input.setAttribute("aria-describedby", ids.join(" "));
    else input.removeAttribute("aria-describedby");
  }
  input.addEventListener("input", () => {
    describe("");
    error.textContent = "";
  });
  describe("");
  return describe;
}

function answerField(parent, field, index) {
  const input =
    field.type === "boolean" ? el("select") : field.type === "number" ? el("input") : el("textarea");
  let hint;
  if (field.type === "boolean") {
    // Some browsers omit the required state from a native select's accessibility tree.
    hint = "Required.";
    input.add(new Option("Choose", ""));
    input.add(new Option("Yes", "yes"));
    input.add(new Option("No", "no"));
  } else if (field.type === "number") {
    input.type = "number";
    input.step = "any";
    input.min = "-1000000000";
    input.max = "1000000000";
    hint = "You can enter a decimal number.";
  } else {
    input.rows = 3;
    input.spellcheck = false;
    hint = "Up to 1,000 characters.";
  }
  input.id = "answer-" + index;
  const describe = addField(parent, input, field.label, hint);

  function problem() {
    if (field.type === "boolean") return input.value ? "" : "Choose Yes or No.";
    if (field.type === "number") return input.value && input.validity.valid ? "" : "Enter a number between −1,000,000,000 and 1,000,000,000.";
    if (!input.value.trim()) return "Enter an answer.";
    if (Array.from(input.value).length > 1000) return "Shorten your answer to 1,000 characters or fewer.";
    if (/[\p{C}\p{Z}]/u.test(input.value.replace(/[ \n]/g, "")))
      return "Remove special spacing or hidden characters. Use regular spaces and line breaks.";
    return "";
  }
  function read(values) {
    const message = problem();
    describe(message);
    if (message) return input;
    values[field.key] =
      field.type === "boolean" ? input.value === "yes" :
      field.type === "number" ? input.valueAsNumber : input.value.trim();
    return null;
  }
  return read;
}

function formFor(form, access) {
  const sheet = el("form", undefined, "sheet");
  sheet.autocomplete = "off";
  sheet.noValidate = true;
  const title = el("h2", "Your answers");
  title.id = "questions";
  sheet.setAttribute("aria-labelledby", title.id);
  sheet.append(title, el("p", "All questions are required. Use fictional information. Signing out clears your answers."));
  const fields = el("fieldset");
  fields.setAttribute("aria-labelledby", title.id);
  const readers = form.fields.map((field, index) => answerField(fields, field, index));
  const send = el("button", "Save practice answers", "primary");
  send.type = "submit";
  sheet.append(fields, send);

  const requestId = crypto.randomUUID();
  sheet.onsubmit = async (event) => {
    event.preventDefault();
    if (send.disabled) return;
    notice.textContent = error.textContent = "";
    const values = Object.create(null);
    const problems = readers.map(read => read(values)).filter(Boolean);
    if (problems.length) {
      error.textContent = problems.length === 1 ? "Check one answer." : "Check " + problems.length + " answers.";
      problems[0].focus();
      return;
    }
    const body = { version: form.version, requestId, fields: values };
    if (new TextEncoder().encode(JSON.stringify(body)).length > 16384) {
      reportError("Your answers are too long together. Shorten one or more answers and try again.");
      return;
    }
    fields.disabled = send.disabled = true;
    notice.textContent = "Saving your practice answers…";
    try {
      await request("/submit", body, access);
    } catch (cause) {
      if (accessEnded(cause)) return;
      notice.textContent = "";
      fields.disabled = send.disabled = false;
      reportError(cause instanceof Refusal
        ? "We couldn’t save your answers. Check the questions and try again."
        : "We couldn’t confirm the save. Try again with the same answers.");
      return;
    }
    await refresh(access, true);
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


async function refresh(access, saved = false) {
  let form;
  try {
    form = await request("/data", null, access);
  } catch (cause) {
    if (accessEnded(cause)) return;
    const retry = button("Try again", () => {
      retry.disabled = true;
      refresh(access, saved);
    });
    unavailable(saved ? "Answers saved" : "You’re signed in",
      "We couldn’t load your form. Try again to see your answers.", retry);
    return;
  }
  const content = document.createDocumentFragment();
  const history = el("section", undefined, "sheet");
  const title = el("h2", "Your past responses");
  title.id = "responses";
  history.setAttribute("aria-labelledby", title.id);
  history.append(title);
  if (!form.items.length) history.append(el("p", "No responses yet."));
  form.items.forEach((item, index) => {
    const row = el("details");
    const summary = el("summary");
    summary.append(el("span", "Saved response " + (index + 1) + " · " + submittedTime(item.submittedAt)));
    row.append(summary, answers(item));
    history.append(row);
  });
  const grid = el("div", undefined, "layout");
  if (form.items.length < 20) {
    grid.append(formFor(form, access));
  } else {
    grid.append(el("p", "You’ve saved 20 responses. You can review them until you sign out.", "sheet"));
  }
  grid.append(history);
  content.append(el("h1", form.title, "heading"), grid);
  show(content, { initial: saved });
  if (saved) {
    notice.textContent = "Practice answers saved. Expand the response to review your answers.";
    history.querySelector("details:last-child summary").focus();
  }
}

function beginSession(access) {
  const ends = new Date(Date.now() + access.seconds * 1000);
  const deadline = el("p", "Automatic sign-out at " + ends.toLocaleTimeString());
  const warn = setTimeout(() => {
    warning.textContent = "One minute left. Signing out clears your answers.";
  }, Math.max(0, access.seconds - 60) * 1000);
  const timer = setTimeout(expired, access.seconds * 1000);
  lifetime.signal.addEventListener("abort", () => {
    clearTimeout(warn);
    clearTimeout(timer);
  }, { once: true });
  const signOut = button("Sign out", async () => {
    clearView();
    notice.textContent = "Signing out…";
    try {
      await request("/logout", {}, access);
      unavailable("Signed out", "Your practice answers have been cleared.", restart());
    } catch {
      expired();
    }
  });
  account.replaceChildren(deadline, signOut);
}

function signIn(role) {
  const form = el("form", undefined, "sheet eligibility");
  form.noValidate = true;
  form.append(el("h1", role === "adult" ? "Adult sign-in" : "Guardian sign-in"));
  const input = el("input");
  input.id = "invitation";
  input.type = "password";
  input.autocomplete = "one-time-code";
  const describe = addField(form, input, "One-time invitation code", "Paste the 32-character code from your invitation.");
  const minutes = el("select");
  minutes.id = "session-minutes";
  for (const n of [5, 10, 15, 30, 50]) minutes.add(new Option(n + " min", String(n)));
  addField(form, minutes, "Time before automatic sign-out", "Choose how long you need. Signing out clears your answers.", false);
  const submit = el("button", "Open practice form", "primary");
  submit.type = "submit";
  const back = button("Back", () => eligibility());
  form.append(submit, back);
  show(form);
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    const code = input.value.trim();
    if (!/^[A-Za-z0-9_-]{32}$/.test(code)) {
      describe("Enter all 32 characters from your invitation.");
      input.focus();
      input.select();
      return;
    }
    describe("");
    notice.textContent = "Opening your practice form…";
    submit.disabled = back.disabled = minutes.disabled = input.disabled = true;
    let access;
    try {
      access = await request("/session", { role, code, notice: "patient-v1", minutes: Number(minutes.value) });
      if (!/^[a-f0-9]{64}$/.test(access.handle) || !Number.isInteger(access.seconds) ||
          access.seconds < 1 || access.seconds > Number(minutes.value) * 60) throw new Error();
    } catch (cause) {
      if (lifetime.signal.aborted) return;
      notice.textContent = "";
      submit.disabled = back.disabled = minutes.disabled = input.disabled = false;
      input.value = "";
      describe(cause instanceof Refusal
        ? "Check your code and sign-in choice. If the code expired or was already used, get a new invitation."
        : "We couldn’t connect. Check your connection and enter the code again.");
      input.focus();
      return;
    }
    input.value = "";
    beginSession(access);
    await refresh(access);
  };
}

function eligibility(initial = false) {
  const sheet = el("section", undefined, "sheet eligibility");
  const choices = el("div", undefined, "actions");
  choices.append(
    button("I’m 18 or older", () => signIn("adult")),
    button("I’m a verified adult guardian", () => signIn("guardian")),
    button("Neither applies", () => unavailable("Please contact the clinic",
      "Ask the clinic how to get help without signing in.", button("Back", () => eligibility()))),
  );
  sheet.append(
    el("h1", "Who’s signing in?"),
    el("p", "Use your own invitation. If you’re under 18, ask your parent or guardian to contact the clinic."),
    el("p", "You can choose up to 50 minutes to practice. No answers are sent to a clinic."),
    choices,
  );
  show(sheet, { initial });
}

window.addEventListener("pagehide", clearView);
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});
eligibility(true);
