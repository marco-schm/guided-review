"use strict";

const $ = (id) => document.getElementById(id);
let data = JSON.parse($("data").textContent);
const live = data.mode === "live";
const auth = location.hash.slice(1);
let pos = 0,
  focus = 0,
  selectedCase,
  stops = [],
  busy = false,
  ended = false;
let rows = [],
  firstDifference,
  previous;
const expanded = new Set(),
  byteSelection = new Map(),
  fileSelection = new Map();
const frameSelection = new Map();

function el(parent, tag, label, cls) {
  const node = document.createElement(tag);
  if (label !== undefined) node.textContent = String(label);
  if (cls) node.className = cls;
  parent.append(node);
  return node;
}

function button(parent, label, action, cls, disabled = false) {
  const b = el(parent, "button", label, cls);
  b.disabled = disabled;
  b.onclick = action;
  return b;
}

function select(parent, name, choices, current, action) {
  const input = el(parent, "select");
  input.setAttribute("aria-label", name);
  for (const [key, label] of choices) el(input, "option", label).value = key;
  input.value = current;
  input.onchange = () => action(input.value);
  return input;
}

function panel(parent, title, cls) {
  const section = el(parent, "section");
  const head = el(section, "h2", title);
  const body = el(section, "div", undefined, cls);
  return { head, body };
}

async function request(action, args = {}) {
  const response = await fetch("/session", {
    method: "POST",
    cache: "no-store",
    credentials: "omit",
    redirect: "error",
    headers: { "Content-Type": "application/json", Authorization: "Bearer " + auth },
    body: JSON.stringify({ action, version: data.state?.version, ...args }),
  });
  if (!response.ok) throw Error("Debugger unavailable");
  return response.json();
}

async function task(fn) {
  if (busy || ended) return;
  busy = true;
  $("status").hidden = false;
  $("switch").inert = $("workspace").inert = $("controls").inert = true;
  $("status").textContent = "Waiting for debugger…";
  try {
    const warning = await fn();
    if (ended) {
      $("workspace").replaceChildren();
      $("controls").replaceChildren();
      $("status").textContent = "Session ended. No active VM.";
    } else {
      draw();
      if (warning) {
        $("status").hidden = false;
        $("status").textContent = warning;
      }
    }
  } catch {
    ended = true;
    $("status").textContent =
      "Session unavailable. Any displayed values are from the last stop. Execution is unverified.";
  } finally {
    busy = false;
    $("switch").inert = $("workspace").inert = $("controls").inert = ended;
  }
}

function move(i) {
  pos = Math.max(0, Math.min(i, rows.length - 1));
  frameSelection.clear();
  fileSelection.clear();
  draw();
}

function step(action) {
  task(async () => {
    const next = await request(action, { breakpoints: stops });
    if (next.finished) {
      ended = true;
      return;
    }
    if (next.rejected) {
      stops = next.breakpoints;
      return "Still paused. Breakpoint unavailable at that line. Restored previous breakpoints.";
    }
    previous = data.state;
    data.state = next;
    focus = 0;
    fileSelection.clear();
    expanded.clear();
  });
}

