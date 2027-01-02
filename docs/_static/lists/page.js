// The page "How far does a list get?". The numbers come from py_lift/scripts/count_for_list_page.py.
const listData = {};

(() => {
  const LANGUAGES = { de: "German", en: "English", fr: "French", sl: "Slovenian" };
  const METHODS = { tags: "List of tags", words: "List of words" };
  const CLASSES = { "Finite verbs": "SE_FiniteVerbAnnotator", "Auxiliary verbs": "SE_AuxiliaryVerbAnnotator" };
  const ROWS = 8;
  const folder = document.currentScript.src.replace(/[^/]*$/, "");
  const page = document.getElementById("list-page");
  const chosen = { task: "Finite verbs", language: "de", method: "words" };
  const lists = {}; // what the user made, for each choice
  const counts = {}; // language -> word -> how often it occurs
  let trail = [], note = "";

  /** Create an element. Texts are never read as HTML. */
  function make(name, attributes = {}, ...children) {
    const svg = ["svg", "g", "line", "circle", "path", "text", "polyline", "title"].includes(name);
    const element = svg ? document.createElementNS("http://www.w3.org/2000/svg", name) : document.createElement(name);
    for (const [key, value] of Object.entries(attributes)) {
      if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
      else if (value !== null) element.setAttribute(key, value);
    }
    element.append(...children);
    return element;
  }

  const task = () => listData[chosen.language].tasks[chosen.task];
  const key = () => Object.values(chosen).join();
  const current = () => lists[key()] ??= new Set(task().lists[chosen.method]);
  const percent = (part, whole) => whole ? (part / whole * 100).toFixed(1) + "%" : "–";

  /** How often the entry occurs, and how often it is right to mark it. */
  function numbers(entry, method = chosen.method) {
    if (method === "tags") return Object.hasOwn(task().tags, entry) ? task().tags[entry].slice(0, 2) : [0, 0];
    return [counts[chosen.language].get(entry) ?? 0, Object.hasOwn(task().words, entry) ? task().words[entry] : 0];
  }

  /** How many words are marked with the list, and how many of them are right. */
  function result(entries, method) {
    let found = 0, right = 0;
    for (const entry of entries) {
      const [n, good] = numbers(entry, method);
      found += n;
      right += good;
    }
    return { found, right, recall: right / task().total, precision: found ? right / found : null };
  }

  function results() {
    const rows = [];
    for (const [method, entries] of Object.entries(task().lists)) {
      if (entries.length) rows.push({ name: `LiFT: ${METHODS[method].toLowerCase()}`, mark: method, ...result(entries, method) });
    }
    const [found, right] = task().reference;
    rows.push({ name: "spaCy (reference)", mark: "reference", found, right, recall: right / task().total, precision: right / found });
    rows.push({ name: "Your list", mark: "you", ...result(current(), chosen.method) });
    return rows;
  }

  function change(edit) {
    const before = result(current(), chosen.method);
    edit(current());
    const after = result(current(), chosen.method);
    if (before.precision !== null && (before.recall !== after.recall || before.precision !== after.precision)) trail.push(before);
    draw();
  }

  function add(text) {
    const entries = text.split(/[\s,;]+/).filter(Boolean).map((entry) => chosen.method === "words" ? entry.toLowerCase() : entry);
    const unknown = entries.filter((entry) => !numbers(entry)[0]);
    note = unknown.length ? `Not in these texts, so without effect: ${unknown.join(", ")}` : "";
    change((list) => entries.forEach((entry) => list.add(entry)));
  }

  function remove(entry) {
    note = "";
    change((list) => list.delete(entry));
  }

  function replace(entries) {
    lists[key()] = new Set(entries);
    trail = [];
    note = "";
    draw();
  }

  // ---- The chart

  const SIZE = { width: 400, height: 330, left: 50, right: 12, top: 12, bottom: 44 };
  const x = (share) => SIZE.left + share * (SIZE.width - SIZE.left - SIZE.right);
  const y = (share) => SIZE.height - SIZE.bottom - share * (SIZE.height - SIZE.top - SIZE.bottom);

  function symbol(mark, cx, cy) {
    const background = "var(--color-background-primary)";
    if (mark === "reference") { // a diamond, as it is not a list
      return make("path", { d: `M${cx} ${cy - 9}l9 9l-9 9l-9 -9z`, fill: "var(--color-foreground-primary)", stroke: background, "stroke-width": 2 });
    }
    if (mark === "you") return make("circle", { cx, cy, r: 5.5, fill: "var(--lp-you)", stroke: background, "stroke-width": 1.5 });
    return make("circle", { cx, cy, r: 9, fill: "none", stroke: `var(--lp-${mark})`, "stroke-width": 3 }); // around your list, if it is the same
  }

  /** Put each name next to its point, or below it, where it hides no other name and no point. */
  function placeNames(labels) {
    const overlap = (a, b) => a.x1 < b.x2 && b.x1 < a.x2 && a.y1 < b.y2 && b.y1 < a.y2;
    const points = labels.map(({ px, py }) => ({ x1: px - 10, x2: px + 10, y1: py - 10, y2: py + 10 }));
    const names = [];
    for (const label of labels) {
      const width = label.row.name.length * 7.3;
      for (let down = 0; down < 12 && !label.box; down++) {
        for (const left of label.px > x(0.5) ? [true, false] : [false, true]) {
          // Upwards if the point is at the bottom
          const ty = label.py + down * (label.py > y(0.25) ? -17 : 17), x1 = left ? label.px - 18 - width : label.px + 18;
          const box = { x1, x2: x1 + width, y1: ty - 8, y2: ty + 8 };
          const fits = x1 > x(0) && box.x2 < SIZE.width && ![...points, ...names].some((other) => overlap(box, other));
          if (!label.box && (fits || (down === 11 && !left))) Object.assign(label, { left, ty, box });
        }
      }
      names.push(label.box);
    }
  }

  function chart(rows) {
    const shown = rows.filter((row) => row.precision !== null);
    const svg = make("svg", {
      viewBox: `0 0 ${SIZE.width} ${SIZE.height}`, role: "img",
      "aria-label": shown.map((row) => `${row.name}: found ${percent(row.right, task().total)}, right ${percent(row.right, row.found)}`).join("; "),
    });
    for (const share of [0, 0.25, 0.5, 0.75, 1]) {
      svg.append(
        make("line", { class: "lp-grid", x1: x(share), x2: x(share), y1: y(0), y2: y(1) }),
        make("line", { class: "lp-grid", x1: x(0), x2: x(1), y1: y(share), y2: y(share) }),
        make("text", { x: x(share), y: y(0) + 17, "text-anchor": share === 1 ? "end" : "middle" }, `${share * 100}%`),
        make("text", { x: x(0) - 6, y: y(share) + 4, "text-anchor": "end" }, `${share * 100}%`),
      );
    }
    svg.append(make("text", { x: x(0.5), y: SIZE.height - 6, "text-anchor": "middle" }, "Found (recall)"));
    svg.append(make("text", { transform: `translate(11 ${y(0.5)}) rotate(-90)`, "text-anchor": "middle" }, "Right (precision)"));

    const you = shown.find((row) => row.mark === "you");
    const way = [...trail, ...(you ? [you] : [])];
    svg.append(make("polyline", {
      points: way.map((p) => `${x(p.recall)},${y(p.precision)}`).join(" "),
      fill: "none", stroke: "var(--lp-you)", "stroke-width": 2, "stroke-linejoin": "round", opacity: 0.5,
    }));
    for (const p of trail) svg.append(make("circle", { cx: x(p.recall), cy: y(p.precision), r: 2.5, fill: "var(--lp-you)", opacity: 0.5 }));

    const labels = shown.map((row) => ({ row, px: x(row.recall), py: y(row.precision) }));
    placeNames(labels);
    for (const { left, px, py, ty } of labels) {
      if (Math.abs(ty - py) > 6) svg.append(make("line", { class: "lp-leader", x1: px, y1: py, x2: px + (left ? -16 : 16), y2: ty }));
    }
    for (const { row, px, py } of labels) {
      const text = `${row.name}: found ${percent(row.right, task().total)}, right ${percent(row.right, row.found)}`;
      svg.append(make("g", {}, make("title", {}, text), make("circle", { cx: px, cy: py, r: 13, fill: "transparent" }), symbol(row.mark, px, py)));
    }
    for (const { row, left, px, ty } of labels) {
      svg.append(make("text", { class: "lp-name", x: px + (left ? -18 : 18), y: ty + 4, "text-anchor": left ? "end" : "start" }, row.name));
    }
    return svg;
  }

  // ---- The rest of the page

  function choice(label, name, options) {
    const select = make("select", { onchange: (event) => { chosen[name] = event.target.value; trail = []; note = ""; load(); } });
    for (const [value, text] of Object.entries(options)) {
      select.append(make("option", { value, ...(chosen[name] === value ? { selected: "" } : {}) }, text));
    }
    return make("label", {}, `${label} `, select);
  }

  function table(head, rows) {
    return make("table", {},
      make("thead", {}, make("tr", {}, ...head.map((text, i) => make("th", { scope: "col", class: i ? "lp-number" : null }, text)))),
      make("tbody", {}, ...rows.map((cells) => make("tr", {}, ...cells.map((cell, i) => make("td", { class: i ? "lp-number" : null }, cell))))));
  }

  /** The entry with examples, for tags only. */
  function described(entry, button, good) {
    const cell = make("span", {}, button);
    const examples = chosen.method === "tags" ? task().tags[entry][good ? 2 : 3] : [];
    if (examples.length) cell.append(" ", make("small", {}, examples.join(", ")));
    return cell;
  }

  function missed() {
    const all = chosen.method === "tags" ? task().tags : task().words;
    const rows = Object.keys(all).filter((entry) => !current().has(entry)).map((entry) => [entry, ...numbers(entry)])
      .filter(([, , right]) => right).sort((a, b) => b[2] - a[2] || a[1] - b[1]);
    return table(["Add to your list", "right", "wrong"], rows.slice(0, ROWS).map(([entry, n, right]) => [
      described(entry, make("button", { type: "button", onclick: () => add(entry), "aria-label": `Add ${entry}` }, `+ ${entry}`), true),
      `+${right}`, `+${n - right}`,
    ]));
  }

  function wrong() {
    const rows = [...current()].map((entry) => [entry, ...numbers(entry)]).filter(([, n, right]) => n > right)
      .sort((a, b) => (b[1] - b[2]) - (a[1] - a[2]));
    return table(["Remove from your list", "right", "wrong"], rows.slice(0, ROWS).map(([entry, n, right]) => [
      described(entry, make("button", { type: "button", onclick: () => remove(entry), "aria-label": `Remove ${entry}` }, `− ${entry}`), false),
      `−${right}`, `−${n - right}`,
    ]));
  }

  function code() {
    const name = CLASSES[chosen.task], original = task().lists[chosen.method], list = [...current()].sort();
    const parts = [JSON.stringify(chosen.language)];
    if (chosen.task === "Finite verbs") parts.push(`method="${chosen.method}"`);
    if (!original.length || list.join("\n") !== [...original].sort().join("\n")) parts.push(`entries=${JSON.stringify(list).replaceAll('","', '", "')}`);
    return `from py_lift.annotators.lists import ${name}\n\n${name}(${parts.join(", ")}).process(cas)`;
  }

  function draw() {
    const scroll = page.querySelector(".lp-entries")?.scrollTop ?? 0;
    const original = task().lists[chosen.method], what = chosen.method === "tags" ? "tags" : "words", rows = results();
    const input = make("input", { type: "text", id: "lp-input", "aria-label": `Add ${what}`, placeholder: `Add ${what}, for example ${missedExample()}`, autocapitalize: "off", autocomplete: "off", spellcheck: "false" });
    const entries = [...current()].sort((a, b) => numbers(b)[1] - numbers(a)[1] || a.localeCompare(b));
    page.replaceChildren(
      make("div", { class: "lp-choices" },
        choice("Find", "task", Object.fromEntries(Object.keys(CLASSES).map((name) => [name, name.toLowerCase()]))),
        choice("in", "language", Object.fromEntries(Object.entries(LANGUAGES).filter(([code]) => chosen.task === "Finite verbs" || ["de", "en"].includes(code)))),
        choice("with a", "method", Object.fromEntries(Object.entries(METHODS).filter(([method]) => method in task().lists).map(([m, text]) => [m, text.toLowerCase()])))),
      make("div", { class: "lp-columns" },
        make("section", { class: "lp-box" },
          make("h2", {}, "Your list"),
          make("form", { class: "lp-add", onsubmit: (event) => { event.preventDefault(); add(input.value); document.getElementById("lp-input").focus(); } },
            input, make("button", {}, "Add")),
          make("p", { class: "lp-note", role: "status" }, note || (original.length ? `${entries.length} ${what}. Click on one to remove it.` : `LiFT has no list of ${what} for ${LANGUAGES[chosen.language]} yet. Start your own.`)),
          make("div", { class: "lp-entries" }, ...entries.map((entry) => {
            const [n, right] = numbers(entry);
            return make("button", {
              type: "button", class: n ? null : "lp-unknown", "aria-label": `Remove ${entry}`, onclick: () => remove(entry),
              title: n ? `${n} times in these texts, ${right} times right` : "Not in these texts",
            }, entry);
          })),
          make("div", { class: "lp-buttons" },
            ...(original.length ? [make("button", { type: "button", onclick: () => replace(original) }, "Use the list of LiFT")] : []),
            make("button", { type: "button", onclick: () => replace([]) }, "Start with an empty list"))),
        make("section", { class: "lp-box" },
          chart(rows),
          table(["", "found", "right"], [rows.at(-1), ...rows.slice(0, -1)].map((row) => [
            make("span", {}, make("svg", { viewBox: "0 0 22 22", style: "display: inline; width: 1.1rem; vertical-align: -0.2rem", "aria-hidden": "true" }, symbol(row.mark, 11, 11)), ` ${row.name}`),
            percent(row.right, task().total), percent(row.right, row.found),
          ])))),
      make("div", { class: "lp-columns" },
        make("section", { class: "lp-box" }, make("h2", {}, "What your list misses"), missed()),
        make("section", { class: "lp-box" }, make("h2", {}, "What it marks by mistake"), wrong())),
      make("section", { class: "lp-box" }, make("h2", {}, "Use your list in LiFT"), make("pre", {}, code())));
    page.querySelector(".lp-entries").scrollTop = scroll;
  }

  /** The most frequent entry that is not in the list of LiFT. */
  function missedExample() {
    const all = chosen.method === "tags" ? task().tags : task().words, original = new Set(task().lists[chosen.method]);
    return Object.keys(all).filter((entry) => !original.has(entry)).sort((a, b) => numbers(b)[1] - numbers(a)[1])[0];
  }

  function load() {
    if (chosen.task !== "Finite verbs") {
      chosen.method = "words";
      if (!["de", "en"].includes(chosen.language)) chosen.language = "de";
    }
    const language = chosen.language;
    if (listData[language]) return draw();
    page.append(make("script", {
      src: `${folder}${language}.js`,
      onerror: () => page.replaceChildren("The numbers could not be loaded. Please reload the page."),
      onload: () => {
        counts[language] = new Map(Object.entries(listData[language].words).flatMap(([n, words]) => words.split(" ").map((word) => [word, Number(n)])));
        if (chosen.language === language) draw();
      },
    }));
  }

  load();
})();
