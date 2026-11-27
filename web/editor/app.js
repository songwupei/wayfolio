const $ = (id) => document.getElementById(id);

let S = null;
let busy = false;
const queue = new Map();
let fontsLoaded = false;
const undoStack = [];
const redoStack = [];
const HISTORY_LIMIT = 50;
let labelMode = false;
let selectedLabelId = null;

const pk = () => (S?.paper || "a3").toLowerCase();
const layoutPath = (...parts) => `/layout/papers/${pk()}/${parts.join("/")}`;
const round1 = (v) => Math.round(v * 10) / 10;
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

function setStatus(text, error = false) {
  const el = $("status");
  el.textContent = text;
  el.classList.toggle("error", error);
}

async function fetchJSON(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch (_) { /* ignore */ }
    throw new Error(detail);
  }
  return res.json();
}

function renderOptions() {
  if (!S?.options) return;
  const place = $("placeSelect");
  const current = S.place;
  place.innerHTML = "";
  for (const item of S.options.places || []) {
    const opt = document.createElement("option");
    opt.value = item.id;
    opt.textContent = item.name || item.id;
    place.append(opt);
  }
  place.value = current;
  $("paperSelect").value = S.paper;
}

async function switchSession() {
  const place = $("placeSelect").value;
  const paper = $("paperSelect").value;
  if (place === S.place && paper === S.paper) return;
  let force = false;
  if (Object.keys(S.pending || {}).length) {
    if (!window.confirm("当前有未保存改动，切换会丢弃预览改动，确定继续？")) return;
    force = true;
  }
  setStatus("切换会话（重建 IR / 预览，约 10–30s）…");
  try {
    const data = await fetchJSON("/api/switch", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ place, paper, force }),
    });
    S.place = data.place;
    S.paper = data.paper;
    S.options = data.options;
    applyPayload(data);
    clearHistory();
    renderOptions();
    setStatus(`已切换 ${data.place} / ${data.paper.toUpperCase()}`);
  } catch (err) {
    setStatus(`切换失败：${err.message}`, true);
  }
}

function snapshotDocs() {
  return structuredClone(S.docs);
}

function updateHistoryButtons() {
  $("undo").disabled = undoStack.length === 0;
  $("redo").disabled = redoStack.length === 0;
}

function clearHistory() {
  undoStack.length = 0;
  redoStack.length = 0;
  updateHistoryButtons();
}

function pushUndo(before) {
  undoStack.push(before);
  if (undoStack.length > HISTORY_LIMIT) undoStack.shift();
  redoStack.length = 0;
  updateHistoryButtons();
}

function applyPayload(data) {
  S.rev = data.rev;
  S.docs = data.docs;
  S.pending = data.pending || {};
  S.boxes = data.boxes;
  S.palette = data.palette || S.palette || {};
  if (data.options) S.options = data.options;
  if (data.labels) S.labels = data.labels;
  if (data.roads) S.roads = data.roads;
  if (data.transit) S.transit = data.transit;
  if (data.label_geometry) S.label_geometry = data.label_geometry;
  if (data.legend_hidden) S.legend_hidden = data.legend_hidden;
  if (data.legend_conflicts) S.legend_conflicts = data.legend_conflicts;
  $("pageImg").src = data.png;
  $("meta").textContent = `${S.place} · ${S.paper.toUpperCase()} · rev ${S.rev}`;
  syncInputs();
  renderThemeOptions();
  renderPalette();
  renderLegend();
  renderLayerEditor();
  renderBoxes();
  setPanelTab(panelTab);
  updateHistoryButtons();
}

async function load() {
  try {
    S = await fetchJSON("/api/state");
    S.palette = S.palette || {};
    S.selected = S.selected || null;
    S.labels = S.labels || [];
    S.roads = S.roads || [];
    S.transit = S.transit || [];
    S.label_geometry = S.label_geometry || null;
    S.legend_hidden = S.legend_hidden || [];
    S.legend_conflicts = S.legend_conflicts || [];
    renderOptions();
    renderThemeOptions();
    renderLabelOptions();
    renderLayerEditor();
    renderRoadOptions();
    renderTransitOptions();
    $("meta").textContent = `${S.place} · ${S.paper.toUpperCase()} · rev ${S.rev}`;
    $("pageImg").src = `${S.png}&t=${Date.now()}`;
    if (!fontsLoaded) loadFonts();
    clearHistory();
    syncInputs();
    renderPalette();
    renderLegend();
    renderBoxes();
    setPanelTab("layout");
    setStatus(`就绪 · 待保存 ${Object.keys(S.pending || {}).length}`);
  } catch (err) {
    setStatus(`加载失败：${err.message}`, true);
  }
}

async function loadFonts() {
  try {
    const data = await fetchJSON("/api/fonts");
    const select = $("titleFont");
    const current = S?.docs?.layout?.fonts?.title;
    const currentFamily = Array.isArray(current) ? current[0] : current;
    const families = data.families || [];
    select.innerHTML = "";
    if (currentFamily && !families.includes(currentFamily)) families.unshift(currentFamily);
    for (const family of families) {
      const opt = document.createElement("option");
      opt.value = family;
      opt.textContent = family;
      select.append(opt);
    }
    if (currentFamily) select.value = currentFamily;
    fontsLoaded = true;
  } catch (_) { /* 字体列表失败不影响编辑 */ }
}

function paperDoc() {
  return S?.docs?.layout?.papers?.[pk()] || {};
}

function syncInputs() {
  if (!S) return;
  const doc = paperDoc();
  const card = doc.card || {};
  const box = S.boxes?.boxes?.card;
  const active = document.activeElement;

  const set = (id, value) => {
    const el = $(id);
    if (!el || el === active) return;
    if (value === undefined || value === null) return;
    el.value = value;
  };

  set("cardX", card.x_mm);
  set("cardY", card.y_mm);
  set("cardW", card.width_mm);
  set("cardH", card.height_mm === "auto" || card.height_mm == null ? "" : card.height_mm);
  if (document.activeElement !== $("cardValign")) $("cardValign").value = card.valign || "top";
  if (document.activeElement !== $("cardFit")) $("cardFit").value = card.fit || "reflow";
  set("cardOpacity", card.opacity);
  set("gapTitle", card.gap?.title_rule_pt);
  set("gapCoords", card.gap?.rule_coords_pt);
  set("gapBottom", card.gap?.coords_bottom_pt);
  set("cardLineSpacing", card.line_spacing ?? 1.0);
  set("padTop", card.padding_mm?.top);
  set("padRight", card.padding_mm?.right);
  set("padBottom", card.padding_mm?.bottom);
  set("padLeft", card.padding_mm?.left);

  const legend = doc.legend || {};
  set("legendX", legend.x_mm);
  set("legendY", legend.y_mm);
  set("legendW", legend.width_mm === "auto" || legend.width_mm == null ? "" : legend.width_mm);
  set("legendH", legend.height_mm === "auto" || legend.height_mm == null ? "" : legend.height_mm);
  set("catCols", typeof legend.columns?.categories === "number" ? legend.columns.categories : "");
  set("transitCols", typeof legend.columns?.transit === "number" ? legend.columns.transit : "");
  if (document.activeElement !== $("legendFit")) $("legendFit").value = legend.fit || "reflow";
  set("legendLineSpacing", legend.line_spacing ?? 1.0);
  set("legendTitleGap", legend.title_gap_mm ?? 2.5);
  set("legendGroupGap", legend.group_gap_mm ?? 3.0);

  const footer = doc.footer || {};
  const attribution = doc.attribution || {};
  set("footerX", footer.x_mm);
  set("footerY", footer.y_mm);
  set("attrX", attribution.x_mm);
  set("attrY", attribution.y_mm);
  if (document.activeElement !== $("footerShow")) {
    $("footerShow").checked = !!S.docs.footer?.show;
  }
  if ($("iconStyle") && document.activeElement !== $("iconStyle")) {
    const active = S?.docs?.theme?.active;
    const value = S?.icon_style || S?.docs?.theme?.profiles?.[active]?.icon_style || "auto";
    $("iconStyle").value = value;
  }

  set("titleText", S.docs.card?.title?.text);
  set("coordsText", S.docs.card?.coordinates?.text);
  set("subtitleText", S.docs.card?.subtitle?.text);
  set("brandText", S.docs.card?.brand?.text);
  set("notesText", S.docs.card?.notes?.text);
  set("footerLines", (S.docs.footer?.lines || []).join("\n"));
  set("titleSize", doc.title?.size_pt);
  for (const [id, key] of [["subtitleShow", "subtitle"], ["brandShow", "brand"], ["notesShow", "notes"]]) {
    const el = $(id);
    if (el && el !== document.activeElement) el.checked = !!S.docs.card?.[key]?.show;
  }
  $("opacityOut").textContent = Number(card.opacity ?? 0).toFixed(2);
  $("cardHeight").textContent = box
    ? `实测高度 ${box.h.toFixed(1)} mm（内容驱动，不可拖）`
    : "当前纸型未显示标题卡（display.card=false）";
}

