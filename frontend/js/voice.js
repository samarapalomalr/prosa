// Voz da tutora: neural, pedida ao servidor frase por frase, com a voz do navegador de reserva.
// Microfone: reconhecimento do navegador (Chrome/Edge) ou gravação transcrita no servidor (Firefox e outros).
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const canRecord = typeof MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia;
let useRecognition = !!Recognition;
export const canListen = useRecognition || canRecord;
const hasSystem = "speechSynthesis" in window;
export const canSpeak = true;

// ------------------------------------------------------------------ falar
const player = new Audio();
player.preservesPitch = true;
const ready = new Map(); // "voz|frase" → Promise com o endereço do áudio
// falas fixas dos cenários (abertura e frases úteis), já gravadas: tocam mesmo com a função dormindo
const RECORDED = "/static/assets/voz/";
const recorded = fetch(RECORDED + "indice.json").then((r) => (r.ok ? r.json() : {}), () => ({}));
let turn = 0; // muda a cada nova fala: a anterior para
let releaseWait = null;

/** Divide em frases; a primeira, se for longa, é cortada numa vírgula para o som começar antes. */
export function pieces(text) {
  const out = [];
  for (const part of text.replace(/\s+/g, " ").trim().split(/(?<=[.!?]["”’)]?)\s+(?=["“A-Z0-9])/)) {
    if (out.length && /\b(?:Mr|Mrs|Ms|Dr|St|No|vs)\.$/.test(out.at(-1))) out[out.length - 1] += " " + part;
    else if (part) out.push(part);
  }
  const first = out[0] || "";
  if (first.split(" ").length > 12) {
    const cut = [...first.matchAll(/[,;:]\s/g)].map((m) => m.index + 1).find((i) => first.slice(0, i).split(" ").length >= 4 && first.slice(i).trim().split(" ").length >= 3);
    if (cut) out.splice(0, 1, first.slice(0, cut), first.slice(cut).trim());
  }
  return out.filter((p) => /[\p{L}\p{N}]/u.test(p));
}

function fetchAudio(text, voice) {
  const key = `${voice}|${text}`;
  if (!ready.has(key)) {
    const p = (async () => {
      const file = (await recorded)[key];
      if (file) return RECORDED + file;
      const res = await fetch("/api/voz", {
        method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin",
        body: JSON.stringify({ text, voice }), signal: AbortSignal.timeout(30000)
      });
      if (!res.ok) throw new Error(`voz ${res.status}`);
      return URL.createObjectURL(await res.blob());
    })();
    ready.set(key, p);
    p.catch(() => ready.delete(key));
    if (ready.size > 80) {
      const [old, url] = ready.entries().next().value;
      ready.delete(old);
      url.then((u) => u.startsWith("blob:") && player.src !== u && URL.revokeObjectURL(u), () => {});
    }
  }
  return ready.get(key);
}

function play(url, rate) {
  return new Promise((resolve, reject) => {
    releaseWait = resolve;
    player.onended = resolve;
    player.onerror = () => reject(new Error("áudio"));
    player.src = url;
    player.playbackRate = rate;
    player.play().catch(reject);
  });
}

/** Lê um texto em inglês. rate menor para níveis iniciais. */
export async function speak(text, { rate = 1, voice = "af_heart" } = {}) {
  stopSpeaking();
  if (!text) return;
  const mine = ++turn;
  const parts = pieces(text);
  let next = parts.length ? fetchAudio(parts[0], voice) : null;
  for (let i = 0; i < parts.length; i++) {
    let url;
    try {
      url = await next;
    } catch {
      if (mine === turn) speakSystem(parts.slice(i).join(" "), rate);
      return;
    }
    if (mine !== turn) return;
    // enquanto uma frase toca, a seguinte é preparada
    if (i + 1 < parts.length) { next = fetchAudio(parts[i + 1], voice); next.catch(() => {}); }
    try { await play(url, rate); } catch { return; } // som bloqueado até o primeiro clique na página
    if (mine !== turn) return;
  }
}

