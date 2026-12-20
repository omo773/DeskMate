// ขนาดส่วนของวงแหวน = สัดส่วนที่ใช้ใน DeskMate ไม่ใช่โควตาที่เหลือ
const paintUsage = (() => {
  const colors = {codex:"#f8fafc", antigravity:"#62b9ff", claudecode:"#ff9657", local:"#8cdbbe"};
  const button = document.createElement("button");
  button.type = "button";
  button.id = "usageButton";
  button.title = "ดูโทเคนและโควตา";
  button.setAttribute("aria-label", button.title);
  button.innerHTML = '<span class="tokenRing"></span>';
  document.querySelector("header .avatar").append(button);
  const popup = document.createElement("section");
  popup.id = "usagePopup";
  popup.popover = "auto";
  popup.setAttribute("aria-label", button.title);
  popup.innerHTML = '<div class="quotaTitle"><strong>โควตาคงเหลือ</strong><button type="button" aria-label="ปิด">×</button></div>';
  document.body.append(popup);
  button.popoverTargetElement = popup;
  popup.querySelector("button").onclick = () => popup.hidePopover();
  const settings = document.createElement("div");
  document.getElementById("usageBox").before(settings);
  const cards = [popup, settings].map(host => {
    const card = document.createElement("div");
    card.className = "quotaCard";
    card.innerHTML = '<div class="quotaGrid"><div class="quotaList"></div></div>' +
      '<p>วงแหวนแสดงโควตาที่เหลือ · ตัวเลขข้างชื่อคือโทเคนที่ใช้ผ่านแต้ม · ≈ ค่าประมาณ</p>' +
      '<div class="apiMeter"></div>' +
      '<label>เมื่อสมองหลักตอบไม่ได้<select disabled aria-label="วิธีสลับสมองสำรอง">' +
      '<option value="ask">ถามก่อนทุกครั้ง</option><option value="auto">สลับเอง</option></select></label>' +
      '<small role="status"></small>';
    host.append(card);
    const select = card.querySelector("select");
    select.onchange = async () => {
      const msg = card.querySelector("small[role=status]");
      cards.forEach(c => c.querySelector("select").disabled = true);
      try {
        const result = await post("/usage/switch", {automatic: select.value === "auto"});
        if (typeof result.automatic !== "boolean") throw Error();
        cards.forEach(c => c.querySelector("select").value = result.automatic ? "auto" : "ask");
        msg.textContent = "บันทึกแล้ว";
      } catch {
        msg.textContent = "บันทึกไม่สำเร็จ ลองอีกครั้ง";
        select.value = select.value === "auto" ? "ask" : "auto";
      } finally {
        cards.forEach(c => c.querySelector("select").disabled = false);
      }
    };
    return card;
  });

  function draw(card, data, period) {
    const rows = data.providers;
    const total = rows.reduce((sum, r) => sum + r[period].tokens, 0);
    const list = card.querySelector(".quotaList");
    const existing = new Map(Array.from(list.querySelectorAll(".limitWheel"), el => [el.dataset.id, el]));
    list.replaceChildren();
    let offset = 0;
    const stops = [];
    for (const row of rows) {
      const {tokens, estimated} = row[period];
      const color = colors[row.id];
      if (tokens) {
        const end = offset + tokens * 100 / total;
        stops.push(color + " " + offset + "% " + end + "%");
        offset = end;
      }
      const item = document.createElement("div");
      item.className = "quotaItem";
      item.dataset.state = row.state;
      item.style.setProperty("--brand", color);
      const title = document.createElement("b"), value = document.createElement("span"), detail = document.createElement("small");
      title.textContent = row.label;
      value.textContent = (estimated ? "≈ " : "") + tokens.toLocaleString("th-TH");
      detail.textContent = {ready:"พร้อมใช้", off:"ยังไม่เชื่อมต่อ", full:"โควตาหมด", free:"ฟรี"}[row.state];
      if (row.state === "full") detail.textContent += row.reset
        ? " · รีเซ็ต " + new Date(row.reset * 1000).toLocaleString("th-TH", {day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"})
        : " · ไม่ทราบเวลารีเซ็ต";
      if (row.state === "ready") detail.textContent = "เชื่อมแล้ว · ไม่ทราบโควตาคงเหลือ";
      if (row.state === "free") detail.textContent = "ใช้ในเครื่อง";
      if (row.state === "free") value.textContent = "ฟรี";
      else value.textContent = (estimated ? "≈ " : "") + fmtTok(tokens);
      item.append(title, value, detail);
      if (row.windows?.length) {
        detail.remove();
        const group = document.createElement("div");
        group.className = "limitGroup";
        for (const w of [...row.windows].sort((a,b) => a.minutes - b.minutes)) {
          const id = row.id + "-" + w.minutes;
          const span = w.minutes % 1440 === 0 ? w.minutes / 1440 + " วัน" : w.minutes % 60 === 0 ? w.minutes / 60 + " ชม." : w.minutes + " นาที";
          const when = new Date(w.reset * 1000).toLocaleString("th-TH", {day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"});
          const wheel = existing.get(id) || document.createElement("div");
          wheel.className = "limitWheel";
          wheel.dataset.id = id;
          if (!wheel.childElementCount) wheel.innerHTML = '<span></span><div><strong></strong><time></time></div>';
          const ring = wheel.firstElementChild;
          const old = Number(wheel.dataset.left ?? 100);
          wheel.dataset.left = w.left;
          ring.textContent = w.left + "%";
          ring.setAttribute("role","meter");
          ring.setAttribute("aria-label", row.label + " เหลือรอบ " + span);
          ring.setAttribute("aria-valuenow", w.left);
          ring.style.setProperty("--arc", w.left + "%");
          ring.style.setProperty("--color", w.left <= 10 ? "#ef6666" : w.left <= 25 ? "#f6b553" : color);
          if (old !== w.left && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
            ring.animate([{"--arc":old+"%"},{"--arc":w.left+"%"}], {duration:700,easing:"ease-out"});
          }
          wheel.querySelector("strong").textContent = "รอบ " + span;
          wheel.querySelector("time").textContent = "รีเซ็ต " + when;
          group.append(wheel);
        }
        item.append(group);
      }
      list.append(item);
    }
    const meter = card.querySelector(".apiMeter");
    const heading = document.createElement("b");
    heading.textContent = "โทเคน API ที่ใช้ผ่านแต้ม · " + (period === "today" ? "วันนี้" : "7 วันล่าสุด");
    meter.replaceChildren(heading);
    for (const entry of data.api?.[period] || []) {
      const line = document.createElement("div");
      const amount = document.createElement("b");
      amount.textContent = (entry.estimated ? "≈ " : "") + entry.tokens.toLocaleString("th-TH");
      line.append(entry.label, amount);
      meter.append(line);
    }
    const fill = stops.length ? "conic-gradient(" + stops.join(",") + ")" : "var(--line)";


    const select = card.querySelector("select");
    select.value = data.automatic ? "auto" : "ask";
    select.disabled = false;
    if (card === cards[0]) {
      button.style.setProperty("--ring", fill);
      const full = rows.filter(r => r.state === "full").map(r => r.label);
      const ready = rows.filter(r => r.state === "ready").map(r => r.label);
      button.dataset.state = full.length ? "full" : ready.length ? "ready" : "off";
      button.title = ["ดูโทเคนและโควตา", full.length && "โควตาหมด " + full.join(", "),
        ready.length && "พร้อมใช้ " + ready.join(", ")].filter(Boolean).join(" · ");
      button.setAttribute("aria-label", button.title);
    }
  }
  let resetTimer;
  function paint(data, period) {
    draw(cards[0], data, "today");
    draw(cards[1], data, period);
    clearTimeout(resetTimer);
    const reset = Math.min(...data.providers.flatMap(r => [r.reset, ...(r.windows || []).map(w => w.reset)]).filter(Boolean));
    if (Number.isFinite(reset)) {
      resetTimer = setTimeout(() => refresh(popup.matches(":popover-open")), Math.min(600000, Math.max(1000, reset * 1000 - Date.now() + 250)));
    }
  }
  async function refresh(limits = false) {
    try {
      const data = await fetch(limits ? "/usage/limits" : "/usage", {cache:"no-store"}).then(r => r.json());
      paint(data, usageRange);
    } catch { cards[0].querySelector("small[role=status]").textContent = "ยังอ่านยอดไม่ได้"; }
  }
  let updateWheels;
  popup.addEventListener("toggle", () => {
    clearInterval(updateWheels);
    if (popup.matches(":popover-open")) {
      refresh(true);
      updateWheels = setInterval(() => refresh(true), 61000);
    }
  });
  refresh();

  // ถามแค่ครั้งที่กำลังส่งจากหน้าต่างนี้ อีกหน้าต่างไม่แย่งคำตอบ
  const prompt = document.createElement("dialog");
  prompt.id = "quotaAsk";
  prompt.innerHTML = '<strong>สลับสมองครั้งนี้ไหม</strong><p></p><div><button type="button">ไม่ส่ง</button><button type="button">ส่งให้สมองสำรอง</button></div>';
  document.body.append(prompt);
  let request = "", answered = "", interval, polling = false;
  async function answer(allow) {
    if (!request) return;
    const id = request;
    answered = id;
    request = "";
    prompt.close();
    try {
      await post("/usage/decide", {id, allow});
    } catch { answered = ""; }
  }
  prompt.oncancel = () => answer(false);
  prompt.querySelector("button").onclick = () => answer(false);
  prompt.querySelector("button:last-child").onclick = () => answer(true);
  async function poll() {
    if (polling || !send.disabled) return;
    polling = true;
    try {
      const q = await fetch("/usage/pending",{cache:"no-store"}).then(r => r.json());
      if (q.id && send.disabled && request !== q.id && answered !== q.id) {
        request = q.id;
        prompt.querySelector("p").textContent = q.question;
        prompt.showModal();
      }
    } catch {} finally { polling = false; }
  }
  new MutationObserver(() => {
    clearInterval(interval);
    if (send.disabled) { poll(); interval = setInterval(poll, 850); }
    else { request = ""; prompt.close(); refresh(); }
  }).observe(send, {attributes:true, attributeFilter:["disabled"]});
  return paint;
})();