const PALETTE_LABELS = {
  paper: "纸", ink: "墨", green: "主色", accent: "强调", muted: "次灰",
  water: "水", land: "陆地", forest: "林", grass: "草", building: "建筑",
  road_major: "主路", road_minor: "次路", road_path: "园路", halo: "描边",
};

function renderThemeOptions() {
  const select = $("themeSelect");
  if (!select || !S?.options) return;
  const themes = S.options.themes || [];
  select.innerHTML = "";
  for (const theme of themes) {
    const opt = document.createElement("option");
    opt.value = theme.id;
    opt.textContent = theme.name || theme.id;
    select.append(opt);
  }
  const active = S.options.theme || S.docs?.theme?.theme;
  if (active) select.value = active;
  const current = themes.find((x) => x.id === select.value);
  $("themeDesc").textContent = current?.description || "";
}

async function switchTheme() {
  const theme = $("themeSelect").value;
  if (!theme || theme === (S.options?.theme || S.docs?.theme?.theme)) return;
  if (!confirm("切换主题会保存当前主题配置，并恢复目标主题上次调整版本，确定？")) {
    renderThemeOptions();
    return;
  }
  setStatus("切换主题，重建底图（约 10–30s）…");
  try {
    const data = await fetchJSON("/api/theme", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ theme }),
    });
    applyPayload(data);
    setStatus(`主题已切换 · ${data.total_ms ?? ""} ms`);
  } catch (err) {
    setStatus(`切换主题失败：${err.message}`, true);
    renderThemeOptions();
  }
}

function renderPalette() {
  const grid = $("paletteGrid");
  if (!grid) return;
  const palette = S?.palette || {};
  const keys = Object.keys(palette);
  if (!keys.length) {
    grid.innerHTML = '<p class="muted">当前主题没有 palette。</p>';
    return;
  }
  grid.innerHTML = "";
  for (const key of keys) {
    const label = document.createElement("label");
    label.textContent = PALETTE_LABELS[key] || key;
    const input = document.createElement("input");
    input.type = "color";
    input.value = palette[key];
    input.dataset.key = key;
    label.prepend(input);
    grid.append(label);
  }
}

function applyTheme() {
  const grid = $("paletteGrid");
  if (!grid) return;
  const patches = [];
  grid.querySelectorAll("input[type=color]").forEach((input) => {
    const key = input.dataset.key;
    const before = (S.palette?.[key] || "").toLowerCase();
    if (input.value.toLowerCase() !== before) {
      const active = S.docs?.theme?.active;
      patches.push({
        path: active ? `/theme/profiles/${active}/palette/${key}` : `/theme/palette/${key}`,
        value: input.value.toUpperCase(),
      });
    }
  });
  if (!patches.length) {
    setStatus("配色没有变化");
    return;
  }
  setStatus("重建底图…");
  preview(patches);
}

function legendCheck(label, path, checked, small = false) {
  const el = document.createElement("label");
  el.className = "check";
  if (small) el.style.marginLeft = "10px";
  const input = document.createElement("input");
  input.type = "checkbox";
  input.checked = !!checked;
  input.dataset.path = path;
  el.append(input, document.createTextNode(label));
  return el;
}

function legendText(label, path, value) {
  const wrap = document.createElement("label");
  wrap.textContent = label;
  const input = document.createElement("input");
  input.type = "text";
  input.value = value || "";
  input.dataset.path = path;
  input.dataset.text = "1";
  wrap.append(input);
  return wrap;
}

function legendGroup(title, checks) {
  const group = document.createElement("div");
  group.className = "group";
  const head = document.createElement("div");
  head.className = "group-title";
  head.textContent = title;
  group.append(head);
  for (const item of checks) group.append(item);
  return group;
}

function activeThemeId() {
  return S?.docs?.theme?.active || S?.options?.theme || "";
}

function currentPaper() {
  return (S?.paper || "a3").toLowerCase();
}

function profileDisplayPath(key) {
  return `/theme/profiles/${activeThemeId()}/display/${currentPaper()}/${key}`;
}

function effectiveDisplay() {
  const paper = currentPaper();
  const base = S?.docs?.display?.display?.[paper] || {};
  const active = activeThemeId();
  const prof = S?.docs?.theme?.profiles?.[active]?.display?.[paper] || {};
  return { ...base, ...prof };
}

function layerCheck(label, key, kind, checked, id = "", small = false) {
  const el = document.createElement("label");
  el.className = "check";
  if (small) el.style.marginLeft = "10px";
  const input = document.createElement("input");
  input.type = "checkbox";
  input.checked = !!checked;
  input.dataset.layerKey = key;
  input.dataset.layerKind = kind;
  if (id) input.dataset.layerId = id;
  el.append(input, document.createTextNode(label));
  return el;
}

function layerGroup(title, checks) {
  const group = document.createElement("div");
  group.className = "group";
  const head = document.createElement("div");
  head.className = "group-title";
  head.textContent = title;
  group.append(head);
  for (const item of checks) group.append(item);
  return group;
}

function renderLayerEditor() {
  const root = $("layerEditor");
  if (!root || !S) return;
  $("layerTheme").textContent = activeThemeId() ? `· ${activeThemeId()}` : "";
  const d = effectiveDisplay();
  const options = S.layer_options || {};
  const cats = options.categories || [];
  const levels = options.levels || [1, 2, 3];
  const lines = options.transit_lines || [];
  const poiOn = d.amap_pois !== false;
  const catList = d.amap_poi_categories ?? cats.map((c) => c.id);
  const levelList = d.amap_poi_levels ?? [1, 2, 3];
  const transitOn = d.transit !== false;
  const lineList = d.transit_lines ?? lines.map((l) => l.id);
  root.innerHTML = "";
  root.append(layerGroup("POI 点", [
    layerCheck("显示 POI", "amap_pois", "bool", poiOn),
    ...cats.map((c) => layerCheck(c.label, "amap_poi_categories", "category", poiOn && catList.includes(c.id), c.id, true)),
    layerCheck("一级 POI", "amap_poi_levels", "level", levelList.includes(1), "1", true),
    layerCheck("二级 / 三级 POI", "amap_poi_levels", "level", levelList.some((x) => x === 2 || x === 3), "2", true),
  ]));
  root.append(layerGroup("地图文字", [
    layerCheck("水系 / 区域名", "amap_labels", "bool", d.amap_labels !== false),
  ]));
  root.append(layerGroup("轨道交通", [
    layerCheck("显示地铁", "transit", "bool", transitOn),
    ...lines.map((l) => layerCheck(l.label || l.id, "transit_lines", "line", transitOn && lineList.includes(l.id), l.id, true)),
    layerCheck("地铁站点", "transit_stations", "stations", d.transit_stations !== false, "", true),
  ]));
  root.append(layerGroup("版式覆盖", [
    layerCheck("网格格线", "grid", "bool", !!d.grid),
    layerCheck("公园边界", "boundary", "bool", !!d.boundary),
    layerCheck("路线", "trip", "bool", !!d.trip),
  ]));
  root.append(layerGroup("其他", [
    layerCheck("P 编号 POI", "pois", "bool", !!d.pois),
  ]));
}

