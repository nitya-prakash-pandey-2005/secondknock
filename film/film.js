/*
 * The film as a function of time: `seek(seconds)` draws exactly that moment, so every picture can
 * be made again. The times come from build/timing.js, which sound.py writes for picture and sound.
 */
const { scenes: SCENES, length: LENGTH, wave: WAVE } = window.TIMING;

const $ = (query, from = document) => from.querySelector(query);
const $$ = (query, from = document) => [...from.querySelectorAll(query)];
const clamp = (x, low = 0, high = 1) => Math.min(high, Math.max(low, x));
const out = (x) => 1 - (1 - x) ** 3;
const swing = (x) => (x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2);
const back = (x) => 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2;
const line = (x) => x;
/** From 0 to 1, starting at `from`. */
const go = (t, from, seconds = 0.45, ease = out) => ease(clamp((t - from) / seconds));
const mix = (a, b, share) => a + (b - a) * share;

function put(el, { x = 0, y = 0, s = 1, r = 0, o } = {}) {
  el.style.transform = `translate(${x}px, ${y}px) rotate(${r}deg) scale(${s})`;
  if (o !== undefined) el.style.opacity = o;
}
const show = (el, visible) => (el.style.visibility = visible ? "visible" : "hidden");

/** `|` starts a new row, `*` makes the rest of a row gold and `~` green. Every word gets its own mask. */
function splitWords(h1) {
  const rows = h1.innerHTML.split("|").map((row) => {
    const holder = document.createElement("div");
    holder.innerHTML = row.trim();
    let tone = "";
    const words = [...holder.childNodes].flatMap((node) =>
      node.nodeType === 3
        ? node.data.split(/\s+/).filter(Boolean).map((word) => {
            const mark = { "*": "gold", "~": "brand" }[word[0]];
            if (mark) tone = mark;
            const rest = mark ? word.slice(1) : word;
            return rest ? `<span class="w ${tone}"><i>${rest}</i></span>` : "";
          })
        : [`<span class="w ${tone}"><i>${node.outerHTML}</i></span>`],
    );
    return `<span class="row">${words.filter(Boolean).join(" ")}</span>`;
  });
  h1.innerHTML = rows.join("");
}

function rise(h1, t, at, step = 0.07, until = Infinity) {
  $$(".w i", h1).forEach((word, n) => {
    const y = 112 * (1 - go(t, at + n * step, 0.42)) - 112 * go(t, until + n * 0.02, 0.25, (x) => x ** 3);
    word.style.transform = `translateY(${y}%)`;
  });
}
/** Each word at its own time. */
const riseAt = (h1, t, times) =>
  $$(".w i", h1).forEach((word, n) => (word.style.transform = `translateY(${112 * (1 - go(t, times[n], 0.16))}%)`));

function slam(el, t, at, r = -7) {
  const p = go(t, at - 0.1, 0.12, (x) => x * x);
  put(el, { s: mix(2.7, 1, p), r, o: t < at - 0.1 ? 0 : mix(0.2, 1, p) });
}
/** The camera shakes after a hit. */
const hit = (t, times, size = 9) =>
  times.reduce((sum, at) => sum + (t > at ? size * Math.exp(-(t - at) * 14) * Math.cos((t - at) * 70) : 0), 0);
const appear = (el, t, at) => put(el, { s: mix(0.7, 1, go(t, at, 0.3, back)), y: 24 * (1 - go(t, at, 0.3)), o: go(t, at, 0.14, line) });
const drift = (cam, t, length, more = 0.035, y = 0) => put(cam, { s: 1 + (more * t) / length, y });

// --- The doorway ---------------------------------------------------------------------------

