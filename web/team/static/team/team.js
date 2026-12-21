(() => {
  const desk = document.querySelector("[data-team-version]");
  if (desk) {
    let running = false;
    async function check() {
      if (running || document.hidden) return;
      running = true;
      try {
        const response = await fetch(desk.dataset.versionUrl, {cache: "no-store"});
        if (response.redirected || [401, 403].includes(response.status) ||
            (response.ok && String((await response.json()).revision) !== desk.dataset.teamVersion)) {
          location.replace(desk.dataset.home);
        }
      } catch { /* Authorization on the next request is independent of polling. */ }
      finally { running = false; }
    }
    setInterval(check, 15000);
    document.addEventListener("visibilitychange", check);
    window.addEventListener("pageshow", e => { if (e.persisted) check(); });
  }
  const editor = document.querySelector("[data-editor]");
  if (!editor) return;
  const all = selector => Array.from(editor.querySelectorAll(selector));
  const rows = all("[data-permission]");
  const groups = all(".tm-group");
  const links = all(".tm-index nav a");
  const search = editor.querySelector("[data-find]");
  const confirm = editor.querySelector(".tm-risk input");
  function update() {
    const changed = rows.filter(row => row.dataset.original !== row.querySelector(":checked").value);
    const sensitive = changed.filter(row => row.hasAttribute("data-sensitive") && row.querySelector("[value=write]").checked);
    confirm.required = !!sensitive.length;
    confirm.checked = false;
    confirm.parentElement.hidden = !sensitive.length;
    editor.querySelector("[data-risk-text]").textContent = "Allow sensitive changes to " +
      sensitive.map(row => row.querySelector("strong").textContent).join(", ");
    editor.querySelector("[data-changes]").textContent = changed.length ?
      changed.length + (changed.length === 1 ? " unsaved change" : " unsaved changes") : "No unsaved changes";
    editor.querySelector("[type=submit]").disabled = !changed.length;
    for (const group of groups) {
      const enabled = group.querySelectorAll("input:checked:not([value=none])").length;
      group.querySelector("[data-count]").textContent = enabled + " of " + group.querySelectorAll(".tm-row").length + " shared";
    }
  }
  function mark() {
    const visible = groups.filter(group => !group.hidden);
    const active = visible.filter(group => group.getBoundingClientRect().top < 150).pop() || visible[0];
    links.forEach(link => {
      if (active && link.hash === "#" + active.id) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    });
  }
  function filter() {
    const q = search.value.trim().toLowerCase();
    groups.forEach((group, i) => {
      const title = group.querySelector("h2").textContent.toLowerCase();
      for (const row of group.querySelectorAll(".tm-row")) {
        row.hidden = !title.includes(q) && !row.firstElementChild.textContent.toLowerCase().includes(q);
      }
      links[i].hidden = group.hidden = !group.querySelector(".tm-row:not([hidden])");
    });
    editor.querySelector("[data-empty]").hidden = groups.some(g => !g.hidden);
    mark();
  }
  search.addEventListener("keydown", e => { if (e.key === "Enter") e.preventDefault(); });
  search.addEventListener("input", filter);
  editor.addEventListener("change", e => { if (e.target.type === "radio") update(); });
  editor.addEventListener("reset", () => setTimeout(() => { filter(); update(); }, 0));
  window.addEventListener("scroll", mark, {passive:true, capture:true});
  update();
  mark();
})();