function syncLayerHidden(keys, enabled) {
  const hidden = new Set(S.legend_hidden || []);
  for (const key of keys) {
    if (enabled) hidden.delete(key); else hidden.add(key);
  }
  S.legend_hidden = [...hidden];
  return [...hidden];
}

function applyLayerChange(input) {
  const d = effectiveDisplay();
  const kind = input.dataset.layerKind;
  const key = input.dataset.layerKey;
  const id = input.dataset.layerId || "";
  const checked = input.checked;
  const options = S.layer_options || {};
  const cats = (options.categories || []).map((c) => c.id);
  const lines = (options.transit_lines || []).map((l) => l.id);
  const patches = [];
  let hidden = S.legend_hidden || [];

  if (kind === "category") {
    const list = d.amap_poi_categories ?? [...cats];
    const next = checked ? [...new Set([...list, id])] : list.filter((x) => x !== id);
    patches.push({ path: profileDisplayPath("amap_poi_categories"), value: next });
    hidden = syncLayerHidden([`poi.category.${id}`], checked);
  } else if (kind === "level") {
    const list = d.amap_poi_levels ?? [1, 2, 3];
    const levels = id === "1" ? [1] : [2, 3];
    let next = [...list];
    for (const level of levels) {
      if (checked && !next.includes(level)) next.push(level);
      if (!checked) next = next.filter((x) => x !== level);
    }
    next.sort();
    patches.push({ path: profileDisplayPath("amap_poi_levels"), value: next });
    hidden = syncLayerHidden(id === "1" ? ["poi.level.1"] : ["poi.level.2-3"], checked);
  } else if (kind === "line") {
    const list = d.transit_lines ?? [...lines];
    const next = checked ? [...new Set([...list, id])] : list.filter((x) => x !== id);
    patches.push({ path: profileDisplayPath("transit_lines"), value: next });
    hidden = syncLayerHidden([`transit.line.${id}`], checked);
  } else if (kind === "stations") {
    patches.push({ path: profileDisplayPath("transit_stations"), value: checked });
    hidden = syncLayerHidden(["transit.stations"], checked);
  } else if (kind === "bool") {
    patches.push({ path: profileDisplayPath(key), value: checked });
    if (key === "amap_pois") hidden = syncLayerHidden([
      ...cats.map((c) => `poi.category.${c}`), "poi.level.1", "poi.level.2-3",
    ], checked);
    else if (key === "transit") hidden = syncLayerHidden([
      "transit.stations", ...lines.map((l) => `transit.line.${l}`),
    ], checked);
    else if (key === "grid" || key === "boundary") hidden = syncLayerHidden([key], checked);
  }
  patches.push({
    path: `/theme/profiles/${activeThemeId()}/legend_hidden`,
    value: hidden,
  });
  preview(patches);
}

function legendPathLayerKey(path) {
  const lg = S?.docs?.legend || {};
  if (path === "/legend/grid/show") return "grid";
  if (path === "/legend/boundary/show") return "boundary";
  let m = path.match(/^\/legend\/categories\/items\/(\d+)\/show$/);
  if (m) {
    const item = (lg.categories?.items || [])[Number(m[1])] || {};
    if (item.layer) return item.layer;
    if (item.category) return `poi.category.${item.category}`;
    const stem = (item.icon || "").split("/").pop()?.replace(".png", "");
    return stem === "metro" ? "transit.stations" : (stem ? `poi.category.${stem}` : null);
  }
  m = path.match(/^\/legend\/transit\/items\/(\d+)\/show$/);
  if (m) {
    const item = (lg.transit?.items || [])[Number(m[1])] || {};
    if (item.layer) return item.layer;
    if (item.line) return `transit.line.${item.line}`;
    const n = String(item.label || "").match(/(\d+)\s*号线/);
    return n ? `transit.line.M${n[1]}` : null;
  }
  m = path.match(/^\/legend\/levels\/items\/(\d+)\/show$/);
  if (m) {
    const item = (lg.levels?.items || [])[Number(m[1])] || {};
    if (item.layer) return item.layer;
    return Number(m[1]) === 0 ? "poi.level.1" : "poi.level.2-3";
  }
  return null;
}

function layerVisible(key, d) {
  if (key === "grid") return !!d.grid;
  if (key === "boundary") return !!d.boundary;
  if (key.startsWith("poi.category.")) {
    if (d.amap_pois === false) return false;
    return d.amap_poi_categories == null || d.amap_poi_categories.includes(key.split(".")[2]);
  }
  if (key === "poi.level.1") return (d.amap_poi_levels ?? [1, 2, 3]).includes(1);
  if (key === "poi.level.2-3") {
    const levels = d.amap_poi_levels ?? [1, 2, 3];
    return levels.includes(2) || levels.includes(3);
  }
  if (key === "transit.stations") return d.transit !== false && d.transit_stations !== false;
  if (key.startsWith("transit.line.")) {
    if (d.transit === false) return false;
    return d.transit_lines == null || d.transit_lines.includes(key.split(".")[2]);
  }
  return true;
}

function ensureLayerPatches(key, d, hidden) {
  const patches = [];
  const cats = (S.layer_options?.categories || []).map((c) => c.id);
  const lines = (S.layer_options?.transit_lines || []).map((l) => l.id);
  if (key === "grid" || key === "boundary") {
    patches.push({ path: profileDisplayPath(key), value: true });
  } else if (key.startsWith("poi.category.")) {
    const cat = key.split(".")[2];
    if (d.amap_pois === false) patches.push({ path: profileDisplayPath("amap_pois"), value: true });
    const list = d.amap_poi_categories ?? cats;
    patches.push({ path: profileDisplayPath("amap_poi_categories"), value: [...new Set([...list, cat])] });
  } else if (key === "poi.level.1" || key === "poi.level.2-3") {
    const levels = key === "poi.level.1" ? [1] : [2, 3];
    const list = d.amap_poi_levels ?? [1, 2, 3];
    patches.push({ path: profileDisplayPath("amap_poi_levels"), value: [...new Set([...list, ...levels])].sort() });
  } else if (key === "transit.stations") {
    if (d.transit === false) patches.push({ path: profileDisplayPath("transit"), value: true });
    patches.push({ path: profileDisplayPath("transit_stations"), value: true });
  } else if (key.startsWith("transit.line.")) {
    const line = key.split(".")[2];
    if (d.transit === false) patches.push({ path: profileDisplayPath("transit"), value: true });
    const list = d.transit_lines ?? lines;
    patches.push({ path: profileDisplayPath("transit_lines"), value: [...new Set([...list, line])] });
  }
  hidden.delete(key);
  patches.push({
    path: `/theme/profiles/${activeThemeId()}/legend_hidden`,
    value: [...hidden],
  });
  return patches;
}

