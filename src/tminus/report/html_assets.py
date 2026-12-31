"""Inline CSS and JavaScript of the HTML report; it must work offline, so nothing is linked."""

from __future__ import annotations

HTML_CSS = """
* { box-sizing: border-box; }
[hidden] { display: none !important; }
html { scroll-behavior: smooth; }
body {
  background: #f6f8fa; color: #1f2328; margin: 0;
  font: 15px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}
a { color: #0969da; }
a:focus-visible, button:focus-visible, summary:focus-visible, input:focus-visible {
  outline: 2px solid #0969da; outline-offset: 2px;
}
code, pre { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.page { max-width: 1240px; margin: 0 auto; padding: 1.25rem 1rem 4rem; }
.title { background: var(--navy); color: #fff; border-radius: 8px; padding: 1.5rem; }
.title h1 { font-size: 1.7rem; line-height: 1.2; margin: 0 0 .25rem; }
.title p { color: #c9d6e4; margin: 0; }
.layout { display: grid; grid-template-columns: minmax(0, 1fr); gap: 1rem; margin-top: 1rem; }
.panel {
  background: #fff; border: 1px solid #d0d7de; border-radius: 8px; padding: 1.25rem;
  margin-bottom: 1rem; scroll-margin-top: 1rem;
}
h2 { color: var(--navy); font-size: 1.25rem; line-height: 1.3; margin: 0 0 .85rem; }
h3 { font-size: 1rem; margin: 1.25rem 0 .4rem; }
h4 { color: #57606a; font-size: .8rem; letter-spacing: .03em; margin: 1.1rem 0 .3rem; }
p { margin: .4rem 0; }
.metadata {
  display: grid; gap: .6rem; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
}
.metadata p { margin: 0; overflow-wrap: anywhere; }
.metadata strong { color: #57606a; font-weight: 600; }
.status { font-size: 1.1rem; font-weight: 700; }
.status.error { color: var(--error); }
.status.warning { color: var(--warning); }
.status.info { color: var(--info); }
.status.ok { color: var(--ok); }
.alert {
  background: var(--warning-tint); border: 1px solid var(--warning); border-left-width: 6px;
  border-radius: 6px; margin: .9rem 0; padding: .8rem 1rem; overflow-wrap: anywhere;
}
.alert ul { margin: .4rem 0; padding-left: 1.2rem; }
.counts {
  display: grid; gap: .6rem; grid-template-columns: repeat(4, minmax(0, 1fr)); margin: 1rem 0;
}
.count {
  background: #f6f8fa; border-radius: 6px; border-top: 4px solid #57606a; padding: .7rem;
}
.count b { display: block; font-size: 1.7rem; line-height: 1.2; }
.count.error { background: var(--error-tint); border-color: var(--error); }
.count.warning { background: var(--warning-tint); border-color: var(--warning); }
.count.info { background: var(--info-tint); border-color: var(--info); }
.table { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; }
th { background: var(--navy); color: #fff; font-size: .85rem; text-align: left; }
th, td { border-bottom: 1px solid #d0d7de; padding: .5rem .65rem; vertical-align: top; }
td.number, th.number { text-align: right; }
td:last-child { white-space: nowrap; }
.pill {
  border-radius: 4px; color: #fff; display: inline-block; font-size: .75rem; font-weight: 700;
  padding: .1rem .45rem; white-space: nowrap;
}
.pill.error { background: var(--error); }
.pill.warning { background: var(--warning); }
.pill.info { background: var(--info); }
.bar { align-items: center; display: grid; gap: .6rem; grid-template-columns: 11rem 1fr 3rem; }
.bar i { background: #54708f; border-radius: 3px; display: block; height: .7rem; }
.toolbar {
  background: #fff; border: 1px solid #d0d7de; border-radius: 8px; display: flex; flex-wrap: wrap;
  align-items: center; gap: .5rem; margin-bottom: 1rem; padding: .7rem; position: sticky; top: 0;
  z-index: 2;
}
.toolbar input[type=search] {
  border: 1px solid #8c959f; border-radius: 6px; flex: 1 1 14rem; font: inherit; min-width: 0;
  padding: .35rem .6rem;
}
.toolbar label { cursor: pointer; white-space: nowrap; }
button {
  background: #f6f8fa; border: 1px solid #d0d7de; border-radius: 6px; color: inherit;
  cursor: pointer; font: inherit; font-size: .85rem; padding: .3rem .65rem;
}
button:hover { background: #eaeef2; }
#shown { color: #57606a; flex-basis: 100%; font-size: .85rem; margin: 0; }
.rule {
  background: #fff; border: 1px solid #d0d7de; border-left: 6px solid var(--info);
  border-radius: 8px; margin: 0 0 .8rem; scroll-margin-top: 8.5rem;
}
.rule.error { border-left-color: var(--error); }
.rule.warning { border-left-color: var(--warning); }
.rule.current { box-shadow: 0 0 0 2px #54708f; }
.rule > summary { cursor: pointer; padding: .8rem 1rem; }
.rule > summary h3 { display: inline; margin: 0 .3rem; overflow-wrap: anywhere; }
.rule > summary .where { color: #57606a; white-space: nowrap; }
.body { border-top: 1px solid #d0d7de; padding: .3rem 1rem 1rem; overflow-wrap: anywhere; }
.meta { color: #57606a; font-size: .87rem; }
.fix { background: #f0f7f2; border-left: 4px solid var(--ok); padding: .6rem .8rem; }
.fix h4 { margin-top: 0; }
.file { border: 1px solid #d0d7de; border-radius: 6px; margin: .6rem 0; }
.file > p { background: #f6f8fa; border-radius: 6px 6px 0 0; margin: 0; padding: .4rem .7rem; }
.file ol { list-style: none; margin: 0; padding: 0; }
.file li {
  border-top: 1px solid #eaeef2; display: grid; gap: .7rem; padding: .4rem .7rem;
  grid-template-columns: 3.5rem minmax(0, 1fr);
}
.line { color: #57606a; font-family: ui-monospace, Menlo, Consolas, monospace; font-size: .82rem;
  text-align: right; }
pre { font-size: .82rem; margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.context { color: #57606a; font-size: .85rem; margin: .2rem 0 0; }
.checklist { list-style: none; padding: 0; }
.note { color: #57606a; }
.panel li { margin: .3rem 0; overflow-wrap: anywhere; }
nav { display: none; }
nav a { color: inherit; display: block; padding: .25rem .5rem; text-decoration: none; }
nav a:hover { background: #eaeef2; border-radius: 4px; }
nav a.finding { border-left: 3px solid var(--info); font-size: .85rem; margin: .3rem 0; }
nav a.finding.error { border-left-color: var(--error); }
nav a.finding.warning { border-left-color: var(--warning); }
@media (min-width: 1020px) {
  .layout.with-nav { grid-template-columns: 260px minmax(0, 1fr); }
  nav {
    align-self: start; display: block; max-height: 100vh; overflow-y: auto; padding: .5rem 0;
    position: sticky; top: 0;
  }
}
@media (max-width: 600px) {
  .counts { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .toolbar { position: static; }
  .rule { scroll-margin-top: 1rem; }
  .file li { grid-template-columns: 2.5rem minmax(0, 1fr); }
  .bar { grid-template-columns: 8.5rem 1fr 2.5rem; }
}
@media print {
  .toolbar, nav { display: none !important; }
  .layout.with-nav { display: block; }
  body { background: #fff; }
  * { print-color-adjust: exact; -webkit-print-color-adjust: exact; }
}
"""