function doorway(section, isMorning) {
  const wall = isMorning ? "#ffc247" : "#006f44";
  let flowers = "";
  for (let n = 0; n <= 30; n++) {
    const x = 1140 + n * 18, y = 118 + 40 * Math.abs(Math.sin((n / 30) * Math.PI * 3));
    flowers += `<circle cx="${x}" cy="${y}" r="17" fill="${n % 2 ? "#ff8a1f" : "#ffc233"}"/><circle cx="${x}" cy="${y}" r="8" fill="${n % 2 ? "#e86a0a" : "#ff9f1f"}"/>`;
    if (n % 10 === 0) for (let d = 1; d < 6; d++) flowers += `<circle cx="${x}" cy="${118 + d * 26}" r="13" fill="${d % 2 ? "#ffc233" : "#ff8a1f"}"/>`;
  }
  section.style.background = wall;
  section.innerHTML = `<div class="cam">
    ${isMorning ? '<svg viewBox="0 0 1920 1080" style="inset:0"><g class="sun"></g></svg>' : ""}
    <div class="floor" style="background:${isMorning ? "linear-gradient(#e89a1c,#c97a0c)" : "linear-gradient(#005b37,#004528)"}"></div>
    <div class="frame"></div>
    <div class="inside"><svg viewBox="0 0 496 800" style="inset:0">
      <rect x="40" y="90" width="150" height="190" fill="#fff6de"/><path d="M115 90 V280 M40 185 H190" stroke="#e9b95a" stroke-width="8"/>
      <rect y="700" width="496" height="100" fill="#d98a3a"/>
      <g class="meera">
        <path d="M150 330 Q120 190 250 184 Q380 190 352 330 L372 520 Q330 560 250 556 Q170 560 128 520z" fill="#20151f"/>
        <path d="M112 800 Q108 520 186 462 L314 462 Q392 520 388 800z" fill="#567300"/>
        <path d="M186 462 Q210 640 330 800 H388 Q392 520 314 462z" fill="#ff8a1f"/>
        <path d="M212 400 H288 V470 Q250 510 212 470z" fill="#a8683a"/>
        <path d="M172 300 Q172 214 250 214 Q328 214 328 300 L322 360 Q310 432 250 436 Q190 432 178 360z" fill="#c98a56"/>
        <path d="M166 310 Q180 222 262 208 Q236 272 166 310z" fill="#20151f"/><path d="M334 310 Q326 236 256 208 Q276 280 334 310z" fill="#20151f"/>
        <g stroke="#20151f" stroke-width="7" stroke-linecap="round" fill="none"><path d="M196 306 Q210 296 226 304"/><path d="M274 304 Q290 296 304 306"/><path class="smile" d="M218 384 Q250 412 282 384" stroke="#7d2f1c"/></g>
        <circle cx="212" cy="330" r="8" fill="#20151f"/><circle cx="288" cy="330" r="8" fill="#20151f"/><circle cx="250" cy="262" r="6" fill="#d9481c"/>
        <circle cx="172" cy="372" r="8" fill="#ffc233"/><circle cx="328" cy="372" r="8" fill="#ffc233"/>
        <g class="arms"><path d="M150 520 Q90 610 170 668 L262 660" stroke="#567300" stroke-width="58" stroke-linecap="round" fill="none"/><path d="M350 520 Q420 610 350 668 L292 662" stroke="#ff8a1f" stroke-width="58" stroke-linecap="round" fill="none"/><circle cx="262" cy="660" r="30" fill="#c98a56"/><circle cx="300" cy="664" r="30" fill="#c98a56"/></g>
      </g></svg></div>
    <div class="hinge"><div class="leaf"><svg viewBox="0 0 496 800" style="inset:0">
      <g fill="none" stroke="#165536" stroke-width="7"><rect x="46" y="56" width="182" height="270"/><rect x="268" y="56" width="182" height="270"/><rect x="46" y="430" width="182" height="310"/><rect x="268" y="430" width="182" height="310"/></g>
      <rect x="174" y="354" width="148" height="50" rx="4" fill="#ffb224"/><text x="248" y="391" font-family="Head" font-size="36" text-anchor="middle" fill="#031c0f">302</text>
      <circle cx="464" cy="390" r="17" fill="#ffb224"/><rect x="456" y="418" width="16" height="30" rx="8" fill="#ffb224"/></svg></div></div>
    <svg viewBox="0 0 1920 1080" style="inset:0">
      ${flowers}
      <g class="arcs" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round"><path d="M1472 356 Q1444 414 1466 476"/><path d="M1432 330 Q1388 414 1424 502"/><path d="M1392 304 Q1332 414 1382 528"/></g>
      <g class="parcel"><g transform="translate(1000 800)"><path d="M0 34 L150 0 L286 30 L136 70z" fill="#e2ad6b"/><path d="M0 34 L136 70 V196 L0 156z" fill="#b97a37"/><path d="M286 30 L136 70 V196 L286 150z" fill="#cf9048"/>
        <path d="M66 18 L206 52 V96 L180 104 V60 L42 25z" fill="#f4dfb5"/><path d="M166 104 L262 77 V126 L166 155z" fill="#fff"/><path d="M178 112 V142 M186 110 V140 M196 107 V137 M202 105 V135 M214 102 V132 M220 100 V130 M232 97 V127 M242 94 V124" stroke="#031c0f" stroke-width="4"/></g></g>
      <g class="arm"><path d="M2700 900 L2700 700 L1716 404 Q1676 396 1662 432 L1650 470 Q1644 502 1676 514z" fill="#ffb224" ${isMorning ? 'style="fill:#006f44"' : ""}/>
        <path d="M1716 404 Q1676 396 1662 432 L1650 470 Q1644 502 1676 514 L1712 526 L1752 416z" fill="${isMorning ? "#00472a" : "#e8860c"}"/>
        <path d="M1674 412 L1600 372 Q1556 350 1540 384 L1524 424 Q1512 462 1550 476 L1654 508z" fill="#8d5524"/>
        <path d="M1540 384 Q1522 388 1520 406 Q1504 410 1508 432 Q1500 446 1514 458 Q1520 478 1550 476" fill="#7a481d"/>
        <path d="M1540 408 L1580 420 M1532 432 L1574 444 M1536 456 L1566 464" stroke="#5f3714" stroke-width="5" stroke-linecap="round"/></g>
    </svg>
    <h1 style="left:96px;top:96px;font-size:262px;${isMorning ? "color:var(--ink)" : ""}">Knock|knock.|${isMorning ? "~Hello!" : "*No one."}</h1>
    ${isMorning ? "" : '<div class="slip" style="left:1130px;top:420px;width:640px;padding:40px 46px 46px"><span>Friday, 4:10 pm, Andheri East</span><strong style="font-size:84px">Delivery failed</strong><span>Nobody was home. Cash on delivery.</span></div>'}
    <p class="cap" style="${isMorning ? "color:var(--ink)" : ""}">${isMorning ? "Saturday morning. The same door." : "Friday, ten past four. Andheri, Mumbai."}</p></div>`;
}