function renderLegend() {
  const root = $("legendEditor");
  if (!root || !S) return;
  if (root.contains(document.activeElement) && document.activeElement !== document.body) return;
  const lg = S.docs.legend || {};
  root.innerHTML = "";

  const hidden = new Set(S.legend_hidden || []);
  const hiddenLabels = [];
  const conflicts = new Set(S.legend_conflicts || []);
  const labelFor = (key) => {
    if (key.startsWith("poi.category.")) {
      const cat = key.split(".")[2];
      const item = (lg.categories?.items || []).find((x) => x.category === cat || (!x.category && (x.icon || "").includes(`/${cat}.png`)));
      return item?.label || key;
    }
    if (key.startsWith("transit.line.")) {
      const line = key.split(".")[2];
      const item = (lg.transit?.items || []).find((x) => x.line === line);
      return item?.label || key;
    }
    if (key === "transit.stations") return "地铁站";
    if (key === "poi.level.1") return "一级 POI";
    if (key === "poi.level.2-3") return "二级 / 三级 POI";
    if (key === "grid") return "网格格线";
    if (key === "boundary") return "公园边界";
    return key;
  };
  for (const key of hidden) hiddenLabels.push(labelFor(key));
  if (hiddenLabels.length || conflicts.size) {
    const note = document.createElement("p");
    note.className = "legend-note";
    const parts = [];
    if (hiddenLabels.length) parts.push(`当前主题自动隐藏：${hiddenLabels.join("、")}`);
    if (conflicts.size) parts.push(`⚠ 图例/图层不一致：${[...conflicts].map(labelFor).join("、")}`);
    note.textContent = parts.join(" · ");
    root.append(note);
  }

  root.append(legendCheck("显示图例", "/legend/show", lg.show !== false));
  root.append(legendCheck("显示总标题", "/legend/title_show", lg.title_show !== false));
  root.append(legendText("总标题", "/legend/title", lg.title));

  const bulk = document.createElement("div");
  bulk.className = "row";
  const showAll = document.createElement("button");
  showAll.type = "button";
  showAll.textContent = "全部显示";
  const hideAll = document.createElement("button");
  hideAll.type = "button";
  hideAll.textContent = "全部隐藏";
  bulk.append(showAll, hideAll);
  root.append(bulk);
  const setAll = (visible) => {
    const paths = [
      "/legend/title_show",
      "/legend/grid/show",
      "/legend/levels/show",
      "/legend/categories/show",
      "/legend/categories/title_show",
      "/legend/transit/show",
      "/legend/transit/title_show",
      "/legend/boundary/show",
    ];
    const patches = paths.map((path) => ({ path, value: visible }));
    for (const [key, items] of [
      ["categories", lg.categories?.items],
      ["transit", lg.transit?.items],
      ["levels", lg.levels?.items],
    ]) {
      (items || []).forEach((_item, index) => {
        patches.push({ path: `/legend/${key}/items/${index}/show`, value: visible });
      });
    }
    preview(patches);
  };
  showAll.addEventListener("click", () => setAll(true));
  hideAll.addEventListener("click", () => setAll(false));

  const general = legendGroup("通用", [
    legendCheck("网格格线", "/legend/grid/show", lg.grid?.show),
    legendText("网格文字", "/legend/grid/label", lg.grid?.label || "网格格线"),
    legendCheck("POI 等级", "/legend/levels/show", lg.levels?.show),
    ...(lg.levels?.items || []).map((item, i) =>
      legendCheck(item.label || `等级 ${i + 1}`, `/legend/levels/items/${i}/show`, item.show, true)
    ),
    legendCheck("公园边界", "/legend/boundary/show", lg.boundary?.show),
    legendText("边界文字", "/legend/boundary/label", lg.boundary?.label || "公园边界"),
  ]);
  root.append(general);

  const cats = lg.categories;
  if (cats?.items?.length) {
    const checks = [
      legendCheck("显示分类", "/legend/categories/show", cats.show),
      legendCheck("显示分类标题", "/legend/categories/title_show", cats.title_show !== false),
      legendText("分类标题", "/legend/categories/title", cats.title),
    ];
    cats.items.forEach((item, i) => {
      checks.push(legendCheck(item.label || `分类 ${i + 1}`, `/legend/categories/items/${i}/show`, item.show, true));
    });
    root.append(legendGroup(cats.title || "POI 分类", checks));
  }

  const transit = lg.transit;
  if (transit?.items?.length) {
    const checks = [
      legendCheck("显示地铁", "/legend/transit/show", transit.show),
      legendCheck("显示地铁标题", "/legend/transit/title_show", transit.title_show !== false),
      legendText("地铁标题", "/legend/transit/title", transit.title),
    ];
    transit.items.forEach((item, i) => {
      checks.push(legendCheck(item.label || `线路 ${i + 1}`, `/legend/transit/items/${i}/show`, item.show, true));
    });
    root.append(legendGroup(transit.title || "地铁", checks));
  }
}

function snapMm(value) {
  if (!$("snapGrid").checked) return value;
  const snapped = Math.round(value / 5) * 5;
  return Math.abs(snapped - value) <= 1.5 ? snapped : value;
}

function clearGuides() {
  $("overlay").querySelectorAll(".guide").forEach((el) => el.remove());
}

function showGuides(xMm, yMm, pageW, pageH) {
  clearGuides();
  if (xMm != null) {
    const v = document.createElement("div");
    v.className = "guide v";
    v.style.left = `${(xMm / pageW) * 100}%`;
    $("overlay").append(v);
  }
  if (yMm != null) {
    const h = document.createElement("div");
    h.className = "guide h";
    h.style.top = `${(yMm / pageH) * 100}%`;
    $("overlay").append(h);
  }
}

const EARTH_R = 6378137;

function lonlatToMm(lon, lat, g) {
  const [w, s, e, n] = g.bbox;
  const x0 = EARTH_R * w * Math.PI / 180;
  const x1 = EARTH_R * e * Math.PI / 180;
  const y0 = EARTH_R * Math.log(Math.tan(Math.PI / 4 + s * Math.PI / 360));
  const y1 = EARTH_R * Math.log(Math.tan(Math.PI / 4 + n * Math.PI / 360));
  const mx = EARTH_R * lon * Math.PI / 180;
  const my = EARTH_R * Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
  const nx = (mx - x0) / (x1 - x0);
  const ny = (y1 - my) / (y1 - y0);
  return [g.margin_mm + nx * g.content_mm[0], g.margin_mm + ny * g.content_mm[1]];
}

function mmToLonlat(xMm, yMm, g) {
  const [w, s, e, n] = g.bbox;
  const x0 = EARTH_R * w * Math.PI / 180;
  const x1 = EARTH_R * e * Math.PI / 180;
  const y0 = EARTH_R * Math.log(Math.tan(Math.PI / 4 + s * Math.PI / 360));
  const y1 = EARTH_R * Math.log(Math.tan(Math.PI / 4 + n * Math.PI / 360));
  const nx = (xMm - g.margin_mm) / g.content_mm[0];
  const ny = (yMm - g.margin_mm) / g.content_mm[1];
  const mx = x0 + nx * (x1 - x0);
  const my = y1 - ny * (y1 - y0);
  return [
    mx / EARTH_R * 180 / Math.PI,
    (2 * Math.atan(Math.exp(my / EARTH_R)) - Math.PI / 2) * 180 / Math.PI,
  ];
}

function labelKindAllowed(item) {
  const filter = $("labelKindFilter")?.value || "";
  return !filter || item.kind === filter;
}

function renderLabelOptions() {
  const select = $("labelPick");
  if (!select || !S) return;
  const kinds = [...new Set((S.labels || []).map((x) => x.kind))].sort();
  const kindFilter = $("labelKindFilter");
  const currentKind = kindFilter.value;
  kindFilter.innerHTML = '<option value="">全部</option>';
  for (const kind of kinds) {
    const opt = document.createElement("option");
    opt.value = kind;
    opt.textContent = kind;
    kindFilter.append(opt);
  }
  kindFilter.value = currentKind;
  select.innerHTML = "";
  for (const item of (S.labels || []).filter(labelKindAllowed)) {
    const opt = document.createElement("option");
    opt.value = item.id;
    opt.textContent = `${item.text || item.id} · ${item.kind}`;
    select.append(opt);
  }
  if (selectedLabelId) select.value = selectedLabelId;
}

function renderRoadOptions() {
  const select = $("roadPick");
  if (!select || !S) return;
  select.innerHTML = "";
  for (const road of S.roads || []) {
    const opt = document.createElement("option");
    opt.value = road.name;
    opt.textContent = road.name + (road.manual ? " · 手动" : "");
    select.append(opt);
  }
  if ((S.roads || []).length) selectRoad(S.roads[0]);
}

function selectRoad(road) {
  $("roadPick").value = road.name;
  $("roadManual").checked = !!road.manual;
  $("roadText").value = road.text || road.name;
  $("roadSpacing").value = road.spacing ?? 250;
  $("roadSize").value = road.size ?? 12;
}

