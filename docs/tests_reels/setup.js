await new Promise((res, rej) => { if (window.axe) return res(); const s = document.createElement('script'); s.src = 'https://cdn.jsdelivr.net/npm/axe-core@4.10.2/axe.min.js'; s.onload = res; s.onerror = () => rej('axe blocked'); document.head.appendChild(s); });
window.__plMeasure = async () => { const r = await axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa']}, resultTypes: ['violations']});
  const imp = {critical:0, serious:0, moderate:0, minor:0}, by = {}; let contrast = 0; const rules = [];
  for (const v of r.violations) { const n = v.nodes.length, i = v.impact || 'minor'; imp[i] += n; if (v.id === 'color-contrast') contrast += n; rules.push(v.id + ':' + n);
    for (const t of v.tags) { const m = t.match(/^wcag(\d)(\d)(\d+)$/); if (m) { const k = i + '|' + m[1]+'.'+m[2]+'.'+m[3]; by[k] = (by[k]||0) + n; } } }
  let text = 0; for (const el of document.body.querySelectorAll('*')) if ([...el.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())) text++;
  const w = performance.getEntriesByType('navigation').concat(performance.getEntriesByType('resource')).reduce((a,e)=>a+(e.encodedBodySize||0),0);
  const nav = performance.getEntriesByType('navigation')[0];
  return {axe_critical: imp.critical, axe_serious: imp.serious, axe_moderate: imp.moderate, axe_minor: imp.minor, contrast_fail_ratio: text ? Math.min(contrast/text,1) : 0,
    load_time_ms: nav ? nav.loadEventEnd - nav.startTime : 0, page_weight_kb: w/1024, axe_by_criterion: by, rules}; };