function flat(vars, result = new Map(), prefix = "") {
  for (const v of vars || []) {
    const key = prefix + v.name;
    result.set(key, v);
    flat(v.children, result, key + ".");
  }
  return result;
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const display = (v) => (live || v.format === "literal" ? String(v.value) : JSON.stringify(v.value));
const comparable = (v) => v && [v.type, v.value, v.bytes];
function different(left, right) {
  if (!left || !right || left.point !== right.point || left.frames.length !== right.frames.length)
    return true;
  return left.frames.some((f, i) => {
    const other = right.frames[i];
    const a = flat(f.vars),
      b = flat(other.vars);
    return (
      f.name !== other.name ||
      a.size !== b.size ||
      [...a].some(([key, v]) => !same(comparable(v), comparable(b.get(key))))
    );
  });
}

function setCase(name) {
  selectedCase = name;
  pos = 0;
  fileSelection.clear();
  frameSelection.clear();
  if (live) return;
  const entries = Object.entries(data.runs);
  const count = Math.max(...entries.map(([, run]) => run.traces[name].length));
  rows = Array.from({ length: count }, (_, i) =>
    Object.fromEntries(entries.map(([side, run]) => [side, run.traces[name][i]])),
  );
  firstDifference = data.mode === "record" ? rows.findIndex((r) => different(r.base, r.head)) : -1;
}

function controls() {
  const nav = $("controls");
  nav.replaceChildren();
  if (data.cases.length > 1) {
    select(
      nav,
      "Case",
      data.cases.map((c) => [c, c]),
      selectedCase,
      (c) => {
        setCase(c);
        draw();
      },
    );
  } else el(nav, "strong", selectedCase);
  if (live) {
    for (const [cmd, label] of [
      ["continue", "▷ Resume"],
      ["next", "Step over"],
      ["stepIn", "Step in"],
      ["stepOut", "Step out"],
      ["stop", "■ Stop"],
    ]) {
      button(nav, label, () => step(cmd), cmd === "continue" ? "primary" : cmd === "stop" ? "stop" : "");
    }
    el(nav, "small", stops.length + " breakpoints · thread " + data.state.thread);
    $("status").textContent = "Paused · " + data.state.point + " · " + data.state.frames[0].name;
    return;
  }
  button(nav, "← Back", () => move(pos - 1), "", !pos);
  button(nav, "Next →", () => move(pos + 1), "primary", pos === rows.length - 1);
  const slider = el(nav, "input");
  slider.type = "range";
  slider.min = 0;
  slider.max = rows.length - 1;
  slider.value = pos;
  slider.setAttribute("aria-label", "Observation");
  slider.oninput = () => {
    pos = +slider.value;
    frameSelection.clear();
    fileSelection.clear();
    content();
    status();
  };
  slider.onchange = () => move(+slider.value);
  el(nav, "span", "", "counter").id = "counter";
  if (data.mode === "record") {
    button(
      nav,
      firstDifference < 0 ? "No recorded difference" : "First difference · " + (firstDifference + 1),
      () => move(firstDifference),
      "",
      firstDifference < 0,
    );
  }
  status();
}

function status() {
  const row = rows[pos];
  $("counter").textContent = pos + 1 + " / " + rows.length;
  const buttons = $("controls").querySelectorAll("button");
  buttons[0].disabled = !pos;
  buttons[1].disabled = pos === rows.length - 1;
  $("status").textContent =
    data.mode === "source"
      ? row.source.point
      : !row.base || !row.head || row.base.point !== row.head.point
        ? "Different paths at this position. Compare the events before comparing values."
        : row.base.point +
          (different(row.base, row.head)
            ? " · Recorded values or frames differ"
            : " · Matching observations");
}

function sourceText(div, source, highlight) {
  const lineCode = el(div, "span");
  if (
    highlight &&
    source.includes(highlight) &&
    source.indexOf(highlight) === source.lastIndexOf(highlight)
  ) {
    const [before, after] = source.split(highlight);
    lineCode.append(before);
    el(lineCode, "mark", highlight);
    lineCode.append(after);
    return;
  }
  for (const token of source.split(
    /("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\b\d+\b|\b[A-Za-z_]\w*(?=\s*\())/g,
  )) {
    if (/^["']/.test(token)) el(lineCode, "i", token, "val");
    else if (/^\d+$/.test(token)) el(lineCode, "i", token, "hot");
    else if (/^[A-Za-z_]\w*$/.test(token)) el(lineCode, "i", token, "call");
    else lineCode.append(token);
  }
}

function code(parent, side, sites, frame) {
  const { head, body } = panel(parent, "Source", "code");
  const site = fileSelection.get(side) ?? frame.site ?? 0;
  select(
    head,
    "Source range",
    sites.map((s, i) => [i, s.file + ":" + s.first]),
    site,
    (s) => {
      fileSelection.set(side, +s);
      draw();
    },
  );
  if (frame.site == null) el(head, "small", "Frame outside selected ranges");
  let active;
  sites[site].lines.forEach((source, i) => {
    const line = i + sites[site].first;
    const here = site === frame.site && frame.line === line;
    const stop = stops.findIndex((s) => s.site === site && s.line === line);
    const div = el(body, "div", undefined, "line" + (here ? " here" : "") + (stop >= 0 ? " break" : ""));
    if (here) active = div;
    const hit = (r) => r[side]?.frames.some((f) => f.site === site && f.line === line);
    const jump = live ? -1 : rows.findIndex((r, j) => j > pos && hit(r));
    const dest = live || jump >= 0 ? jump : rows.findIndex(hit);
    const b = button(
      div,
      line,
      () => {
        if (live) {
          if (stop >= 0) stops.splice(stop, 1);
          else if (stops.length < 24) stops.push({ site, line });
          draw();
        } else {
          const j = rows[dest][side].frames.findIndex((f) => f.site === site && f.line === line);
          move(dest);
          frameSelection.set(side, j);
          draw();
        }
      },
      "",
      !live && dest < 0,
    );
    b.title = live ? "Toggle breakpoint for the next resume" : "Jump to recorded frame";
    if (live) b.setAttribute("aria-pressed", stop >= 0);
    sourceText(div, source);
  });
  if (active)
    requestAnimationFrame(() => {
      body.scrollTop +=
        active.getBoundingClientRect().top - body.getBoundingClientRect().top - body.clientHeight * 0.42;
    });
}

function stack(parent, side, state, selected) {
  const { body } = panel(parent, "Call stack", "values");
  state.frames.forEach((frame, i) => {
    button(
      body,
      "#" + i + "  " + frame.name + "   ·   " + frame.line,
      () => {
        fileSelection.delete(side);
        if (live)
          task(async () => {
            if (i && !frame.loaded) {
              frame.vars = (await request("frame", { index: i })).vars;
              frame.loaded = true;
            }
            focus = i;
          });
        else {
          frameSelection.set(side, i);
          draw();
        }
      },
      "frame" + (i === selected ? " active" : ""),
    );
  });
}

function variables(body, side, vars, diff, prefix = "", depth = 0) {
  for (const v of vars) {
    const path = prefix + v.name;
    const id = side + ":" + path;
    const canOpen = v.children?.length || v.ref;
    const open = expanded.has(id);
    const btn = button(
      body,
      "",
      () => {
        if (v.bytes || v.memory) byteSelection.set(side, path);
        if (canOpen && !open && v.ref && !v.children) {
          task(async () => {
            v.children = (await request("expand", { key: v.ref })).vars;
            expanded.add(id);
          });
        } else {
          if (canOpen) open ? expanded.delete(id) : expanded.add(id);
          draw();
        }
      },
      "node",
    );
    if (canOpen) btn.setAttribute("aria-expanded", open);
    el(btn, "span", "  ".repeat(depth) + (canOpen ? (open ? "▾ " : "▸ ") : "  "), "dim");
    el(btn, "span", v.name, "key");
    el(btn, "span", " = ", "dim");
    el(btn, "span", display(v), diff(path, v) ? "delta" : "val");
    el(btn, "span", "  " + (v.type || "") + (v.address ? "  " + v.address : ""), "dim");
    if (open && v.children && depth < 10) variables(body, side, v.children, diff, path + ".", depth + 1);
  }
}

function bytes(body, v, other, view, all, compact = false) {
  function marker(path) {
    const value = all.get(path)?.value;
    if (typeof value === "number" && Number.isSafeInteger(value)) return value;
    if (live && /^-?[0-9]+$/.test(value)) return Number(value);
  }
  const cursor = marker(view.cursor),
    limit = marker(view.limit);
  const markers = el(body, "div", undefined, "markers");
  for (const [key, index] of [
    [view.cursor, cursor],
    [view.limit, limit],
  ]) {
    if (key && !compact)
      el(
        markers,
        "span",
        key + " = " + (index ?? "unavailable"),
        index !== undefined &&
          (index < 0 || index > v.bytes.length || (key === view.cursor && index === v.bytes.length))
          ? "hot"
          : "dim",
      );
  }
  const hex = (n) => n.toString(16).padStart(2, "0").toUpperCase();
  const label = el(
    body,
    "div",
    (v.address ? v.address + " · " : "") + v.bytes.length + " bytes",
    "pad dim",
  );
  if (compact) label.hidden = true;
  const first =
    compact && cursor >= 0 && cursor <= v.bytes.length
      ? Math.max(0, Math.floor(Math.min(cursor, v.bytes.length - 1) / 8) * 8)
      : 0;
  const end = compact ? Math.min(first + 8, v.bytes.length) : v.bytes.length;
  for (let i = first; i < end; i += 8) {
    const row = el(body, "div", undefined, "bytes");
    el(row, "span", "+" + hex(i), "offset");
    const chunk = v.bytes.slice(i, i + 8);
    chunk.forEach((n, j) => {
      const index = i + j;
      const b = button(
        row,
        hex(n),
        () => {
          for (const prev of body.querySelectorAll(".selected")) prev.classList.remove("selected");
          b.classList.add("selected");
          label.hidden = false;
          label.textContent =
            (v.address ? v.address + " " : "") +
            "+" +
            index +
            " · 0x" +
            hex(n) +
            " · " +
            n +
            " · " +
            n.toString(2).padStart(8, "0");
        },
        other?.bytes && other.bytes[index] !== n ? "changed" : "",
      );
      if (cursor === index) b.classList.add("cursor");
      if (limit === index) b.classList.add("boundary");
      b.title =
        "Byte " +
        index +
        (cursor === index ? " · " + view.cursor : "") +
        (limit === index ? " · " + view.limit : "");
    });
    el(
      row,
      "span",
      "  " + chunk.map((n) => (n >= 32 && n < 127 ? String.fromCharCode(n) : "·")).join(""),
      "val",
    );
  }
}

function views(parent, side, vars, other, diff) {
  const all = flat(vars);
  const panels = [...(data.views || [])];
  const regions = [...all].filter(([, v]) => v.bytes || v.memory).map(([k]) => k);
  const uncovered = regions.filter(
    (key) => !panels.some((p) => p.kind === "bytes" && p.paths.includes(key)),
  );
  if (uncovered.length) panels.push({ title: "Memory", kind: "bytes", paths: uncovered });
  for (const view of panels) {
    const { head, body } = panel(parent, view.title, "values");
    const keys = view.paths.filter((k) => all.has(k));
    if (!keys.length) {
      el(body, "div", "Not captured in this frame. Expand a parent to inspect its fields.", "pad dim");
      continue;
    }
    if (view.kind === "bytes") {
      const path = keys.includes(byteSelection.get(side)) ? byteSelection.get(side) : keys[0];
      select(
        head,
        view.title,
        keys.map((k) => [k, k]),
        path,
        (k) => {
          byteSelection.set(side, k);
          draw();
        },
      );
      const v = all.get(path);
      if (v.bytes) bytes(body, v, other?.get(path), view, all);
      if (v.memory) {
        const form = el(body, "div", undefined, "pad row");
        const count = el(form, "input");
        count.type = "number";
        count.required = true;
        count.min = 1;
        count.max = 256;
        count.value = 1;
        count.setAttribute("aria-label", "Bytes to read");
        button(form, "Read bytes", () =>
          task(async () => {
            if (count.reportValidity())
              Object.assign(v, await request("memory", { key: v.memory, count: +count.value }));
          }),
        );
      } else if (!v.bytes) el(body, "div", "No bytes captured", "pad dim");
    } else if (view.kind === "table") {
      const table = el(body, "table");
      const cols = keys.map((k) => all.get(k).children || []);
      const header = el(table, "tr");
      for (const k of keys) el(header, "th", k);
      const names = new Set(cols.flat().map((v) => v.name));
      for (const name of names) {
        const row = el(table, "tr");
        for (const col of cols) {
          const value = col.find((v) => v.name === name);
          el(row, "td", value ? name + " = " + display(value) : "—");
        }
      }
      if (!names.size) el(body, "div", "No child fields loaded", "pad dim");
    } else {
      for (const key of view.paths) {
        const v = all.get(key);
        el(body, "div", key + " = " + (v ? display(v) : "—"), "pad" + (v && diff(key, v) ? " hot" : ""));
      }
    }
  }
}

function content() {
  const main = $("workspace");
  main.replaceChildren();
  main.classList.toggle("single", data.mode !== "record");
  for (const side of live ? [data.side] : Object.keys(data.runs)) {
    const state = live ? data.state : rows[pos][side];
    const column = el(main, "article");
    const heading = el(
      column,
      "h2",
      side === "base" ? "Merge base" : side === "head" ? "Head" : "Source",
    );
    el(heading, "small", data.revisions[side].slice(0, 12));
    if (!state) {
      el(column, "div", "No observation at this position.", "pad");
      continue;
    }
    el(heading, "span", state.point);
    const i = live ? focus : frameSelection.get(side) || 0;
    const f = state.frames[i];
    const other = live
      ? previous
      : data.mode === "record"
        ? rows[pos][side === "base" ? "head" : "base"]
        : rows[pos - 1]?.source;
    const compare = other?.frames[i];
    const values =
      compare?.name === f.name && (data.mode !== "record" || other.point === state.point)
        ? flat(compare.vars)
        : null;
    const diff = (key, v) => values && !same(comparable(v), comparable(values.get(key)));
    const grid = el(column, "div", undefined, "body");
    const left = el(grid, "div", undefined, "pane"),
      right = el(grid, "div", undefined, "pane");
    code(left, side, live ? data.sites : data.runs[side].sites, f);
    stack(left, side, state, i);
    const locals = panel(right, "Variables", "vars");
    if (!f.vars.length) el(locals.body, "div", "No variables observed", "pad dim");
    variables(locals.body, side, f.vars, diff);
    views(right, side, f.vars, values, diff);
  }
}

let guided = false,
  lesson = 0;
const guide = () => data.guide || [];

function chooseLesson(index) {
  lesson = index;
  const anchor = guide()[lesson];
  if (!live) {
    if (selectedCase !== anchor.case) setCase(anchor.case);
    pos = anchor.index;
    frameSelection.clear();
  }
  fileSelection.clear();
}

// Keep the current lesson on ties, including two questions about the same observation.
function nearestLesson() {
  const distance = (s) => (s.case === selectedCase ? Math.abs(s.index - pos) : Infinity);
  let best = lesson;
  guide().forEach((stop, i) => {
    if (distance(stop) < distance(guide()[best])) best = i;
  });
  return best;
}

function switchMode(enable) {
  if (enable && !live) chooseLesson(nearestLesson());
  guided = enable;
  draw();
}

function modeSwitch() {
  const box = $("switch");
  box.hidden = !guide().length;
  box.replaceChildren();
  if (!box.hidden) {
    for (const [label, enabled] of [
      ["Guided", true],
      ["Free", false],
    ]) {
      const b = button(box, label, () => switchMode(enabled));
      if (enabled && !live && !guide().some((s) => s.case === selectedCase)) {
        b.disabled = true;
        b.title = "No guided steps for this case";
      }
      b.setAttribute("aria-pressed", guided === enabled);
    }
  }
  document.body.classList.toggle("guided", guided);
  $("hint").hidden = guided || !data.hint;
  $("status").hidden = guided;
  $("help").hidden = guided;
}

function guideNavigation(stop) {
  const nav = $("controls");
  nav.replaceChildren();
  const top = el(nav, "div", undefined, "row guide-progress");
  if (stop && !live) {
    const dots = el(top, "div", undefined, "dots");
    dots.setAttribute("aria-hidden", "true");
    for (let j = 0; j < guide().length; j++) el(dots, "i", undefined, j <= lesson ? "done" : "");
    el(top, "span", "Step " + (lesson + 1) + " of " + guide().length);
    if (data.cases.length > 1) el(top, "span", "Case · " + selectedCase, "dim");
  } else
    el(top, "span", "Paused · " + data.state.frames[0].name + " · line " + data.state.frames[0].line);
  const title = el(nav, "h2", stop?.question ?? "Paused outside a guided location");
  title.setAttribute("aria-live", "polite");
  el(
    nav,
    "p",
    stop?.look ?? "Inspect this stop in Free mode or resume to the next breakpoint.",
    "guide-look",
  );
  const bar = el(nav, "div", undefined, "row guide-actions");
  const answer = el(nav, "div", undefined, "guide-answer");
  answer.hidden = true;
  answer.id = "coach-note";
  answer.setAttribute("role", "status");
  for (const [label, note] of [
    ["Hint", stop?.hint],
    ["Explain", stop?.explain],
  ]) {
    if (!note) continue;
    const b = button(bar, label, () => {
      const open = b.getAttribute("aria-expanded") !== "true";
      for (const item of bar.querySelectorAll("[aria-expanded]"))
        item.setAttribute("aria-expanded", false);
      b.setAttribute("aria-expanded", open);
      answer.hidden = !open;
      answer.textContent = open ? note : "";
    });
    b.setAttribute("aria-controls", answer.id);
    b.setAttribute("aria-expanded", false);
  }
  el(bar, "span", undefined, "spacer");
  if (live) {
    button(bar, "Stop", () => step("stop"), "stop");
    button(bar, "Step over", () => step("next"));
    button(bar, "Resume →", () => step("continue"), "primary");
  } else {
    button(bar, "← Back", () => advance(-1), "", lesson === 0);
    if (lesson + 1 < guide().length) button(bar, "Next →", () => advance(1), "primary");
    else button(bar, "Explore freely", () => switchMode(false), "primary");
  }
}

function advance(by) {
  if (lesson + by >= 0 && lesson + by < guide().length) {
    chooseLesson(lesson + by);
    draw();
  }
}

function guidedContent() {
  const main = $("workspace");
  main.replaceChildren();
  // A live stop follows the program, including branches or repeated visits.
  const current = live ? data.state.frames[0] : null;
  const stop = live
    ? guide().find((s) => s.site === current.site && s.line === current.line)
    : guide()[lesson];
  guideNavigation(stop);
  const sides = live ? [data.side] : stop.side ? [stop.side] : Object.keys(data.runs);
  main.classList.toggle("single", sides.length === 1);
  for (const side of sides) {
    const frame = live ? current : rows[pos][side].frames[0];
    const site = (live ? data.sites : data.runs[side].sites)[frame.site];
    const article = el(main, "article");
    const header = el(
      article,
      "h2",
      side === "base" ? "Merge base" : side === "head" ? "Head" : "Source",
    );
    if (!live) el(header, "span", stop.point, "dim");
    const line = stop?.focus ?? frame.line;
    if (site) {
      el(header, "small", site.file + ":" + line);
      const body = el(article, "div", undefined, "code");
      const offset = line - site.first;
      const start = Math.max(0, Math.min(offset - 2, site.lines.length - 5));
      for (let i = start; i < Math.min(site.lines.length, start + 5); i++) {
        const div = el(body, "div", undefined, "line" + (i === offset ? " here" : ""));
        const n = el(div, "button", site.first + i);
        n.disabled = true;
        sourceText(div, site.lines[i], i === offset ? stop?.highlight : null);
      }
    } else el(article, "div", "Source outside selected ranges", "pad dim");
    if (!stop) continue;
    const all = flat(frame.vars);
    const other =
      sides.length === 2 ? flat(rows[pos][side === "base" ? "head" : "base"].frames[0].vars) : null;
    const facts = el(article, "div", undefined, "facts");
    for (const path of stop.paths) {
      const v = all.get(path);
      const item = el(facts, "span");
      el(item, "span", path + " = ", "key");
      const peer = other?.get(path);
      const changed =
        peer && (v?.bytes ? v.bytes.length !== peer.bytes?.length : v?.value !== peer.value);
      const value = v?.bytes ? v.bytes.length + " bytes" : v ? display(v) : "unavailable";
      const field = el(
        item,
        "span",
        value.length > 80 ? value.slice(0, 77) + "…" : value,
        changed ? "delta" : "val",
      );
      if (value.length > 80) field.title = value;
      if (v?.bytes) {
        const view = (data.views || []).find((p) => p.kind === "bytes" && p.paths.includes(path)) || {};
        bytes(el(article, "div", undefined, "values"), v, other?.get(path), view, all, true);
      }
    }
    facts.hidden = !stop.paths.length;
  }
}

function draw() {
  modeSwitch();
  if (guided) return guidedContent();
  controls();
  content();
}

function start() {
  $("title").textContent = data.title;
  $("mode").textContent = {
    source: "Source simulation",
    record: "Recorded VM comparison",
    live: "Live VM · DAP",
  }[data.mode];
  $("help").textContent = live
    ? "Toggle a breakpoint by line · F5 resume · F10 step · F11 in · Shift+F11 out · 3 min idle timeout"
    : "← → Browse observations · Click a line number to jump · Click a variable to expand";
  if (data.hint) {
    $("hint").hidden = false;
    el($("hint"), "div", data.hint, "pad");
  }
  const { mode, revisions, image, baseTip, probe } = data;
  el($("details"), "div", JSON.stringify({ mode, revisions, baseTip, image, probe }, null, 2), "pad");
  stops = data.breakpoints || [];
  setCase(data.cases[0]);
  guided = guide().length > 0;
  if (guided && !live) chooseLesson(0);
  draw();
}

document.addEventListener("keydown", (e) => {
  if (busy || ended || e.altKey || e.ctrlKey || e.metaKey || /SELECT|INPUT/.test(e.target.tagName))
    return;
  if (live) {
    const cmd = { F5: "continue", F10: "next", F11: e.shiftKey ? "stepOut" : "stepIn" }[e.key];
    if (cmd) {
      e.preventDefault();
      step(cmd);
    }
  } else if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
    e.preventDefault();
    const by = e.key === "ArrowLeft" ? -1 : 1;
    if (guided) advance(by);
    else move(pos + by);
  }
});
if (live) {
  task(async () => {
    data = await request("open");
    start();
  });
} else start();