function updateRoad() {
  const name = $("roadPick").value;
  if (!name) return;
  const manual = $("roadManual").checked;
  const roads = (S.docs.labels.roads || []).filter((item) => item.name !== name);
  if (manual) {
    roads.push({
      name,
      text: $("roadText").value || name,
      spacing: parseFloat($("roadSpacing").value) || 250,
      size: parseFloat($("roadSize").value) || 12,
      show: true,
    });
  }
  S.docs.labels.roads = roads;
  preview([{ path: "/labels/roads", value: roads }]);
}

function renderTransitOptions() {
  const select = $("transitPick");
  if (!select || !S) return;
  select.innerHTML = "";
  for (const line of S.transit || []) {
    const opt = document.createElement("option");
    opt.value = line.name;
    opt.textContent = line.name + (line.manual ? " · 手动" : "");
    select.append(opt);
  }
  if ((S.transit || []).length) selectTransit(S.transit[0]);
}

function selectTransit(line) {
  $("transitPick").value = line.name;
  $("transitManual").checked = !!line.manual;
  $("transitText").value = line.text || line.name;
  $("transitSpacing").value = line.spacing ?? 400;
  $("transitSize").value = line.size ?? 10;
}

function updateTransit() {
  const name = $("transitPick").value;
  if (!name) return;
  const manual = $("transitManual").checked;
  const lines = (S.docs.labels.transit || []).filter((item) => item.name !== name);
  if (manual) {
    lines.push({
      name,
      text: $("transitText").value || name,
      spacing: parseFloat($("transitSpacing").value) || 400,
      size: parseFloat($("transitSize").value) || 10,
      show: true,
    });
  }
  S.docs.labels.transit = lines;
  preview([{ path: "/labels/transit", value: lines }]);
}

function selectLabel(item) {
  selectedLabelId = item.id;
  if ($("labelPick")) $("labelPick").value = item.id;
  $("labelId").value = item.id;
  $("labelText").value = item.text || "";
  $("labelSize").value = item.size ?? "";
  $("labelAngle").value = item.angle ?? 0;
  $("labelShow").checked = item.show !== false;
  renderLabels();
}

function attachLabelDrag(el, item) {
  el.addEventListener("pointerdown", (ev) => {
    ev.preventDefault();
    ev.stopPropagation();
    selectLabel(item);
    const scale = $("pageImg").getBoundingClientRect().width / S.boxes.page_mm[0];
    const [pageW, pageH] = S.boxes.page_mm;
    const start = { x: ev.clientX, y: ev.clientY };
    const base = { x: item.x_mm, y: item.y_mm };
    let nx = item.x_mm;
    let ny = item.y_mm;
    let moved = false;
    function move(e) {
      nx = clamp(item.x_mm + (e.clientX - start.x) / scale, 0, pageW);
      ny = clamp(item.y_mm + (e.clientY - start.y) / scale, 0, pageH);
      el.style.left = `${(nx / pageW) * 100}%`;
      el.style.top = `${(ny / pageH) * 100}%`;
      moved = true;
    }
    function up() {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      if (!moved || !S.label_geometry) return;
      item.x_mm = nx;
      item.y_mm = ny;
      item.manual = true;
      if (item.type === "poi") {
        const dpi = S.label_geometry.dpi || 150;
        const ddx = (nx - base.x) * dpi / 25.4 / item.size;
        const ddy = (ny - base.y) * dpi / 25.4 / item.size;
        item.offset = [(item.offset?.[0] || 0) + ddx, (item.offset?.[1] || 0) + ddy];
        preview([
          { path: `/labels/poi_labels/${item.id}/offset`, value: item.offset },
          { path: `/labels/poi_labels/${item.id}/manual`, value: true },
        ]);
      } else {
        const lonlat = mmToLonlat(nx, ny, S.label_geometry);
        item.lonlat = lonlat;
        preview([
          { path: `/labels/labels/${item.id}/lonlat`, value: lonlat },
          { path: `/labels/labels/${item.id}/manual`, value: true },
        ]);
      }
    }
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up, { once: true });
  });
}

function renderLabels() {
  if (!labelMode || !S) return;
  $("overlay").querySelectorAll(".label-box").forEach((el) => el.remove());
  const [pageW, pageH] = S.boxes.page_mm;
  for (const item of (S.labels || []).filter(labelKindAllowed)) {
    if (item.show === false) continue;
    const el = document.createElement("div");
    el.className = "label-box" + (item.id === selectedLabelId ? " selected" : "");
    el.textContent = item.text || item.id;
    el.style.left = `${(item.x_mm / pageW) * 100}%`;
    el.style.top = `${(item.y_mm / pageH) * 100}%`;
    el.style.fontSize = `${Math.max(9, (item.size || 10) * 0.9)}px`;
    el.style.transform = `translate(-50%, -50%) rotate(${item.angle || 0}deg)`;
    if (item.id === selectedLabelId) el.style.zIndex = "6";
    attachLabelDrag(el, item);
    $("overlay").append(el);
  }
}

const TAB_SECTIONS = {
  layout: ["cardSection", "legendSection", "footerSection"],
  labels: ["labelSection", "roadSection", "transitSection"],
  layers: ["layerSection"],
  theme: ["themeSection"],
};
let panelTab = "layout";

function setLabelMode(on) {
  labelMode = on;
  renderLabelOptions();
  $("labelModeBtn").classList.toggle("primary", on);
  $("labelModeBtn").setAttribute("aria-pressed", String(on));
  renderBoxes();
}