function speakSystem(text, rate) {
  if (!hasSystem) return;
  const voices = speechSynthesis.getVoices().filter((v) => v.lang && v.lang.toLowerCase().startsWith("en"));
  const prefer = ["Google US English", "Samantha", "Microsoft Aria", "Microsoft Jenny", "Google UK English Female"];
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "en-US"; u.rate = rate;
  u.voice = prefer.map((n) => voices.find((v) => v.name.includes(n))).find(Boolean) || voices.find((v) => v.lang === "en-US") || voices[0] || null;
  speechSynthesis.speak(u);
}

export function stopSpeaking() {
  turn++;
  player.pause();
  releaseWait?.(); releaseWait = null;
  if (hasSystem) speechSynthesis.cancel();
}

// ------------------------------------------------------------------ ouvir
let stop = null;
export function stopListening() { stop?.(); }

/**
 * Ouve uma frase e resolve com o texto. onInterim mostra o texto parcial (só no reconhecimento do
 * navegador); onState avisa "ouvindo" e "transcrevendo".
 */
export async function listen({ onInterim, onState } = {}) {
  stopSpeaking();
  if (useRecognition) {
    onState?.("ouvindo");
    try {
      return await recognize(onInterim);
    } catch (e) {
      // alguns navegadores têm a API, mas não o serviço de voz
      if (!canRecord || !["network", "service-not-allowed", "language-not-supported"].includes(e.message)) throw e;
      useRecognition = false;
    }
  }
  if (!canRecord) throw new Error("unsupported");
  return record(onState);
}

function recognize(onInterim) {
  return new Promise((resolve, reject) => {
    const r = new Recognition();
    r.lang = "en-US"; r.interimResults = true; r.continuous = false; r.maxAlternatives = 1;
    let finalText = "";
    r.onresult = (e) => {
      let interim = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const t = e.results[i][0].transcript;
        if (e.results[i].isFinal) finalText += t; else interim += t;
      }
      onInterim?.((finalText + interim).trim());
    };
    r.onerror = (e) => reject(new Error(e.error || "erro"));
    r.onend = () => resolve(finalText.trim());
    stop = () => r.stop();
    r.start();
  });
}

const SILENCE_MS = 2000, NO_SPEECH_MS = 8000, MAX_MS = 60000;

/** Grava até a pessoa parar de falar e pede a transcrição ao servidor. */
async function record(onState) {
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch (e) {
    throw new Error(e.name === "NotAllowedError" ? "not-allowed" : "audio-capture");
  }
  onState?.("ouvindo");
  const type = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"].find((t) => MediaRecorder.isTypeSupported(t));
  const rec = new MediaRecorder(stream, { ...(type && { mimeType: type }), audioBitsPerSecond: 32000 });
  const ctx = new AudioContext();
  const meter = ctx.createAnalyser();
  meter.fftSize = 1024;
  ctx.createMediaStreamSource(stream).connect(meter);
  const buf = new Float32Array(meter.fftSize), chunks = [];
  const t0 = performance.now();
  let noise = 0.01, spoke = 0, last = t0;
  const blob = await new Promise((resolve) => {
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.onstop = () => resolve(new Blob(chunks, { type: rec.mimeType }));
    stop = () => rec.state === "recording" && rec.stop();
    rec.start();
    const timer = setInterval(() => {
      if (rec.state !== "recording") return clearInterval(timer);
      meter.getFloatTimeDomainData(buf);
      const level = Math.sqrt(buf.reduce((a, x) => a + x * x, 0) / buf.length), now = performance.now();
      if (level > Math.max(0.015, noise * 3)) { spoke++; last = now; }
      else noise = noise * 0.95 + level * 0.05;
      const heard = spoke >= 3;
      if ((heard && now - last > SILENCE_MS) || (!heard && now - t0 > NO_SPEECH_MS) || now - t0 > MAX_MS) stop();
    }, 50);
  });
  stream.getTracks().forEach((t) => t.stop());
  ctx.close().catch(() => {});
  if (spoke < 3) return "";
  onState?.("transcrevendo");
  const res = await fetch("/api/transcrever", { method: "POST", headers: { "Content-Type": blob.type.split(";")[0] }, body: blob, credentials: "same-origin" })
    .catch(() => { throw new Error("rede"); });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error("transcricao"), { detail: typeof data.detail === "string" ? data.detail : "" });
  return data.text;
}
