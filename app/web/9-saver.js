// 💰 ประหยัดสุด — ใช้แถวแบบเดียวกับสวิตช์อัปเดตในหน้าตั้งค่า
if (!MINI) {
  const updateRow = document.querySelector("#setDrawer #updSw").closest("label");
  const saverRow = document.createElement("label");
  saverRow.className = "row";
  saverRow.innerHTML = `
    <span class="ic">💰</span>
    <span class="tx">ประหยัดสุด<small>คุยเล่นสั้น ๆ ให้สมองในตัว (ฟรี) ตอบ เรื่องยากยังใช้สมองหลัก</small>
      <small id="saverMsg" role="status"></small></span>
    <span class="sw"><input type="checkbox" id="saverSw" disabled><span></span></span>`;
  updateRow.before(saverRow);
  const saverSw = saverRow.querySelector("#saverSw");
  const saverMsg = saverRow.querySelector("#saverMsg");
  let saving = false;
  let request = 0;

  async function syncSaver(write = false) {
    if (saving) return;
    const id = ++request;
    saving = write;
    saverSw.disabled = true;
    try {
      const state = write
        ? await post("/saver", { on: saverSw.checked })
        : await fetch("/saver", { cache: "no-store" }).then(r => r.json());
      if (id !== request) return;
      if (typeof state.on !== "boolean" || typeof state.msg !== "string") throw new Error();
      saverMsg.textContent = state.msg;
      saverSw.checked = !state.msg && state.on;
      saverSw.disabled = !!state.msg;
    } catch {
      if (id !== request) return;
      saverSw.checked = false;
      saverMsg.textContent = write ? "บันทึกไม่ได้ ลองเปิดตั้งค่าอีกครั้ง" : "อ่านค่าไม่ได้ ลองเปิดตั้งค่าอีกครั้ง";
    } finally {
      if (id === request) saving = false;
    }
  }

  document.getElementById("setBtn").addEventListener("click", () => syncSaver());
  saverSw.addEventListener("change", () => syncSaver(true));
}