function setPanelTab(tab) {
  if (!TAB_SECTIONS[tab]) tab = "layout";
  panelTab = tab;
  document.querySelectorAll(".panel-tab").forEach((btn) => {
    const active = btn.dataset.tab === tab;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  const visible = new Set(TAB_SECTIONS[tab]);
  document.querySelectorAll("#panel section").forEach((section) => {
    if (section.id === "sessionSection") {
      section.style.display = "";
    } else {
      section.style.display = visible.has(section.id) ? "" : "none";
    }
  });
  if (tab === "layout") {
    const cardSection = $("cardSection");
    if (cardSection) cardSection.style.display = S?.boxes?.boxes?.card ? "" : "none";
  }
  setLabelMode(tab === "labels");
}

function selectedLabel() {
  return (S.labels || []).find((item) => item.id === selectedLabelId) || null;
}

function applyLabelField(field, value) {
  const item = selectedLabel();
  if (!item) return;
  preview([{ path: `/labels/${item.section}/${item.id}/${field}`, value }]);
}

function setKindVisibility(show) {
  const kind = $("labelKindFilter").value;
  if (!kind) return;
  const patches = (S.labels || [])
    .filter((item) => item.kind === kind)
    .map((item) => ({ path: `/labels/${item.section}/${item.id}/show`, value: show }));
  for (const item of S.labels || []) {
    if (item.kind === kind) item.show = show;
  }
  if (patches.length) preview(patches);
  renderLabels();
}

function resetLabel() {
  const item = selectedLabel();
  if (!item) return;
  const base = `/labels/${item.section}/${item.id}`;
  const patches = [
    { path: `${base}/text`, value: item.base_text || item.text },
    { path: `${base}/size`, value: item.base_size },
    { path: `${base}/angle`, value: item.base_angle || 0 },
    { path: `${base}/show`, value: true },
    { path: `${base}/manual`, value: false },
  ];
  if (item.section === "labels") {
    patches.push({ path: `${base}/lonlat`, value: item.base_lonlat || item.lonlat });
  } else {
    patches.push({ path: `${base}/offset`, value: item.base_offset || [0, 1.15] });
  }
  item.manual = false;
  item.text = item.base_text || item.text;
  item.size = item.base_size;
  item.angle = item.base_angle || 0;
  item.show = true;
  if (item.section === "labels") item.lonlat = item.base_lonlat || item.lonlat;
  else item.offset = item.base_offset || [0, 1.15];
  preview(patches);
}

async function applyLabels() {
  setStatus("应用标签（重建底图，约 10–30s）…");
  try {
    const data = await fetchJSON("/api/apply_labels", { method: "POST" });
    S.labels = data.labels || [];
    applyPayload(data);
    setStatus(`标签已应用 · ${data.total_ms ?? ""} ms`);
  } catch (err) {
    setStatus(`应用标签失败：${err.message}`, true);
  }
}

function renderBoxes() {
  if (!S?.boxes?.boxes) return;
  const overlay = $("overlay");
  overlay.innerHTML = "";
  const [pageW, pageH] = S.boxes.page_mm;
  const names = { card: "标题卡", legend: "图例", footer: "页脚", attribution: "出处" };
  for (const kind of ["card", "legend", "footer", "attribution"]) {
    const box = S.boxes.boxes[kind];
    if (!box) continue;
    const el = document.createElement("div");
    el.className = `box ${kind}`;
    el.style.left = `${(box.x / pageW) * 100}%`;
    el.style.top = `${(box.y / pageH) * 100}%`;
    el.style.width = `${(box.w / pageW) * 100}%`;
    el.style.height = `${(box.h / pageH) * 100}%`;

    if (S.selected === kind) el.classList.add("selected");
    if (S.boxes.overflow?.[kind]?.overflow) el.classList.add("overflow");
    const tag = document.createElement("span");
    tag.className = "tag";
    tag.textContent = `${names[kind]} ${box.w.toFixed(1)}×${box.h.toFixed(1)}`;
    el.append(tag);

    attachDrag(el, kind, box);
    if (kind === "card" || kind === "legend") attachHandles(el, kind, box);
    overlay.append(el);
  }
  if (labelMode) renderLabels();
  if (S.selected && !S.boxes.boxes[S.selected]) S.selected = null;
}

function offsets(kind, box) {
  const [pageW, pageH] = S.boxes.page_mm;
  const margin = S.boxes.margin_mm;
  const anchor = paperDoc()[kind]?.anchor || (kind === "card" ? "top-left" : "bottom-left");
  const right = pageW - margin;
  const bottom = pageH - margin;
  let x, y;
  if (anchor === "top-left") {
    x = box.x - margin;
    y = box.y - margin;
  } else if (anchor === "top-right") {
    x = right - (box.x + box.w);
    y = box.y - margin;
  } else if (anchor === "bottom-left") {
    x = box.x - margin;
    y = bottom - (box.y + box.h);
  } else if (anchor === "bottom-right") {
    x = right - (box.x + box.w);
    y = bottom - (box.y + box.h);
  } else if (anchor === "bottom-center") {
    x = box.x + box.w / 2 - pageW / 2;
    y = bottom - (box.y + box.h);
  } else if (anchor === "top-center") {
    x = box.x + box.w / 2 - pageW / 2;
    y = box.y - margin;
  } else {
    x = box.x - margin;
    y = box.y - margin;
  }
  return { x_mm: x, y_mm: y };
}

function attachDrag(el, kind, box) {
  el.addEventListener("pointerdown", (ev) => {
    if (ev.target.classList.contains("handle")) return;
    ev.preventDefault();
    S.selected = kind;
    $("overlay").querySelectorAll(".box").forEach((node) => node.classList.remove("selected"));
    el.classList.add("selected");
    const scale = $("pageImg").getBoundingClientRect().width / S.boxes.page_mm[0];
    const [pageW, pageH] = S.boxes.page_mm;
    const start = { x: ev.clientX, y: ev.clientY };
    let moved = false;

    function move(e) {
      let nx = clamp(box.x + (e.clientX - start.x) / scale, 0, pageW - box.w);
      let ny = clamp(box.y + (e.clientY - start.y) / scale, 0, pageH - box.h);
      nx = clamp(snapMm(nx), 0, pageW - box.w);
      ny = clamp(snapMm(ny), 0, pageH - box.h);
      el.style.left = `${(nx / pageW) * 100}%`;
      el.style.top = `${(ny / pageH) * 100}%`;
      el.dataset.x = nx;
      el.dataset.y = ny;
      showGuides(nx, ny, pageW, pageH);
      moved = true;
    }
    function up() {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      clearGuides();
      if (!moved) return;
      const next = {
        ...box,
        x: parseFloat(el.dataset.x ?? box.x),
        y: parseFloat(el.dataset.y ?? box.y),
      };
      const off = offsets(kind, next);
      preview([
        { path: layoutPath(kind, "x_mm"), value: round1(off.x_mm) },
        { path: layoutPath(kind, "y_mm"), value: round1(off.y_mm) },
      ]);
    }
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up, { once: true });
  });
}

function attachHandles(el, kind, box) {
  const defs = [
    ["n", 0.5, 0, "ns"], ["s", 0.5, 1, "ns"],
    ["e", 1, 0.5, "ew"], ["w", 0, 0.5, "ew"],
    ["ne", 1, 0, "nesw"], ["nw", 0, 0, "nesw"],
    ["se", 1, 1, "nesw"], ["sw", 0, 1, "nesw"],
  ];
  for (const [edge, fx, fy, cursor] of defs) {
    const handle = document.createElement("span");
    handle.className = `handle ${edge}`;
    handle.style.left = `${fx * 100}%`;
    handle.style.top = `${fy * 100}%`;
    handle.style.cursor = `${cursor}-resize`;
    el.append(handle);
    handle.addEventListener("pointerdown", (ev) => startHandle(ev, el, kind, box, edge));
  }
}

function startHandle(ev, el, kind, box, edge) {
  ev.preventDefault();
  ev.stopPropagation();
  S.selected = kind;
  $("overlay").querySelectorAll(".box").forEach((node) => node.classList.remove("selected"));
  el.classList.add("selected");
  const scale = $("pageImg").getBoundingClientRect().width / S.boxes.page_mm[0];
  const [pageW, pageH] = S.boxes.page_mm;
  const start = { x: ev.clientX, y: ev.clientY };
  const minW = 30;
  const minH = 10;
  let current = { ...box };

  function move(e) {
    const dx = (e.clientX - start.x) / scale;
    const dy = (e.clientY - start.y) / scale;
    let left = box.x;
    let top = box.y;
    let right = box.x + box.w;
    let bottom = box.y + box.h;
    if (edge.includes("e")) right = snapMm(right + dx);
    if (edge.includes("w")) left = snapMm(left + dx);
    if (edge.includes("s")) bottom = snapMm(bottom + dy);
    if (edge.includes("n")) top = snapMm(top + dy);
    left = clamp(left, 0, pageW - minW);
    top = clamp(top, 0, pageH - minH);
    right = clamp(right, left + minW, pageW);
    bottom = clamp(bottom, top + minH, pageH);
    current = { x: left, y: top, w: right - left, h: bottom - top };
    el.style.left = `${(left / pageW) * 100}%`;
    el.style.top = `${(top / pageH) * 100}%`;
    el.style.width = `${(current.w / pageW) * 100}%`;
    el.style.height = `${(current.h / pageH) * 100}%`;
    showGuides(
      edge.includes("e") ? right : edge.includes("w") ? left : null,
      edge.includes("s") ? bottom : edge.includes("n") ? top : null,
      pageW, pageH,
    );
  }

  function up() {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", up);
    clearGuides();
    if ((edge.includes("n") || edge.includes("s")) && current.h < box.h - 0.5) {
      S.warn = `高度 ${round1(current.h)}mm 小于当前内容 ${round1(box.h)}mm，可能溢出`;
    } else {
      S.warn = "";
    }
    const off = offsets(kind, current);
    const patches = [
      { path: layoutPath(kind, "x_mm"), value: round1(off.x_mm) },
      { path: layoutPath(kind, "y_mm"), value: round1(off.y_mm) },
      { path: layoutPath(kind, "width_mm"), value: round1(current.w) },
    ];
    if (edge.includes("n") || edge.includes("s")) {
      patches.push({ path: layoutPath(kind, "height_mm"), value: round1(current.h) });
    }
    preview(patches);
  }

  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up, { once: true });
}

function preview(patches) {
  for (const item of patches) queue.set(item.path, item);
  pump();
}