HTML_JS = """
(() => {
  const toolbar = document.querySelector(".toolbar");
  if (!toolbar) return;
  toolbar.hidden = false;
  const search = document.getElementById("search");
  const boxes = [...toolbar.querySelectorAll("input[type=checkbox]")];
  const links = new Map(
    [...document.querySelectorAll("nav a.finding")].map(a => [a.hash.slice(1), a]));
  const groups = [...document.querySelectorAll("details.rule")].map(el => ({
    el, link: links.get(el.id), severity: el.dataset.severity, wasOpen: el.open, files: null,
    total: Number(el.dataset.count),
  }));
  const total = groups.reduce((sum, g) => sum + g.total, 0);
  let current = null, searching = false, timer = 0;

  // The search text is collected once, on the first search, so large reports open quickly.
  const index = group => {
    group.about = group.el.querySelector("summary").textContent.toLowerCase() + " " +
      [...group.el.querySelectorAll(".about")].map(e => e.textContent).join(" ").toLowerCase();
    group.files = [...group.el.querySelectorAll(".file")].map(el => {
      const path = el.querySelector("code").textContent;
      return {el, rows: [...el.querySelectorAll("li")].map(row => ({
        el: row,
        text: (path + ":" + [...row.children].map(c => c.textContent).join(" ")).toLowerCase(),
      }))};
    });
  };

  const apply = () => {
    const query = search.value.trim().toLowerCase();
    const wanted = new Set(boxes.filter(b => b.checked).map(b => b.value));
    if (query && !searching) groups.forEach(g => { g.wasOpen = g.el.open; });
    let shown = 0, rules = 0;
    for (const group of groups) {
      let hits = group.total;
      if (query || group.files) {
        if (!group.files) index(group);
        const all = !query || group.about.includes(query);
        hits = 0;
        for (const file of group.files) {
          let inFile = 0;
          for (const row of file.rows) {
            const match = all || row.text.includes(query);
            row.el.hidden = !match;
            if (match) inFile += 1;
          }
          file.el.hidden = !inFile;
          hits += inFile;
        }
      }
      const visible = hits > 0 && wanted.has(group.severity);
      group.el.hidden = !visible;
      if (group.link) group.link.hidden = !visible;
      if (query) group.el.open = visible;
      else if (searching) group.el.open = group.wasOpen;
      if (visible) { shown += hits; rules += 1; }
    }
    searching = Boolean(query);
    for (const heading of document.querySelectorAll(".severity")) {
      heading.hidden = !groups.some(g => g.severity === heading.dataset.severity && !g.el.hidden);
    }
    document.getElementById("shown").textContent =
      `Showing ${shown} of ${total} findings in ${rules} of ${groups.length} rules`;
    document.getElementById("no-match").hidden = shown > 0;
  };

  const select = group => {
    if (current) current.el.classList.remove("current");
    current = group;
    group.el.classList.add("current");
  };
  const go = group => {
    select(group);
    group.el.open = true;
    group.el.querySelector("summary").focus({preventScroll: true});
    group.el.scrollIntoView();
  };
  const step = by => {
    const visible = groups.filter(g => !g.el.hidden);
    if (!visible.length) return;
    const at = visible.indexOf(current);
    const next = at < 0 ? (by > 0 ? 0 : visible.length - 1) : at + by;
    go(visible[Math.max(0, Math.min(visible.length - 1, next))]);
  };
  // A link to a finding that a filter hides clears the filters first.
  const openLinked = () => {
    const group = groups.find(g => g.el.id === location.hash.slice(1));
    if (!group) return;
    if (group.el.hidden) {
      search.value = "";
      boxes.forEach(b => { b.checked = true; });
      apply();
    }
    go(group);
  };

  search.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(apply, 150); });
  boxes.forEach(b => b.addEventListener("change", apply));
  groups.forEach(g => g.el.querySelector("summary").addEventListener("click", () => select(g)));
  document.getElementById("previous").addEventListener("click", () => step(-1));
  document.getElementById("next").addEventListener("click", () => step(1));
  const setOpen = open => groups.forEach(g => { if (!g.el.hidden) g.el.open = open; });
  document.getElementById("expand").addEventListener("click", () => setOpen(true));
  document.getElementById("collapse").addEventListener("click", () => setOpen(false));
  document.addEventListener("click", event => {
    const link = event.target.closest("a[href^='#']");
    if (link && link.hash === location.hash) openLinked();
  });
  window.addEventListener("hashchange", openLinked);
  window.addEventListener("beforeprint", () => setOpen(true));
  apply();
  openLinked();
})();
"""
