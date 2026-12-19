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
  popup.innerHTML = '<div class="quotaTitle"><strong>โทเคนวันนี้</strong><button type="button" aria-label="ปิด">×</button></div>';
  document.body.append(popup);
  button.popoverTargetElement = popup;
  popup.querySelector("button").onclick = () => popup.hidePopover();
  const settings = document.createElement("div");
  document.getElementById("usageBox").before(settings);
  const cards = [popup, settings].map(host => {
    const card = document.createElement("div");
    card.className = "quotaCard";
    card.innerHTML = '<div class="quotaGrid"><div class="tokenRing"><b></b></div><div class="quotaList"></div></div>' +
      '<p>วงแหวนแสดงสัดส่วนโทเคนที่ใช้ในแอป · ≈ ค่าประมาณ<br>เขียวคือเชื่อมต่อแล้ว ค่ายอาจไม่แจ้งยอดที่เหลือ</p>' +
      '<label>เมื่อสมองหลักตอบไม่ได้<select disabled aria-label="วิธีสลับสมองสำรอง">' +
      '<option value="ask">ถามก่อนทุกครั้ง</option><option value="auto">สลับเอง</option></select></label>' +
      '<small role="status"></small>';
    host.append(card);
    const select = card.querySelector("select");
    select.onchange = async () => {
      const msg = card.querySelector("small");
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
      item.append(title, value, detail);
      list.append(item);
    }
    const fill = stops.length ? "conic-gradient(" + stops.join(",") + ")" : "var(--line)";
    card.style.setProperty("--ring", fill);
    card.querySelector(".tokenRing b").textContent = (rows.some(r => r[period].estimated) ? "≈" : "") + fmtTok(total);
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
    const reset = Math.min(...data.providers.filter(r => r.state === "full" && r.reset).map(r => r.reset));
    if (Number.isFinite(reset)) {
      resetTimer = setTimeout(refresh, Math.min(2147483647, Math.max(1000, reset * 1000 - Date.now() + 250)));
    }
  }
  async function refresh() {
    try {
      const data = await fetch("/usage", {cache:"no-store"}).then(r => r.json());
      paint(data, usageRange);
    } catch { cards[0].querySelector("small[role=status]").textContent = "ยังอ่านยอดไม่ได้"; }
  }
  popup.addEventListener("toggle", () => { if (popup.matches(":popover-open")) refresh(); });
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