async function pump() {
  if (busy || !queue.size) return;
  busy = true;
  const items = [...queue.values()];
  queue.clear();
  const theme = items.some((item) => item.path.startsWith("/theme/"));
  const before = snapshotDocs();
  setStatus(theme ? "重建底图与预览（约 10–30s）…" : "预览中…");
  try {
    const data = await fetchJSON("/api/preview", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ base_rev: S.rev, patches: items }),
    });
    pushUndo(before);
    applyPayload(data);
    const ms = data.total_ms ?? data.elapsed_ms;
    const over = Object.entries(S.boxes.overflow || {}).filter(([, v]) => v.overflow).map(([k]) => k);
    const brandWarn = over.length ? `内容溢出：${over.join(" / ")}` : S.warn;
    const warn = brandWarn ? ` · ⚠ ${brandWarn}` : "";
    setStatus(`预览 ${ms} ms · rev ${data.rev} · 待保存 ${Object.keys(S.pending).length}${warn}`);
  } catch (err) {
    if (String(err.message).includes("过期")) {
      await load();
    } else {
      setStatus(`预览失败：${err.message}`, true);
    }
  } finally {
    busy = false;
    if (queue.size) pump();
  }
}

function bindNumber(id, path, transform = (v) => v) {
  $(id).addEventListener("change", () => {
    const value = parseFloat($(id).value);
    if (!Number.isFinite(value)) return;
    preview([{ path, value: transform(value) }]);
  });
}

function bindAutoNumber(id, path) {
  $(id).addEventListener("change", () => {
    const raw = $(id).value.trim();
    if (!raw) {
      preview([{ path, value: "auto" }]);
      return;
    }
    const value = parseFloat(raw);
    if (Number.isFinite(value)) preview([{ path, value: Math.round(value) }]);
  });
}

function bindOptional(id, path) {
  $(id).addEventListener("change", () => {
    S.warn = "";
    const raw = $(id).value.trim();
    if (!raw) {
      preview([{ path, value: "auto" }]);
      return;
    }
    const value = parseFloat(raw);
    if (Number.isFinite(value)) preview([{ path, value }]);
  });
}

function bindText(id, path, delay = 450) {
  let timer = null;
  $(id).addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => preview([{ path, value: $(id).value }]), delay);
  });
}

function bindCheck(id, path) {
  $(id).addEventListener("change", () => preview([{ path, value: $(id).checked }]));
}

function bindAll() {
  bindNumber("cardX", layoutPath("card", "x_mm"));
  bindNumber("cardY", layoutPath("card", "y_mm"));
  bindNumber("cardW", layoutPath("card", "width_mm"));
  bindOptional("cardH", layoutPath("card", "height_mm"));
  $("cardValign").addEventListener("change", () => {
    preview([{ path: layoutPath("card", "valign"), value: $("cardValign").value }]);
  });
  $("cardFit").addEventListener("change", () => {
    preview([{ path: layoutPath("card", "fit"), value: $("cardFit").value }]);
  });
  bindNumber("titleSize", layoutPath("title", "size_pt"));
  bindNumber("gapTitle", layoutPath("card", "gap", "title_rule_pt"));
  bindNumber("gapCoords", layoutPath("card", "gap", "rule_coords_pt"));
  bindNumber("gapBottom", layoutPath("card", "gap", "coords_bottom_pt"));
  bindNumber("cardLineSpacing", layoutPath("card", "line_spacing"));
  bindNumber("padTop", layoutPath("card", "padding_mm", "top"));
  bindNumber("padRight", layoutPath("card", "padding_mm", "right"));
  bindNumber("padBottom", layoutPath("card", "padding_mm", "bottom"));
  bindNumber("padLeft", layoutPath("card", "padding_mm", "left"));
  bindNumber("legendX", layoutPath("legend", "x_mm"));
  bindNumber("legendY", layoutPath("legend", "y_mm"));
  bindOptional("legendW", layoutPath("legend", "width_mm"));
  bindOptional("legendH", layoutPath("legend", "height_mm"));
  $("legendFit").addEventListener("change", () => {
    preview([{ path: layoutPath("legend", "fit"), value: $("legendFit").value }]);
  });
  bindAutoNumber("catCols", layoutPath("legend", "columns", "categories"));
  bindAutoNumber("transitCols", layoutPath("legend", "columns", "transit"));
  bindNumber("legendLineSpacing", layoutPath("legend", "line_spacing"));
  bindNumber("legendTitleGap", layoutPath("legend", "title_gap_mm"));
  bindNumber("legendGroupGap", layoutPath("legend", "group_gap_mm"));
  bindNumber("footerX", layoutPath("footer", "x_mm"));
  bindNumber("footerY", layoutPath("footer", "y_mm"));
  bindNumber("attrX", layoutPath("attribution", "x_mm"));
  bindNumber("attrY", layoutPath("attribution", "y_mm"));
  $("footerShow").addEventListener("change", () => {
    preview([{ path: "/footer/show", value: $("footerShow").checked }]);
  });
  bindText("titleText", "/card/title/text");
  bindText("coordsText", "/card/coordinates/text");
  bindText("subtitleText", "/card/subtitle/text");
  bindText("brandText", "/card/brand/text");
  bindText("notesText", "/card/notes/text");
  bindCheck("subtitleShow", "/card/subtitle/show");
  bindCheck("brandShow", "/card/brand/show");
  bindCheck("notesShow", "/card/notes/show");

  let footerTimer = null;
  $("footerLines").addEventListener("input", () => {
    clearTimeout(footerTimer);
    footerTimer = setTimeout(() => {
      const lines = $("footerLines").value.split("\n").map((x) => x.trim()).filter(Boolean);
      preview([{ path: "/footer/lines", value: lines }]);
    }, 500);
  });

  $("cardOpacity").addEventListener("input", () => {
    $("opacityOut").textContent = Number($("cardOpacity").value).toFixed(2);
  });
  $("cardOpacity").addEventListener("change", () => {
    preview([{ path: layoutPath("card", "opacity"), value: parseFloat($("cardOpacity").value) }]);
  });

  $("titleFont").addEventListener("change", () => {
    preview([{ path: "/layout/fonts/title", value: [$("titleFont").value] }]);
  });

  $("applyTheme").addEventListener("click", applyTheme);
  const isPanelOpen = () => document.body.classList.contains("panel-open");
  const setPanel = (open) => {
    document.body.classList.toggle("panel-open", open);
    $("panelToggle").setAttribute("aria-expanded", String(open));
    $("panelToggle").setAttribute("aria-label", open ? "关闭设置面板" : "打开设置面板");
    if (open) $("panelClose").focus();
    else if ($("panel").contains(document.activeElement)) $("panelToggle").focus();
  };
  $("panelToggle").addEventListener("click", () => setPanel(!isPanelOpen()));
  $("panelClose").addEventListener("click", () => setPanel(false));
  $("panelBackdrop").addEventListener("click", () => setPanel(false));
  document.querySelector(".skip-link").addEventListener("click", () => {
    if (window.innerWidth <= 980) setPanel(true);
  });
  window.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && isPanelOpen()) {
      setPanel(false);
      return;
    }
    if (ev.key !== "Tab" || !isPanelOpen()) return;
    const focusables = [...$("panel").querySelectorAll(
      'button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])'
    )].filter((el) => el.offsetParent !== null);
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (ev.shiftKey && document.activeElement === first) {
      ev.preventDefault();
      last.focus();
    } else if (!ev.shiftKey && document.activeElement === last) {
      ev.preventDefault();
      first.focus();
    } else if (!document.activeElement || !$("panel").contains(document.activeElement)) {
      ev.preventDefault();
      first.focus();
    }
  });
  window.addEventListener("resize", () => {
    if (window.innerWidth > 980) {
      document.body.classList.remove("panel-open");
      $("panelToggle").setAttribute("aria-expanded", "false");
      $("panelToggle").setAttribute("aria-label", "打开设置面板");
    }
  });
  $("themeSelect").addEventListener("change", switchTheme);
  $("iconStyle").addEventListener("change", () => {
    const active = S?.docs?.theme?.active;
    if (!active) return;
    setStatus("重建主题图标…");
    preview([{ path: `/theme/profiles/${active}/icon_style`, value: $("iconStyle").value }]);
  });
  const legendRoot = $("legendEditor");
  legendRoot.addEventListener("change", (ev) => {
    const path = ev.target.dataset.path;
    if (!path || ev.target.type !== "checkbox") return;
    const checked = ev.target.checked;
    const patches = [{ path, value: checked }];
    if (checked) {
      const key = legendPathLayerKey(path);
      const d = effectiveDisplay();
      if (key && !layerVisible(key, d)) {
        const ok = window.confirm("该图例对应的地图图层当前是关闭的。\n是否同时打开图层？");
        if (!ok) {
          ev.target.checked = false;
          return;
        }
        const hidden = new Set(S.legend_hidden || []);
        patches.push(...ensureLayerPatches(key, d, hidden));
        S.legend_hidden = [...hidden];
      }
    }
    preview(patches);
  });
  $("layerEditor").addEventListener("change", (ev) => {
    if (ev.target.type === "checkbox" && ev.target.dataset.layerKind) {
      applyLayerChange(ev.target);
    }
  });
  let legendTimer = null;
  legendRoot.addEventListener("input", (ev) => {
    const path = ev.target.dataset.path;
    if (!path || !ev.target.dataset.text) return;
    clearTimeout(legendTimer);
    legendTimer = setTimeout(() => preview([{ path, value: ev.target.value }]), 450);
  });

  $("save").addEventListener("click", save);
  $("export").addEventListener("click", exportPdf);
  $("reload").addEventListener("click", reload);
  $("switchBtn").addEventListener("click", switchSession);
  $("labelModeBtn").addEventListener("click", () => {
    setPanelTab(panelTab === "labels" ? "layout" : "labels");
  });
  document.querySelectorAll(".panel-tab").forEach((btn) => {
    btn.addEventListener("click", () => setPanelTab(btn.dataset.tab));
  });
  $("roadPick").addEventListener("change", () => {
    const road = (S.roads || []).find((x) => x.name === $("roadPick").value);
    if (road) selectRoad(road);
  });
  $("applyRoad").addEventListener("click", updateRoad);
  $("resetLabel").addEventListener("click", resetLabel);
  $("hideKind").addEventListener("click", () => setKindVisibility(false));
  $("showKind").addEventListener("click", () => setKindVisibility(true));
  $("transitPick").addEventListener("change", () => {
    const line = (S.transit || []).find((x) => x.name === $("transitPick").value);
    if (line) selectTransit(line);
  });
  $("applyTransit").addEventListener("click", updateTransit);
  $("labelKindFilter").addEventListener("change", () => {
    renderLabelOptions();
    renderLabels();
  });
  $("labelPick").addEventListener("change", () => {
    const item = (S.labels || []).find((x) => x.id === $("labelPick").value);
    if (item) selectLabel(item);
  });
  $("applyLabels").addEventListener("click", applyLabels);
  $("labelText").addEventListener("change", () => applyLabelField("text", $("labelText").value));
  $("labelSize").addEventListener("change", () => {
    const v = parseFloat($("labelSize").value);
    if (Number.isFinite(v)) applyLabelField("size", v);
  });
  $("labelAngle").addEventListener("change", () => {
    const v = parseFloat($("labelAngle").value);
    if (Number.isFinite(v)) applyLabelField("angle", v);
  });
  $("labelShow").addEventListener("change", () => applyLabelField("show", $("labelShow").checked));
  $("undo").addEventListener("click", undo);
  $("redo").addEventListener("click", redo);

  document.addEventListener("keydown", (ev) => {
    const target = ev.target;
    if (target.closest("input, textarea, select") || $("diffDialog").open) return;
    if (ev.key === "Escape") {
      S.selected = null;
      renderBoxes();
      return;
    }
    if (!S.selected) return;
    const step = ev.shiftKey ? 5 : 0.5;
    const dx = ev.key === "ArrowLeft" ? -step : ev.key === "ArrowRight" ? step : 0;
    const dy = ev.key === "ArrowUp" ? -step : ev.key === "ArrowDown" ? step : 0;
    if (!dx && !dy) return;
    const box = S.boxes?.boxes?.[S.selected];
    if (!box) return;
    ev.preventDefault();
    const [pageW, pageH] = S.boxes.page_mm;
    const next = {
      ...box,
      x: clamp(box.x + dx, 0, pageW - box.w),
      y: clamp(box.y + dy, 0, pageH - box.h),
    };
    const off = offsets(S.selected, next);
    preview([
      { path: layoutPath(S.selected, "x_mm"), value: round1(off.x_mm) },
      { path: layoutPath(S.selected, "y_mm"), value: round1(off.y_mm) },
    ]);
  });
  document.addEventListener("keydown", (ev) => {
    const mod = ev.ctrlKey || ev.metaKey;
    if (!mod || ev.key.toLowerCase() !== "z") return;
    const target = ev.target;
    if (target.closest("input, textarea, select") || $("diffDialog").open) return;
    ev.preventDefault();
    if (ev.shiftKey) redo(); else undo();
  });
}