window.__plStatic = () => (() => {
  const GENERIC_ALT = new Set(["image","img","photo","picture","logo","icon","banner","untitled"]);
  const GENERIC_LINK = new Set(["click here","here","more","read more","learn more","link","cliquez ici","ici","lire plus","en savoir plus","plus","suite"]);
  const LANDMARK_TAGS = ["header","nav","main","footer","aside"];
  const LANDMARK_ROLES = new Set(["banner","navigation","main","contentinfo","complementary","search"]);
  const LABELLABLE = new Set(["text","email","password","search","tel","url","number","date","checkbox","radio","file"]);
  const FW = {wordpress:["wp-content","wp-includes"], drupal:["drupal-settings-json","/sites/default/files","data-drupal"],
    react:["data-reactroot","__next","react-dom"], angular:["ng-version","ng-app","_ngcontent"], vue:["data-v-","__vue__","vue.runtime"]};
  const doc = window.__plDoc || document;
  const html = window.__plRawHtml || document.documentElement.outerHTML;
  const ratio = (p, t, e = 1) => t ? p / t : e;
  const text = el => (el.textContent || "").split(/\s+/).filter(Boolean).join(" ").toLowerCase();
  const attr = (el, a) => (el.getAttribute(a) || "");
  const accName = el => {
    if (attr(el, "aria-label").trim()) return attr(el, "aria-label").trim();
    if (el.hasAttribute("aria-labelledby")) return attr(el, "aria-labelledby").split(/\s+/).map(i => doc.getElementById(i)).filter(Boolean).map(text).join(" ");
    let n = text(el);
    if (!n) { const img = el.querySelector("img[alt]"); if (img) n = img.getAttribute("alt").trim(); }
    return n || attr(el, "title").trim();
  };
  const hasLabel = inp => {
    if (attr(inp, "aria-label").trim() || inp.hasAttribute("aria-labelledby")) return true;
    if (inp.id && [...doc.querySelectorAll("label[for]")].some(l => l.getAttribute("for") === inp.id)) return true;
    return !!inp.parentElement && !!inp.parentElement.closest("label");
  };
  const imgs = [...doc.querySelectorAll("img")];
  const noAlt = imgs.filter(i => !i.hasAttribute("alt")).length;
  const genAlt = imgs.filter(i => i.hasAttribute("alt") && (GENERIC_ALT.has(i.getAttribute("alt").trim().toLowerCase()) || /\.(png|jpe?g|gif|svg|webp)$/.test(i.getAttribute("alt").trim().toLowerCase()))).length;
  const inputs = [...doc.querySelectorAll("input, select, textarea")].filter(i => i.tagName !== "INPUT" || LABELLABLE.has((i.getAttribute("type") || "text").toLowerCase()));
  const labelled = inputs.filter(hasLabel).length;
  const levels = [...doc.querySelectorAll("h1,h2,h3,h4,h5,h6")].map(h => +h.tagName[1]);
  let skips = 0; for (let i = 1; i < levels.length; i++) if (levels[i] - levels[i-1] > 1) skips++;
  if (levels.length && levels[0] !== 1) skips++;
  const links = [...doc.querySelectorAll("a[href]")];
  const names = links.map(a => accName(a).toLowerCase());
  const btnSet = [...doc.querySelectorAll("button")].concat([...doc.querySelectorAll('[role="button"]')]);
  const ids = {}; doc.querySelectorAll("[id]").forEach(e => ids[e.id] = (ids[e.id] || 0) + 1);
  const interactive = links.concat(btnSet, inputs);
  const withAria = interactive.filter(el => [...el.attributes].some(a => a.name.startsWith("aria-"))).length;
  const tables = [...doc.querySelectorAll("table")];
  const iframes = [...doc.querySelectorAll("iframe")];
  const first = links[0]; const fh = first ? first.getAttribute("href") : "";
  const host = (window.__plUrl || location.href).replace(/^https?:\/\//, "").split("/")[0];
  const scripts = [...doc.querySelectorAll("script[src]")].map(s => s.getAttribute("src"));
  const lower = html.toLowerCase();
  const root = doc.documentElement;
  const titleEl = doc.querySelector("title");
  return {
    img_count: imgs.length,
    img_alt_missing_ratio: ratio(noAlt, imgs.length, 0), img_alt_generic_ratio: ratio(genAlt, imgs.length, 0),
    input_label_ratio: ratio(labelled, inputs.length),
    heading_skips: skips, single_h1: levels.filter(l => l === 1).length === 1 ? 1 : 0,
    has_lang: root && attr(root, "lang").trim() ? 1 : 0, has_title: titleEl && titleEl.textContent.trim() ? 1 : 0,
    landmarks: doc.querySelectorAll(LANDMARK_TAGS.join(",")).length + [...doc.querySelectorAll("[role]")].filter(e => LANDMARK_ROLES.has(e.getAttribute("role"))).length,
    duplicate_ids: Object.values(ids).filter(c => c > 1).reduce((a, c) => a + c - 1, 0),
    positive_tabindex: [...doc.querySelectorAll("[tabindex]")].filter(e => /^-?\d+$/.test(e.getAttribute("tabindex").trim()) && +e.getAttribute("tabindex") > 0).length,
    generic_link_ratio: ratio(names.filter(n => GENERIC_LINK.has(n)).length, links.length, 0),
    empty_link_ratio: ratio(names.filter(n => !n).length, links.length, 0),
    unnamed_button_ratio: ratio(btnSet.filter(b => !accName(b)).length, btnSet.length, 0),
    aria_usage_ratio: ratio(withAria, interactive.length, 0),
    table_header_ratio: ratio(tables.filter(t => t.querySelector("th")).length, tables.length),
    iframe_untitled_ratio: ratio(iframes.filter(f => !attr(f, "title").trim()).length, iframes.length, 0),
    skip_link: first && fh.startsWith("#") && fh !== "#" ? 1 : 0,
    third_party_scripts: scripts.filter(s => s.startsWith("http") && !s.includes(host)).length,
    framework: (Object.entries(FW).find(([k, ms]) => ms.some(m => lower.includes(m))) || ["none"])[0],
  };
})();
window.__plSteps = []; window.__plIds = new WeakMap(); window.__plNext = 0;
document.addEventListener('focusin', (e) => { const el = e.target; if (!el || el === document.body) return; if (!__plIds.has(el)) __plIds.set(el, __plNext++);
  const s = getComputedStyle(el); const o = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0;
  __plSteps.push({id: __plIds.get(el), visible: o || s.outlineStyle === 'auto' || s.boxShadow !== 'none'}); }, true);
window.__plKbCompute = () => { const seen = new Map(); let stuck = 0, trap = false, last = null;
  for (const s of __plSteps) { if (s.id === last) { stuck++; if (stuck >= 2) trap = true; } else stuck = 0; if (!seen.has(s.id)) seen.set(s.id, s.visible); last = s.id; }
  const f = document.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]):not([type=hidden]), select, textarea, [tabindex]:not([tabindex="-1"])').length;
  const t = Math.min(f, 40); const v = [...seen.values()].filter(Boolean).length;
  return {focus_visible_ratio: seen.size ? v/seen.size : 0, tab_coverage: t ? Math.min(seen.size/t, 1) : 1, keyboard_trap: trap ? 1 : 0}; };
document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0);
({ready: true, title: document.title, lang: document.documentElement.lang, url: location.href})