function knocking(el, t, hits, leave) {
  const near = Math.max(0, ...hits.map((at) => Math.exp(-(((t - at) / 0.065) ** 2))));
  put($(".arm", el), { x: 78 * (1 - near) + 900 * (1 - go(t, 0, 0.4)) + 900 * go(t, leave, 0.5, (x) => x * x), y: -16 * (1 - near) });
  const last = hits.filter((at) => at <= t).at(-1);
  $$(".arcs path", el).forEach((arc, n) => {
    const age = last === undefined ? 9 : t - last - n * 0.05;
    arc.style.opacity = age < 0 ? 0 : (1 - n * 0.28) * Math.exp(-age * 5);
  });
}

// --- The scenes ----------------------------------------------------------------------------

const DRAW = {
  door(el, t, c, l, length) {
    const hits = [c.k1, c.k2, c.k3, c.k4, c.k5, c.k6];
    knocking(el, t, hits, c.no - 0.35);
    riseAt($("h1", el), t, [c.k1 - 0.04, c.k2 - 0.04, c.no, c.no + 0.12]);
    put($(".cap", el), { y: 20 * (1 - go(t, l[0].from)), o: go(t, l[0].from) });
    const slip = $(".slip", el);
    put(slip, { y: 700 * (1 - go(t, c.stamp - 0.28, 0.3, back)), r: mix(9, -5, go(t, c.stamp - 0.28, 0.3)), o: t > c.stamp - 0.3 ? 1 : 0 });
    put($(".cam", el), { s: 1 + (0.045 * t) / length, x: hit(t, hits, 5), y: hit(t, [c.no, c.stamp], 12) });
  },

  oldway(el, t, c, l, length) {
    rise($("h1", el), t, 0.15);
    put($("#agent-body", el), { y: 260 * (1 - go(t, 0, 0.6)) });
    $("#agent-head", el).style.transform = `translateY(${4 * Math.sin(t * 2.2) + 14 * go(t, c.s2, 0.5)}px)`;
    $("#agent-eyes", el).style.transform = `translateY(${566 * (1 - (t % 2.7 < 0.12 ? 0.1 : 1))}px) scaleY(${t % 2.7 < 0.12 ? 0.1 : 1})`;
    [c.s1, c.s2].forEach((at, n) => {
      const card = $$(".call", el)[n];
      put(card, { x: 1100 * (1 - go(t, n ? at - 0.5 : c.row, 0.45)), r: n ? 1 : -1 });
      slam($(".stamp", card), t, at, n ? 5 : -6);
    });
    slam($("#tomorrow", el), t, c.s3, -5);
    put($(".cam", el), { s: 1 + (0.03 * t) / length, y: hit(t, [c.s1, c.s2, c.s3], 12) });
  },

  doors(el, t, c, l, length) {
    const h1 = $("h1", el);
    rise(h1, t, 0.15);
    $$(".grid i", el).forEach((door, n) => {
      const row = Math.floor(n / 10), column = n % 10;
      door.style.transform = `scale(${go(t, c.wave + (row + column) * 0.045, 0.3, back)})`;
      door.firstChild.style.opacity = LIT.has(n) ? go(t, c.lit + ORDER.get(n) * 0.028, 0.12, line) : 0;
    });
    $("#lit-count", el).textContent = Math.round(35 * clamp((t - c.lit) / (35 * 0.028)));
    const x = mix(1960, 800, go(t, c.van, length - c.van, line));
    put($("#van", el), { x, y: Math.sin(t * 30) * 1.5 });
    $$(".wheel", el).forEach((wheel) => {
      wheel.style.transformBox = "fill-box";
      wheel.style.transformOrigin = "center";
      wheel.style.transform = `rotate(${x * 1.6}deg)`;
    });
    put($("#back", el), { y: 20 * (1 - go(t, l[1].from)), o: go(t, l[1].from) });
    drift($(".cam", el), t, length, 0.02);
  },

  second(el, t, c, l, length) {
    const hits = [c.k1, c.k2];
    rise($("h1", el), t, c.title - 0.12, 0.1);
    const buzz = hit(t, hits, 16);
    const phone = $(".phone", el);
    put(phone, { x: buzz, y: 1000 * (1 - go(t, 0, 0.45)), r: 7 + buzz * 0.12 });
    put($(".note", el), { y: -60 * (1 - go(t, c.note, 0.4, back)), s: mix(0.85, 1, go(t, c.note, 0.4, back)), o: go(t, c.note, 0.15, line) });
    $("#waves", el).innerHTML = hits.map((at) => {
      const p = clamp((t - at) / 1.1);
      return p > 0 && p < 1 ? `<ellipse cx="1420" cy="600" rx="${300 + 900 * out(p)}" ry="${480 + 800 * out(p)}" fill="none" stroke="#fff" stroke-width="${14 * (1 - p)}" opacity="${0.8 * (1 - p)}"/>` : "";
    }).join("");
    put($(".cam", el), { s: 1 + (0.03 * t) / length, y: hit(t, [c.title], 14) });
  },

  chat(el, t, c, l, length) {
    const [a, b] = $$("h1", el), swap = l[2].from - 0.1;
    rise(a, t, 0.1, 0.07, swap - 0.15);
    rise(b, t, swap + 0.12);
    const bubbles = $$(".bubble", el);
    [c.ask, c.me, c.echo, c.yes, c.ok].forEach((at, n) => appear(bubbles[n], t, at));
    put($(".said", el), { y: 220 * (1 - go(t, c.read, 0.4, back)), o: t > c.read ? 1 : 0 });
    put($(".read svg", el), { x: -40 * (1 - go(t, c.echo - 0.25, 0.3)), o: go(t, c.echo - 0.25, 0.2, line) });
    put($(".got", el), { x: -50 * (1 - go(t, c.echo, 0.35, back)), o: go(t, c.echo, 0.12, line) });
    slam($("#booked", el), t, c.ok, -8);
    put($(".phone", el), { y: 1100 * (1 - go(t, 0, 0.4)), r: 2.5 });
    put($(".cam", el), { s: 1 + (0.03 * t) / length, y: hit(t, [c.ok], 9) });
  },

  one(el, t, c, l, length) {
    rise($("h1", el), t, c.send, 0.14);
    const fly = go(t, c.book - 0.45, 0.45, swing);
    const haan = $("#haan", el);
    put(haan, { x: 760 * fly, y: 40 * fly, s: mix(go(t, 0, 0.35, back), 0.2, fly), o: 1 - go(t, c.book - 0.08, 0.1, line) });
    const proof = $("#proof", el), rows = $$("p", proof);
    put(proof, { s: mix(1.35, 1, go(t, c.book - 0.12, 0.16)), o: go(t, c.book - 0.12, 0.08, line), r: 1.5 });
    [c.lost + 0.1, c.again + 0.45, c.proof - 0.75].forEach((at, n) => put(rows[n], { x: 40 * (1 - go(t, at)), o: go(t, at, 0.2, line) }));
    slam($(".stamp", proof), t, c.proof, -8);
    const left = $(".left", el), open = l[1].from - 0.25;
    left.style.transform = `translateX(${-1000 * (1 - go(t, open, 0.45))}px)`;
    rise($("h1", left), t, open + 0.2);
    put($("#first", el), { y: 700 * (1 - go(t, open + 0.3, 0.4, back)), r: -3 });
    put($("#twice", el), { y: 700 * (1 - go(t, c.again + 0.1, 0.4, back)), r: 4 });
    slam($("#twice .stamp", el), t, c.twice, -7);
    put($(".cam", el), { y: hit(t, [c.book, c.twice, c.proof], 9) });
  },

  call(el, t, c, l) {
    const isUp = t >= c.up;
    rise($("h1", el), t, 0.1, 0.09, c.up - 0.1);
    const talk = l.slice(1), now = talk.findLast((x) => t >= x.from - 0.08);
    const words = $(".words", el);
    if (now && now.id !== words.dataset.id) {
      words.dataset.id = now.id;
      words.innerHTML = `<p></p><small></small>`;
      $("p", words).innerHTML = now.text.split(" ").map((w) => `<span>${w} </span>`).join("");
      $("small", words).textContent = now.sub;
      words.className = `words ${now.who === "customer" ? "gold" : ""}`;
    }
    show(words, isUp && !!now);
    if (now) {
      const spans = $$("span", words), part = (now.to - now.from) / spans.length;
      spans.forEach((word, n) => (word.style.opacity = 0.28 + 0.72 * go(t, now.from + n * part - 0.05, 0.12, line)));
      $("small", words).style.opacity = 0.85 * go(t, now.from, 0.3);
    }
    $("#call-state", el).textContent = !isUp ? "Incoming call" : `0:${String(Math.floor(t - c.up)).padStart(2, "0")}`;
    const isRinging = t > c.ring && !isUp;
    put($(".phone", el), { y: 1100 * (1 - go(t, 0, 0.45)), x: isRinging ? 5 * Math.sin(t * 90) * Math.sign(Math.sin(t * 9)) : 0, r: -3 });
    const buttons = $$("#call-buttons i", el);
    buttons[1].style.display = isUp ? "none" : "block";
    buttons[1].style.transform = `scale(${isRinging ? 1 + 0.08 * Math.sin(t * 14) : 1})`;
    const loud = WAVE[Math.floor(t * 60)] ?? 0;
    $("#call-rings", el).innerHTML = [0, 1, 2].map((n) => {
      const p = isUp ? loud * (0.5 + n * 0.3) : ((t * 1.2 + n / 3) % 1) * (t > c.ring ? 1 : 0);
      return `<circle cx="150" cy="150" r="${74 + 90 * p}" opacity="${isUp ? 0.9 - n * 0.28 : 1 - p}"/>`;
    }).join("");
    // The real loudness of the voice you hear, running from right to left.
    const paint = $("canvas", el).getContext("2d");
    paint.clearRect(0, 0, 1920, 1080);
    const isCustomer = now?.who === "customer";
    for (let x = 0; x < 64; x++) {
      const at = t - (63 - x) / 60;
      const value = at < c.up ? 0 : Math.max(0, ...WAVE.slice(Math.max(0, Math.floor(at * 60) - 1), Math.floor(at * 60) + 2));
      const high = 8 + 210 * value ** 0.8;
      paint.fillStyle = isCustomer ? "#ffb224" : "#4ead7b";
      paint.globalAlpha = 0.25 + (0.75 * x) / 63;
      paint.fillRect(800 + x * 16.4, 830 - high / 2, 9, high);
    }
  },

  pincode(el, t, c, l, length) {
    rise($("h1", el), t, 0.15);
    put($("#label", el), { y: 900 * (1 - go(t, c.card, 0.45, back)), r: -2.5 });
    slam($("#unserved", el), t, c.bad, 8);
    if (t > c.flap + 0.6) $("#unserved", el).style.opacity = 1 - go(t, c.flap + 0.6, 0.2, line);
    const isDone = t > c.ok;
    $$(".flap", el).forEach((flap, n) => {
      const from = c.flap + n * 0.1, old = "400001"[n], fresh = "400069"[n];
      const isRolling = t > from && t < from + 0.5 && old !== fresh;
      flap.textContent = isRolling ? (Math.floor(t * 24) + n * 3) % 10 : t >= from + 0.5 ? fresh : old;
      flap.style.background = isDone && n > 3 ? "#ffb224" : t > c.bad && t <= from && n > 3 ? "#d9481c" : "#031c0f";
      flap.style.color = isDone && n > 3 ? "#031c0f" : "#fff";
    });
    const bubbles = $$(".bubble", el);
    [c.bad + 0.25, c.flap, c.ok].forEach((at, n) => appear(bubbles[n], t, at));
    put($(".cam", el), { s: 1 + (0.025 * t) / length, y: hit(t, [c.bad], 12) });
  },

  rules(el, t, c, l) {
    const pages = $$(".page", el), starts = [0, c.refund, c.mask];
    pages.forEach((page, n) => {
      const p = n ? go(t, starts[n] - 0.05, 0.22) : 1;
      page.style.clipPath = `inset(0 0 0 ${100 * (1 - p)}%)`;
      $$("h1", page).forEach((h1, k) => rise(h1, t, starts[n] + 0.06 + k * 0.35));
      $$(".bubble", page).forEach((bubble, k) => appear(bubble, t, starts[n] + 0.3 + k * 0.55));
    });
    const bar = $(".mask b", el), p = go(t, c.bars, 0.16);
    bar.style.clipPath = `inset(0 ${100 * (1 - p)}% 0 0)`;
    pages.forEach((page, n) => (page.style.transform = `translateY(${hit(t, [starts[n] + 0.08, n === 2 ? c.bars : -9], 10)}px)`));
  },

  desk(el, t, c, l, length) {
    const [a, b] = $$("h1", el), swap = l[1].from - 0.1;
    rise(a, t, 0.25, 0.06, swap - 0.2);
    rise(b, t, swap + 0.1, 0.16);
    const enter = go(t, 0, 0.8), first = go(t, c.take - 0.2, 0.7, swing), then = go(t, c.receipt - 0.5, 0.9, swing);
    // In the picture's own coordinates: the button, then the receipt.
    const spots = [[1059, 227], [1340, 607]];
    const s = 1 + 0.35 * first + 0.35 * then;
    const x = mix(780, mix(spots[0][0], spots[1][0], then), first), y = mix(509, mix(spots[0][1], spots[1][1], then), first);
    const win = $(".window", el);
    win.style.transformOrigin = "0 0";
    win.style.transform = `translate(${mix(780, mix(780, 1130, then), first) - x * s}px, ${mix(0, 330 - y * s, first) + 700 * (1 - enter)}px) rotateX(${24 * (1 - enter)}deg) scale(${s})`;
    const take = $("#ring-take", el), receipt = $("#ring-receipt", el);
    const place = (ring, left, top, width, height, at, end) => {
      Object.assign(ring.style, { left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px` });
      put(ring, { s: mix(1.25, 1, go(t, at, 0.25)), o: go(t, at, 0.12, line) * (1 - go(t, end, 0.2, line)) });
    };
    place(take, 980, 194, 158, 66, c.take + 0.25, c.receipt - 0.3);
    place(receipt, 1168, 476, 344, 262, c.receipt + 0.35, 99);
    put($("#cursor", el), { x: mix(1500, 1085, first), y: mix(800, 229, first), s: t > c.take + 0.25 && t < c.take + 0.4 ? 0.8 : 1, o: first * (1 - go(t, c.receipt - 0.4, 0.2, line)) });
  },

  numbers(el, t, c, l) {
    const [a, b, z] = ["#na", "#nb", "#nc"].map((id) => $(id, el));
    const part = t < c.b ? 0 : t < c.c ? 1 : 2;
    [a, b, z].forEach((box, n) => show(box, n === part));
    const count = (box, at, value) => {
      $(".count", box).textContent = Math.round(value * go(t, at, 0.9));
      put($(".count", box), { s: mix(1.25, 1, go(t, at, 0.35)), o: go(t, at, 0.1, line) });
      put($(".of", box), { x: -40 * (1 - go(t, at + 0.35)), o: go(t, at + 0.35) });
      put($(".what", box), { x: -40 * (1 - go(t, at + 0.55)), o: go(t, at + 0.55) });
    };
    count(a, c.a, 279);
    count(b, c.b, 216);
    const fill = (box, at, all, right, colour) => {
      const share = go(t, at, 1.3, line) * all;
      $$(".cells i", box).forEach((cell, n) => {
        cell.style.background = n < Math.min(share, right) ? colour : "transparent";
        cell.style.boxShadow = `inset 0 0 0 3px ${n < share ? colour : "#10442b"}`;
      });
    };
    fill(a, c.a, 279, 279, "#fff");
    fill(b, c.b, 296, 216, "#ffb224");
    $("#both", el).style.opacity = go(t, c.both, 0.2, line);
    rise($("h1", z), t, c.c);
    slam($("#zero", el), t, c.zero, 6);
    put($(".cam", el), { y: hit(t, [c.a, c.b, c.zero], 12) });
  },

  crash(el, t, c, l, length) {
    const [a, b] = $$("h1", el);
    rise(a, t, 0.1, 0.09, c.ok - 0.3);
    rise(b, t, c.ok);
    const cuts = 10, every = (c.cutEnd - c.cut) / 9, n = Math.floor((t - c.cut) / every), age = (t - c.cut) - n * every;
    const isCut = n >= 0 && n < cuts;
    $$(".step", el).forEach((step, k) => {
      const enter = go(t, 0.15 + k * 0.08, 0.35, back), fixed = go(t, c.ok + k * 0.07, 0.2, line);
      put(step, { y: 260 * (1 - enter) });
      const isHere = isCut && Math.floor(n / 2) === k && age < 0.22;
      step.style.borderColor = fixed > 0.5 ? "#a9d043" : isHere ? "#ffb224" : "#10442b";
      step.style.background = fixed > 0.5 ? "#567300" : isHere ? "#3a2606" : "#031c0f";
      $("svg", step).style.opacity = fixed;
    });
    const bolt = $(".bolt", el), k = clamp(n, 0, cuts - 1);
    bolt.style.left = `${96 + Math.floor(k / 2) * 350 + (k % 2 ? 270 : -10)}px`;
    bolt.style.opacity = isCut && age < 0.24 ? 1 : 0;
    el.dataset.dark = isCut && age < 0.05 ? 0.75 : isCut && age < 0.1 ? 0.35 : 0;
    put($(".cam", el), { s: 1 + (0.02 * t) / length, y: hit(t, [c.ok], 12), x: isCut ? 7 * Math.exp(-age * 20) : 0 });
  },

  home(el, t, c, l, length) {
    const hits = [c.k1, c.k2, c.k3, c.k4];
    knocking(el, t, hits, c.k4 + 0.3);
    riseAt($("h1", el), t, [c.k1 - 0.04, c.k2 - 0.04, c.open + 0.55]);
    const p = go(t, c.open, 1.1, swing);
    $(".leaf", el).style.transform = `rotateY(${81 * p}deg)`;
    $(".leaf", el).style.filter = `brightness(${1 - 0.45 * p})`;
    put($(".meera", el), { x: 44 + 90 * (1 - go(t, c.open + 0.2, 0.7)) });
    // The parcel goes from the floor into her hands.
    const take = go(t, c.take, 0.7, swing);
    put($(".parcel", el), { x: 335 * take, y: -58 * take - 90 * Math.sin(Math.PI * take) });
    $(".sun", el).innerHTML = Array.from({ length: 18 }, (_, n) => {
      const angle = (n / 18) * 360 + t * 3;
      return `<path d="M1410 520 L1330 -1100 L1490 -1100z" fill="#ffd67a" opacity="${0.55 * p}" transform="rotate(${angle} 1410 520)"/>`;
    }).join("");
    put($(".cap", el), { y: 20 * (1 - go(t, l[0].from)), o: go(t, l[0].from) });
    put($(".cam", el), { s: 1 + (0.05 * t) / length, x: hit(t, hits, 5) });
  },

  end(el, t, c, l, length) {
    const mark = $(".mark", el);
    put(mark, { s: go(t, 0, 0.3, back) + hit(t, [c.k1, c.k2], 0.09) });
    // The logo's tick is two knocks: the first one pale, the second one lands.
    const [first, second] = mark.querySelectorAll(".knock");
    first.style.opacity = go(t, c.k1 - 0.04, 0.08);
    second.style.opacity = go(t, c.k2 - 0.05, 0.05);
    second.style.strokeDashoffset = 1 - go(t, c.k2 - 0.05, 0.3);
    put($(".name", el), { x: -60 * (1 - go(t, c.k2, 0.4)), o: go(t, c.k2, 0.2, line) });
    rise($("h1", el), t, c.line, 0.09);
    put($(".url", el), { y: 30 * (1 - go(t, c.url)), o: go(t, c.url) });
    put($(".cap", el), { o: 0.75 * go(t, c.url + 0.3) });
    drift($(".cam", el), t, length, 0.02);
  },
};

// --- Once, before the first picture --------------------------------------------------------

doorway($("#door"), false);
doorway($("#home"), true);
$$("h1").forEach(splitWords);
// 35 doors, spread by a fixed rule, so that every picture is the same.
const LIT = new Set();
for (let n = 0; LIT.size < 35; n++) LIT.add((n * 37 + 11 * Math.floor(n / 9)) % 100);
const ORDER = new Map([...LIT].map((door, n) => [door, n]));
$("#doors .grid").innerHTML = "<i><b></b></i>".repeat(100);
$("#na .cells").innerHTML = "<i></i>".repeat(279);
$("#nb .cells").innerHTML = "<i></i>".repeat(296);
$("#pincode .flaps").innerHTML = '<div class="flap"></div>'.repeat(6);
$("#crash .steps").innerHTML = ["Save the yes", "Send it to the courier", "Check its answer", "Save the proof", "Tell the customer"]
  .map((name) => `<div class="step">${name}<svg viewBox="0 0 60 50"><path d="M6 26 L22 42 L54 8" fill="none" stroke="#fff" stroke-width="11"/></svg></div>`)
  .join("");

const TAG = { door: "Demo story", oldway: "Demo story", doors: "", second: "Demo story", home: "Demo story", chat: "Demo data", numbers: "", crash: "", end: "" };
/** Into these scenes the one before opens like a door. The others are plain cuts. */
const OPENS = new Set(["oldway", "chat", "pincode", "numbers"]);
const SWING = 0.5;

window.seek = (time) => {
  const t = clamp(time, 0, LENGTH - 1e-4);
  const now = SCENES.findLastIndex((s) => t >= s.at - 1e-6);
  let dark = 0;
  SCENES.forEach((scene, n) => {
    const el = document.getElementById(scene.id);
    const local = t - scene.at;
    const isLeaving = n === now - 1 && OPENS.has(SCENES[now].id) && t - SCENES[now].at < SWING;
    el.style.display = n === now || isLeaving ? "block" : "none";
    if (n !== now && !isLeaving) return;
    DRAW[scene.id](el, isLeaving ? scene.length - 1e-3 : local, scene.cues, scene.lines, scene.length);
    el.style.zIndex = isLeaving ? 2 : 1;
    const p = isLeaving ? ((t - SCENES[now].at) / SWING) ** 1.7 : 0;
    el.style.transform = isLeaving ? `perspective(2600px) rotateY(${89 * p}deg)` : "none";
    el.style.filter = isLeaving ? `brightness(${1 - 0.5 * p})` : "none";
    if (n === now) dark = Number(el.dataset.dark ?? 0);
  });
  $("#tag").textContent = TAG[SCENES[now].id] ?? "Demo data";
  $("#tag").style.color = ["chat", "desk", "home"].includes(SCENES[now].id) || (SCENES[now].id === "rules" && t - SCENES[now].at > SCENES[now].cues.refund && t - SCENES[now].at < SCENES[now].cues.mask) ? "#031c0f" : "#fff";
  $("#tag").style.zIndex = 5;
  $("#shade").style.zIndex = 6;
  $("#shade").style.opacity = Math.max(dark, 1 - go(t, 0, 0.25, line), go(t, LENGTH - 0.35, 0.3, line));
};

/** Open the page yourself: it plays, and a click starts it again. `#12.5` shows one moment. */
if (location.hash) seek(Number(location.hash.slice(1)));
else if (!navigator.webdriver && !window.isRendering) {
  let start = performance.now();
  addEventListener("click", () => (start = performance.now()));
  (function play() {
    if (window.isRendering) return;
    seek((performance.now() - start) / 1000);
    requestAnimationFrame(play);
  })();
}