async function save() {
  if (!S) return;
  if (!Object.keys(S.pending || {}).length) {
    setStatus("没有待保存的改动");
    return;
  }
  setStatus("保存中…");
  try {
    const data = await fetchJSON("/api/save", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ base_rev: S.rev }),
    });
    applyPayload(data);
    clearHistory();
    S.warn = "";
    const text = (data.changes || []).map((c) => c.diff).join("\n\n") || "没有文件差异";
    $("dialogTitle").textContent = "保存结果";
    $("diffText").textContent = text;
    $("diffDialog").showModal();
    setStatus("已保存到 YAML");
  } catch (err) {
    setStatus(`保存失败：${err.message}`, true);
  }
}

async function exportPdf() {
  if (!S) return;
  if (Object.keys(S.pending || {}).length) {
    setStatus("有未保存改动，请先点“保存到 YAML”");
    return;
  }
  const button = $("export");
  button.disabled = true;
  setStatus("导出正式 PDF（约 15–30s）…");
  try {
    const data = await fetchJSON("/api/export", { method: "POST" });
    $("dialogTitle").textContent = "导出结果";
    $("diffText").textContent = `${data.pdf || "未找到产物"}\n耗时 ${data.elapsed_s}s\n\n${data.output || ""}`;
    $("diffDialog").showModal();
    setStatus(`已导出 ${data.pdf || ""} · ${data.elapsed_s}s`);
  } catch (err) {
    setStatus(`导出失败：${err.message}`, true);
  } finally {
    button.disabled = false;
  }
}

async function restoreDocs(target, verb) {
  try {
    const data = await fetchJSON("/api/restore", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ base_rev: S.rev, docs: target }),
    });
    applyPayload(data);
    const ms = data.total_ms ?? data.elapsed_ms;
    setStatus(`${verb} · ${ms} ms · rev ${data.rev} · 待保存 ${Object.keys(S.pending).length}`);
    return true;
  } catch (err) {
    setStatus(`${verb}失败：${err.message}`, true);
    return false;
  }
}

async function undo() {
  if (!undoStack.length || busy) return;
  const target = undoStack.pop();
  redoStack.push(snapshotDocs());
  updateHistoryButtons();
  const ok = await restoreDocs(target, "已撤销");
  if (!ok) {
    undoStack.push(target);
    redoStack.pop();
    updateHistoryButtons();
  }
}

async function redo() {
  if (!redoStack.length || busy) return;
  const target = redoStack.pop();
  undoStack.push(snapshotDocs());
  updateHistoryButtons();
  const ok = await restoreDocs(target, "已重做");
  if (!ok) {
    redoStack.push(target);
    undoStack.pop();
    updateHistoryButtons();
  }
}

async function reload() {
  if (!S) return;
  try {
    const data = await fetchJSON("/api/reload", { method: "POST" });
    applyPayload(data);
    clearHistory();
    S.warn = "";
    setStatus("已从 YAML 重载");
  } catch (err) {
    setStatus(`重载失败：${err.message}`, true);
  }
}

$("pageImg").addEventListener("load", () => renderBoxes());
bindAll();
load();
