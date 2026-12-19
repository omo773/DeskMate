// ----- 🔔 อัปเดตอัตโนมัติ (รุ่น 1.3) -----
// เปิดแอป → ถาม /update (เซิร์ฟเวอร์เช็ก GitHub วันละครั้ง) → มีรุ่นใหม่ขึ้นแถบถาม · กดอัปเดต = โหลด เช็กไฟล์ แล้วแอปปิด-เปิดใหม่เอง
const updBar = document.getElementById("updBar");
let updTimer = 0, updLaterFor = sessionStorage.getItem("updLater") || "";
const mb = n => (n / 1048576).toFixed(n > 104857600 ? 0 : 1) + " MB";

function showUpd(u) {
  document.getElementById("updState").textContent = `รุ่นนี้ ${u.version}` + (
    u.state === "available" ? ` · มีรุ่น ${u.new} แล้ว` : u.state === "latest" ? " · ล่าสุดแล้ว"
    : u.state === "dev" ? " · " + (u.msg || "") : u.state === "error" ? " · " + (u.msg || "") : "");
  document.getElementById("updSw").checked = !!u.auto;
  const title = document.getElementById("updTitle"), text = document.getElementById("updText");
  const go = document.getElementById("updGo"), later = document.getElementById("updLater");
  const track = document.getElementById("updTrack");
  if (u.just_updated) {
    updBar.hidden = false; track.hidden = true; go.hidden = true; later.hidden = false; later.textContent = "รับทราบ";
    document.getElementById("updNotesBox").hidden = true;
    title.textContent = `อัปเดตเป็นรุ่น ${u.version} แล้ว`;
    text.textContent = `จากรุ่น ${u.just_updated} · ชิป ความจำ และโน้ตอยู่ครบ`;
    return;
  }
  if (u.state === "available" && updLaterFor !== u.new) {
    updBar.hidden = false; track.hidden = true; go.hidden = false; later.hidden = false; later.textContent = "ไว้ทีหลัง";
    title.textContent = `มีรุ่นใหม่ ${u.new} แล้ว`;
    const f = u.info.file || {};
    text.textContent = (u.info.small ? `ชุดอัปเดตเล็ก ${mb(f.size || 0)}` : `ต้องโหลดชุดเต็ม ${mb(f.size || 0)}`)
      + " · สำรองชิปให้ก่อน แล้วแอปจะปิด-เปิดใหม่เอง ข้อมูลไม่หาย";
    document.getElementById("updNotes").textContent = u.info.notes || "";
    document.getElementById("updNotesBox").hidden = !u.info.notes;
  } else if (u.state === "downloading") {
    updBar.hidden = false; track.hidden = false; go.hidden = true; later.hidden = true;
    title.textContent = "กำลังโหลดรุ่นใหม่…";
    const pct = u.total ? Math.min(100, u.got / u.total * 100) : 0;
    document.getElementById("updFill").style.width = pct + "%";
    text.textContent = u.total ? `${mb(u.got)} / ${mb(u.total)}` : mb(u.got || 0);
  } else if (u.state === "installing") {
    updBar.hidden = false; track.hidden = true; go.hidden = true; later.hidden = true;
    title.textContent = "กำลังติดตั้ง…";
    text.textContent = u.msg || "แอปจะปิดแล้วเปิดใหม่เอง รอสักครู่";
  } else if (u.state === "error" && !updBar.hidden) {
    go.hidden = false; later.hidden = false; track.hidden = true; go.textContent = "ลองอีกครั้ง";
    title.textContent = "อัปเดตไม่สำเร็จ";
    text.textContent = u.msg || "";
  } else if (!updBar.hidden && u.state !== "error") {
    updBar.hidden = true;
  }
  clearTimeout(updTimer);
  if (["checking", "downloading", "installing"].includes(u.state)) updTimer = setTimeout(pollUpd, 1000);
}
async function pollUpd() {
  try { showUpd(await fetch("/update").then(r => r.json())); } catch { /* แอปกำลังปิดเพื่ออัปเดต */ }
}
document.getElementById("updGo").addEventListener("click", async () => {
  const r = await post("/update", { action: "start" });
  if (!r.ok) { document.getElementById("updText").textContent = r.msg; return; }
  showUpd(r);
});
document.getElementById("updLater").addEventListener("click", async () => {
  const u = await fetch("/update").then(r => r.json()).catch(() => ({}));
  updLaterFor = u.new || "";
  sessionStorage.setItem("updLater", updLaterFor);  // ไว้ทีหลัง = ไม่ถามอีกจนกว่าจะเปิดแอปใหม่
  updBar.hidden = true;
});
document.getElementById("updSw").addEventListener("change", async e => {
  showUpd(await post("/update", { action: "auto", on: e.target.checked }));
});
document.getElementById("updCheck").addEventListener("click", async () => {
  document.getElementById("updState").textContent = "กำลังเช็ก…";
  updLaterFor = ""; sessionStorage.removeItem("updLater");
  showUpd(await post("/update", { action: "check" }));
});
if (!MINI) pollUpd();
