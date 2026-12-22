const csrf = document.querySelector('meta[name="csrf-token"]').content;

async function api(url, method = "GET", body) {
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = res.status === 204 ? {} : await res.json().catch(() => ({}));
  if (!res.ok)
    throw new Error(data.error || "Something went wrong. Please try again.");
  return data;
}

// Sign-up page: make sure both passwords match
const pw2 = document.getElementById("password2");
if (pw2) {
  const pw1 = document.getElementById("password1");
  const check = () =>
    pw2.setCustomValidity(
      pw1.value === pw2.value ? "" : "Passwords do not match.",
    );
  pw1.addEventListener("input", check);
  pw2.addEventListener("input", check);
}

// Dashboard
const createForm = document.getElementById("createForm");
if (createForm) {
  const list = document.getElementById("list");
  const empty = document.getElementById("empty");
  const createErr = document.getElementById("createErr");
  const dlg = document.getElementById("dlg");
  const editForm = document.getElementById("editForm");
  const editErr = document.getElementById("editErr");
  const items = new Map();

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  };
  const busy = (form, on) =>
    (form.querySelector("[type=submit]").disabled = on);
  const toggleEmpty = () => (empty.hidden = items.size > 0);

  function row(u) {
    const li = el("li", "row");
    li.dataset.code = u.code;
    const info = el("div", "info");
    const a = el("a", "short", u.short_url);
    a.href = u.short_url;
    a.target = "_blank";
    a.rel = "noopener";
    info.append(
      a,
      el("p", "long", u.long_url),
      el(
        "p",
        "meta",
        `${u.clicks} clicks · expires ${new Date(u.expiry).toLocaleDateString()}`,
      ),
    );
    const acts = el("div", "acts");
    [
      ["copy", "Copy"],
      ["edit", "Edit"],
      ["delete", "Delete"],
    ].forEach(([k, t]) => {
      const b = el(
        "button",
        "btn ghost" + (k === "delete" ? " danger" : ""),
        t,
      );
      b.type = "button";
      b.dataset.action = k;
      acts.append(b);
    });
    li.append(info, acts);
    return li;
  }

  createForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    createErr.textContent = "";
    const f = new FormData(createForm);
    busy(createForm, true);
    try {
      const u = await api("/v1/urls/", "POST", {
        long_url: f.get("long_url"),
        alias: f.get("alias"),
      });
      items.set(u.code, u);
      list.prepend(row(u));
      createForm.reset();
      toggleEmpty();
    } catch (err) {
      createErr.textContent = err.message;
    } finally {
      busy(createForm, false);
    }
  });

  list.addEventListener("click", async (e) => {
    const b = e.target.closest("button[data-action]");
    if (!b) return;
    const li = b.closest("li");
    const u = items.get(li.dataset.code);
    if (b.dataset.action === "copy") {
      try {
        await navigator.clipboard.writeText(u.short_url);
        b.textContent = "Copied";
      } catch {
        b.textContent = "Copy failed";
      }
      setTimeout(() => (b.textContent = "Copy"), 1500);
    } else if (b.dataset.action === "edit") {
      editErr.textContent = "";
      editForm.long_url.value = u.long_url;
      editForm.alias.value = u.alias || "";
      dlg.dataset.code = u.code;
      dlg.showModal();
    } else if (b.dataset.action === "delete") {
      if (!confirm("Delete this link? This cannot be undone.")) return;
      try {
        await api(`/v1/urls/${u.code}/`, "DELETE");
        items.delete(u.code);
        li.remove();
        toggleEmpty();
      } catch (err) {
        alert(err.message);
      }
    }
  });

  editForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    editErr.textContent = "";
    const code = dlg.dataset.code;
    busy(editForm, true);
    try {
      const u = await api(`/v1/urls/${code}/`, "PATCH", {
        long_url: editForm.long_url.value,
        alias: editForm.alias.value,
      });
      items.set(code, u);
      list.querySelector(`li[data-code="${code}"]`).replaceWith(row(u));
      dlg.close();
    } catch (err) {
      editErr.textContent = err.message;
    } finally {
      busy(editForm, false);
    }
  });
  document
    .getElementById("cancelEdit")
    .addEventListener("click", () => dlg.close());

  api("/v1/urls/")
    .then((d) => {
      d.urls.forEach((u) => {
        items.set(u.code, u);
        list.append(row(u));
      });
      toggleEmpty();
    })
    .catch((err) => (createErr.textContent = err.message));
}
