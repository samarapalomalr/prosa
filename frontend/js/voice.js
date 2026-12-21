// Voz pelo próprio navegador: reconhecimento (Chrome/Edge) e leitura em voz alta (todos).
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
export const canListen = !!Recognition;
export const canSpeak = "speechSynthesis" in window;

let voice = null;
function pickVoice() {
  if (!canSpeak) return null;
  const voices = speechSynthesis.getVoices().filter((v) => v.lang && v.lang.toLowerCase().startsWith("en"));
  const prefer = ["Google US English", "Samantha", "Microsoft Aria", "Microsoft Jenny", "Google UK English Female"];
  voice = prefer.map((n) => voices.find((v) => v.name.includes(n))).find(Boolean) || voices.find((v) => v.lang === "en-US") || voices[0] || null;
  return voice;
}
if (canSpeak) { pickVoice(); speechSynthesis.onvoiceschanged = pickVoice; }

/** Lê um texto em inglês. rate menor para níveis iniciais. */
export function speak(text, { rate = 1, onend } = {}) {
  if (!canSpeak || !text) { onend && onend(); return; }
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "en-US"; u.rate = rate; u.pitch = 1;
  if (voice || pickVoice()) u.voice = voice;
  u.onend = () => onend && onend();
  u.onerror = () => onend && onend();
  speechSynthesis.speak(u);
}
export function stopSpeaking() { if (canSpeak) speechSynthesis.cancel(); }

/** Ouve uma frase. onInterim mostra o texto enquanto a pessoa fala; resolve com o texto final. */
export function listen({ onInterim } = {}) {
  return new Promise((resolve, reject) => {
    if (!Recognition) { reject(new Error("unsupported")); return; }
    stopSpeaking();
    const r = new Recognition();
    r.lang = "en-US"; r.interimResults = true; r.continuous = false; r.maxAlternatives = 1;
    let finalText = "";
    r.onresult = (e) => {
      let interim = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const t = e.results[i][0].transcript;
        if (e.results[i].isFinal) finalText += t; else interim += t;
      }
      onInterim && onInterim((finalText + interim).trim());
    };
    r.onerror = (e) => reject(new Error(e.error || "erro"));
    r.onend = () => resolve(finalText.trim());
    listen.current = r;
    r.start();
  });
}
export function stopListening() { if (listen.current) listen.current.stop(); }
