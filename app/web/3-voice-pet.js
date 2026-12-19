// ----- ปุ่ม 🔊 เสียงพูด (เสียงภาษาไทยของ Windows) -----
const voiceSw = document.getElementById("voiceSw"), voiceMini = document.getElementById("voiceMini");
let voiceOn = true;
let audio = null;
function paintVoice() {
  voiceSw.checked = voiceOn;
  voiceMini.classList.toggle("off", !voiceOn);
  voiceMini.querySelector("use").setAttribute("href", voiceOn ? "#speaker" : "#speaker-off");
}
const syncVoice = () => fetch("/voice").then(r => r.json()).then(d => { voiceOn = d.on; paintVoice(); }).catch(() => {});
syncVoice();
async function setVoice(on) {
  voiceOn = on; paintVoice();
  if (!voiceOn) { speakToken++; if (audio) audio.pause(); }
  await post("/voice", { on: voiceOn });
}
voiceSw.addEventListener("change", () => setVoice(voiceSw.checked));
voiceMini.addEventListener("click", () => setVoice(!voiceOn));
// พูดทีละท่อน: ทำเสียงท่อนแรก (สั้น) เสร็จก็เริ่มพูดเลย ระหว่างพูดค่อยทำเสียงท่อนถัดไปรอไว้
let speakToken = 0;
async function fetchPart(text) {
  try {
    const r = await fetch("/speak", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
    return r.status === 200 ? await r.blob() : null;
  } catch { return null; }
}
function playBlob(blob, token) {
  return new Promise(resolve => {
    if (token !== speakToken) return resolve();
    if (audio) audio.pause();
    audio = new Audio(URL.createObjectURL(blob));
    audio.onended = audio.onpause = audio.onerror = () => resolve();
    audio.play().catch(resolve);
  });
}
async function speakLive(id) {
  // ขอเสียงทีละท่อนจากคำตอบที่กำลังมา: ระหว่างพูดท่อนนี้ ขอท่อนถัดไปรอไว้
  if (!voiceOn) return;
  const token = ++speakToken;
  if (audio) audio.pause();
  const get = i => fetch(`/speak_live?id=${id}&i=${i}`).then(async r =>
    r.status === 200 ? { blob: await r.blob() } : r.status === 202 ? { skip: true } : null).catch(() => null);
  let next = get(0);
  for (let i = 0; ; i++) {
    const r = await next;
    if (token !== speakToken || !r) return;
    next = get(i + 1);
    if (r.blob) await playBlob(r.blob, token);
  }
}
async function speak(text) {
  if (!voiceOn || !text.trim()) return;
  const token = ++speakToken;  // ถ้ามีคำตอบใหม่มา ให้หยุดอ่านอันเก่า
  if (audio) audio.pause();
  let parts = [];
  try {
    parts = (await fetch("/speak_parts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) }).then(r => r.json())).parts;
  } catch { return; }
  let next = parts.length ? fetchPart(parts[0]) : null;
  for (let i = 0; i < parts.length; i++) {
    const blob = await next;
    if (token !== speakToken) return;
    next = i + 1 < parts.length ? fetchPart(parts[i + 1]) : null;  // ทำท่อนถัดไปรอไว้ระหว่างพูด
    if (blob) await playBlob(blob, token);
  }
}

// ----- ปุ่ม 🤖 เดแม็กตัวเดิน -----
const petSw = document.getElementById("petSw");
let petOn = false;
async function syncPet() {
  try { const p = await fetch("/pet").then(r => r.json()); petOn = p.running; petSw.checked = petOn; setAvatar(p.model); } catch {}
}
// รูปหน้าในหัวแอปและข้างคำตอบ ให้ตรงกับตัวละครที่เลือก (แต้ม = รูปจาก /avatar.png, เหมา = แม่มดเดิม)
const witchSym = document.getElementById("witch"), witchOrig = witchSym.innerHTML;
let avatarNow = "mao";
function setAvatar(model) {
  model = model || "mao";
  if (model === avatarNow) return;
  avatarNow = model;
  witchSym.innerHTML = model === "mao" ? witchOrig
    : `<image href="/avatar.png?m=${encodeURIComponent(model)}" x="0" y="0" width="96" height="96"/>`;
}
petSw.addEventListener("change", async () => {
  petOn = petSw.checked;
  await post("/pet", { on: petOn });
  setTimeout(syncPet, 2500);
});
if (!MINI) { syncPet(); setInterval(syncPet, 4000); }
else {  // กล่องแชทข้างร่าง: คอยเช็กว่าโอมเปลี่ยนตัวละครไหม รูปหน้าจะได้ตรงกับร่างบนจอ
  const syncFace = () => fetch("/pet").then(r => r.json()).then(p => setAvatar(p.model)).catch(() => {});
  syncFace(); setInterval(syncFace, 4000);
}  // เผื่อเก็บร่างจากเมนูของมันเอง สวิตช์จะได้อัปเดตตาม

