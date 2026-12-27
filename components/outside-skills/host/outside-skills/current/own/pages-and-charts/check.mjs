// node check.mjs page.html [picture.png]: looks at a page the way the iPhone preview does (no scripts, no internet, 390 px wide), names what is wrong and takes a picture.
// Uses its own private window of the shared browser: no logins, no cookies, closed again afterwards.
import { readFileSync, writeFileSync } from "node:fs"
const [file, png] = process.argv.slice(2); if (!file) { console.log("usage: node check.mjs page.html [picture.png]"); process.exit(2) }
const html = readFileSync(file, "utf8"), wrong = [], CDP = process.env.CDP_URL || "http://172.17.0.1:9223"
const outside = [...html.matchAll(/(?:src|href)\s*=\s*["'](https?:\/\/[^"']+)|url\(\s*["']?(https?:\/\/[^"')]+)|@import\s+["'](https?:\/\/[^"']+)/gi)].filter((m) => !/^<a\b/i.test(html.slice(html.lastIndexOf("<", m.index), m.index))).map((m) => new URL(m[1] || m[2] || m[3]).hostname)
if (outside.length) wrong.push(`loads from the internet (${[...new Set(outside)].join(", ")}): put everything into the file, use the fonts of the device`)
if (!/<meta[^>]+viewport/i.test(html)) wrong.push('<meta name="viewport" content="width=device-width, initial-scale=1"> is missing')
let ws, id = 0; const wait = new Map()
const call = (method, params = {}, sessionId) => new Promise((ok, no) => { const i = ++id; wait.set(i, [ok, no]); ws.send(JSON.stringify({ id: i, method, params, sessionId })); setTimeout(() => wait.delete(i) && no(new Error(`${method}: no answer`)), 20000) })
let ctx
try {
  const u = new URL((await (await fetch(`${CDP}/json/version`)).json()).webSocketDebuggerUrl); u.host = new URL(CDP).host
  ws = new WebSocket(u); await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error("browser not reachable")) })
  ws.onmessage = (e) => { const d = JSON.parse(e.data), w = wait.get(d.id); if (w) { wait.delete(d.id); d.error ? w[1](new Error(d.error.message)) : w[0](d.result) } }
  ctx = (await call("Target.createBrowserContext", { disposeOnDetach: true })).browserContextId
  const { targetId } = await call("Target.createTarget", { url: "about:blank", browserContextId: ctx }), { sessionId: s } = await call("Target.attachToTarget", { targetId, flatten: true })
  await call("Network.enable", {}, s); await call("Network.setBlockedURLs", { urls: ["*://*/*"] }, s); await call("Emulation.setScriptExecutionDisabled", { value: true }, s)
  await call("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true }, s); await call("Page.enable", {}, s)
  const { frameTree } = await call("Page.getFrameTree", {}, s); await call("Page.setDocumentContent", { frameId: frameTree.frame.id, html }, s); await new Promise((r) => setTimeout(r, 900))
  await call("Emulation.setScriptExecutionDisabled", { value: false }, s)
  const look = () => {
    const out = [], W = document.documentElement.clientWidth, seen = (e) => { const c = getComputedStyle(e), r = e.getBoundingClientRect(); return c.visibility !== "hidden" && c.display !== "none" && +c.opacity > 0.05 && r.width > 0 && r.height > 0 }, say = (e) => (e.textContent || "").trim().replace(/\s+/g, " ").slice(0, 40)
    if (document.documentElement.scrollWidth > W + 2) { const e = [...document.body.querySelectorAll("*")].filter((e) => seen(e) && e.getBoundingClientRect().right > W + 2)[0]; out.push(`wider than the screen (${document.documentElement.scrollWidth} instead of ${W} px)${e ? `, starting with "${say(e)}"` : ""}`) }
    for (const e of document.querySelectorAll("*")) { const c = getComputedStyle(e); if (/(auto|scroll|hidden)/.test(c.overflowX) && e.scrollWidth > e.clientWidth + 4 && e.clientWidth > 60 && seen(e)) { out.push(`cut off at the side: "${say(e)}" (${e.scrollWidth} px in ${e.clientWidth} px)`); break } }
    const T = [], w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n
    while ((n = w.nextNode())) { if (!n.data.trim() || !seen(n.parentElement) || n.parentElement.closest("details:not([open])")) continue; const r = document.createRange(); r.selectNodeContents(n); for (const b of r.getClientRects()) if (b.width > 3 && b.height > 3) T.push([b, n.data.trim().slice(0, 24), n.parentElement, parseFloat(getComputedStyle(n.parentElement).fontSize) * (n.parentElement.ownerSVGElement ? n.parentElement.getScreenCTM().a : 1)]) }
    const pairs = new Set(); for (let i = 0; i < T.length; i++) for (let j = i + 1; j < T.length && pairs.size < 4; j++) { const [a, x, p] = T[i], [b, y, q] = T[j]; if (p === q) continue; const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left), oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top); if (ox > 4 && oy > Math.min(a.height, b.height) * 0.35) pairs.add(`"${x}" and "${y}"`) }
    if (pairs.size) out.push(`texts lie on top of each other: ${[...pairs].join("; ")}`)
    const small = T.filter((t) => t[3] < 10.5); if (small.length) out.push(`${small.length} texts are too small to read (${small[0][3].toFixed(0)} px, e.g. "${small[0][1]}"): at least 12 px, inside a picture count the shrinking`)
    const side = [...document.querySelectorAll("svg text")].filter((t) => { const r = t.getBoundingClientRect(), s = t.ownerSVGElement.getBoundingClientRect(); return r.width && (r.left < s.left - 2 || r.right > s.right + 2) }); if (side.length) out.push(`labels are cut off at the edge of the chart: "${say(side[0])}"`)
    const gone = [...document.body.querySelectorAll("*")].filter((e) => { const c = getComputedStyle(e); return (+c.opacity < 0.05 || (/\bwidth:\s*0(?:%|px)?\b/.test(e.getAttribute("style") || ""))) && !e.closest("svg defs") && (e.textContent.trim() || /bar|fill/i.test(e.className?.baseVal ?? e.className)) }); if (gone.length) out.push(`${gone.length} parts stay invisible without scripts (e.g. ${gone[0].className?.baseVal ?? gone[0].className ?? gone[0].tagName}): write the final state into the page`)
    const js = [...document.scripts].filter((x) => !/json|template/i.test(x.type)).map((x) => x.textContent).join("\n")
    if (js.trim()) {
      const named = (e) => [e.id, ...e.classList].filter(Boolean).some((k) => new RegExp(`["'\`#.]${k.replace(/[^\w-]/g, "")}["'\`\\s]`).test(js)), empty = [...document.body.querySelectorAll("*")].filter((e) => !/^(SCRIPT|STYLE|INPUT|IMG|BR|HR|PATH|LINE|RECT|CIRCLE|USE)$/i.test(e.tagName) && !e.children.length && !e.textContent.trim() && named(e))
      if (empty.length) out.push(`${empty.length} parts are only filled by a script and stay EMPTY on the iPhone (${empty.slice(0, 4).map((e) => e.id || e.className?.baseVal || e.className || e.tagName).join(", ")}): write the finished content into the page, draw charts as <svg>`)
      if (document.querySelector("button, [onclick]")) out.push("buttons need a script and do nothing on the iPhone: leave them out, or use <details> to open and <input type=checkbox> to tick")
    }
    const boxed = [...document.querySelectorAll("li, label")].filter((e) => { const c = getComputedStyle(e); return parseFloat(c.borderTopLeftRadius) > 3 && (["Top", "Right", "Bottom", "Left"].every((k) => parseFloat(c[`border${k}Width`]) > 0) || !/, 0\)$|transparent/.test(c.backgroundColor)) })
    if (boxed.length > 6) out.push(`${boxed.length} list entries each sit in their own box: remove frame, background and rounding, use only a thin line between them (border-bottom:1px solid var(--grid))`)
    const ticks = document.querySelectorAll("input[type=checkbox]").length; if (ticks > 36) out.push(`${ticks} entries are too many: merge what belongs together and drop the self-evident, at most about 30`)
    const h1 = document.querySelector("h1"), pic = document.querySelector("svg.dg, table, ul, ol")
    if (!h1) out.push("no <h1>: the statement has to be the headline"); else if (pic && h1.getBoundingClientRect().top > pic.getBoundingClientRect().top) out.push("the headline stands below the chart or list: statement first, then the chart")
    if (document.querySelector("canvas")) out.push("<canvas> stays empty without scripts: draw the chart as <svg>")
    if (document.body.innerText.trim().length < 20 && !document.querySelector("svg *")) out.push("almost empty without scripts")
    const light = (c) => { const m = c.match(/[\d.]+/g)?.map(Number); return m ? m.slice(0, 3).map((v) => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0) : null }
    const pale = T.filter(([, , e]) => { if (e.ownerSVGElement) return false; let b = e, bg; while (b && (!(bg = getComputedStyle(b).backgroundColor) || /, 0\)$|transparent/.test(bg)) && getComputedStyle(b).backgroundImage === "none") b = b.parentElement; if (!b || getComputedStyle(b).backgroundImage !== "none" || /rgba/.test(bg)) return false; const x = light(getComputedStyle(e).color), y = light(bg); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05) < 3 }); if (pale.length) out.push(`${pale.length} texts are too pale, e.g. "${pale[0][1]}"`)
    return JSON.stringify({ out, h: Math.min(document.documentElement.scrollHeight, 6000) })
  }
  for (const mode of /prefers-color-scheme|light-dark\(/.test(html) ? ["light", "dark"] : ["light"]) {
  await call("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true }, s); await call("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: mode }] }, s); await new Promise((r) => setTimeout(r, 250))
  const r = JSON.parse((await call("Runtime.evaluate", { expression: `(${look})()`, returnByValue: true }, s)).result.value); wrong.push(...r.out.filter((x) => !wrong.includes(x)).map((x) => mode === "dark" ? `in dark mode: ${x}` : x))
  if (png) { await call("Emulation.setDeviceMetricsOverride", { width: 390, height: Math.max(r.h, 200), deviceScaleFactor: 2, mobile: true }, s); writeFileSync(mode === "dark" ? png.replace(/\.png$/, "") + "-dark.png" : png, Buffer.from((await call("Page.captureScreenshot", { format: "png", captureBeyondViewport: true }, s)).data, "base64")) } }
} catch (e) { console.log(`The browser check did not work (${e.message}). Check the page by reading it once more.`) } finally { if (ctx) await call("Target.disposeBrowserContext", { browserContextId: ctx }).catch(() => {}); ws?.close() }
console.log(wrong.length ? "TO FIX:\n- " + wrong.join("\n- ") : "The page is fine."); if (png) console.log("picture:", png); process.exit(wrong.length ? 1 : 0)
