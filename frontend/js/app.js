// Prosa: telas, rotas e a conversa por voz.
import { api, ApiError } from "./api.js";
import { canListen, canSpeak, listen, speak, stopListening, stopSpeaking } from "./voice.js";

const $ = (s, el = document) => el.querySelector(s);
// replaceChildren/append ignorando null e false (facilita montar telas com partes opcionais)
for (const fn of ["replaceChildren", "append"]) {
  const orig = Element.prototype[fn];
  Element.prototype[fn] = function (...kids) { return orig.apply(this, kids.flat().filter((k) => k != null && k !== false)); };
}
const app = $("#app");
const state = { user: null, scenarios: null, autoSpeak: true };

/** Cria elementos: h("div.card", {onclick}, "texto", filho...) */
function h(tag, attrs = {}, ...kids) {
  const [name, ...cls] = tag.split(".");
  const el = document.createElement(name);
  if (cls.length) el.className = cls.join(" ");
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "html") el.innerHTML = v;
    else if (k === "class") { if (v) el.classList.add(...String(v).split(" ").filter(Boolean)); }
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : String(kid));
  return el;
}

function toast(msg, ms = 4200) {
  const t = $("#toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => (t.hidden = true), ms);
}

const rateFor = (level) => ({ A: 0.82, B: 0.93, C: 1 })[(level || "B")[0]] || 0.93;
const LEVEL_NAMES = { A1: "iniciante", A2: "básico", B1: "intermediário", B2: "intermediário avançado", C1: "avançado" };

// ------------------------------------------------------------------ rotas
const routes = {
  entrar: viewAuth, inicio: viewHome, conversa: viewConversation, nivel: viewPlacement, revisar: viewReview, progresso: viewProgress
};

async function router() {
  stopSpeaking(); stopListening();
  document.querySelectorAll("dialog[open]").forEach((d) => d.close());
  const [name, arg] = location.hash.replace(/^#\/?/, "").split("/");
  if (!state.user && name !== "entrar") {
    try { state.user = await api("/eu"); } catch { location.hash = "#/entrar"; return; }
  }
  if (state.user && (!name || name === "entrar")) { location.hash = "#/inicio"; return; }
  $("#top").hidden = !state.user;
  if (state.user) paintMe();
  document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("on", a.dataset.nav === name || (name === "conversa" && a.dataset.nav === "inicio")));
  app.replaceChildren();
  window.scrollTo(0, 0);
  try { await (routes[name] || viewHome)(arg); }
  catch (e) {
    if (e instanceof ApiError && e.status === 401) { state.user = null; location.hash = "#/entrar"; return; }
    app.replaceChildren(h("section.page", {}, h("h1.title", {}, "Algo deu errado"), h("p", {}, e.message), h("a.btn", { href: "#/inicio" }, "Voltar ao início")));
  }
}
addEventListener("hashchange", router);

function paintMe() {
  $("#me-name").textContent = state.user.name;
  const lv = $("#me-level");
  lv.textContent = state.user.level || "sem nível";
  lv.title = state.user.level ? `Nível ${state.user.level} (${LEVEL_NAMES[state.user.level]})` : "Faça o teste de nível";
  api("/progresso").then((p) => { const d = $("#due"); d.hidden = !p.due; d.textContent = p.due; }).catch(() => {});
}
$("#logout").onclick = async () => { await api("/sair", { method: "POST" }).catch(() => {}); state.user = null; location.hash = "#/entrar"; };

// ------------------------------------------------------------------ entrar / criar conta
function viewAuth() {
  let mode = "criar";
  const err = h("p.form-error", { role: "alert" });
  const form = h("form.auth-form", { novalidate: true });
  const paint = () => {
    form.replaceChildren(...[
      h("h2", {}, mode === "criar" ? "Criar conta" : "Entrar"),
      mode === "criar" ? field("Como quer ser chamada?", "name", "text", "given-name") : null,
      field("E-mail", "email", "email", "email"),
      field("Senha", "password", "password", mode === "criar" ? "new-password" : "current-password", mode === "criar" ? "Pelo menos 8 caracteres" : ""),
      err,
      h("button.btn.primary", { type: "submit" }, mode === "criar" ? "Criar conta e começar" : "Entrar"),
      h("p.switch", {}, mode === "criar" ? "Já tem conta? " : "Ainda não tem conta? ",
        h("button.link", { type: "button", onclick: () => { mode = mode === "criar" ? "entrar" : "criar"; err.textContent = ""; paint(); } }, mode === "criar" ? "Entrar" : "Criar conta"))
    ].filter(Boolean));
  };
  form.onsubmit = async (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    const btn = $("button[type=submit]", form); btn.disabled = true; err.textContent = "";
    try {
      state.user = await api(mode === "criar" ? "/conta" : "/entrar", { method: "POST", body: data });
      location.hash = state.user.level ? "#/inicio" : "#/nivel";
    } catch (ex) { err.textContent = ex.message; btn.disabled = false; }
  };
  paint();

  app.append(h("section.landing", {},
    h("div.landing-copy", {},
      h("p.brand", {}, "Prosa", h("span", {}, ".")),
      h("h1", {}, "Converse em inglês. Erre à vontade. Aprenda com cada frase."),
      h("p.lead", {}, "Fale no microfone com uma tutora de IA em situações de verdade: entrevista de emprego, aeroporto, restaurante, reunião de trabalho. Cada frase sua volta corrigida, com a explicação em português.")
    ),
    form,
    demoSheet()
  ));
}

function field(label, name, type, autocomplete, hint = "") {
  return h("label.field", {}, h("span", {}, label), h("input", { name, type, autocomplete, required: true }), hint ? h("small", {}, hint) : null);
}

/** Folha de caderno com uma correção sendo feita, para mostrar a ideia logo de cara. */
function demoSheet() {
  return h("div.sheet.demo", { "aria-label": "Exemplo de correção" },
    h("p.tutor-line", {}, "Megan: ", h("i", {}, "Tell me a little about yourself.")),
    h("p.said", {}, "I ", h("s", {}, "have 22 years"), " and I ", h("s", {}, "study computer science since 2022"), "."),
    h("p.pen", {}, "I am 22 years old and I have studied computer science since 2022."),
    h("p.pen-note", {}, "idade usa o verbo to be · desde quando → present perfect")
  );
}

// ------------------------------------------------------------------ início: cenários
async function viewHome() {
  state.scenarios = state.scenarios || await api("/cenarios");
  const prog = await api("/progresso").catch(() => null);
  const head = h("section.page-head", {},
    h("h1.title", {}, `Oi, ${state.user.name.split(" ")[0]}. Sobre o que vamos conversar?`),
    h("p.sub", {}, state.user.level
      ? `Seu nível: ${state.user.level} (${LEVEL_NAMES[state.user.level]}). A tutora ajusta o vocabulário e a velocidade a ele.`
      : "Antes de começar, vale fazer o teste de nível: a tutora ajusta o vocabulário e a velocidade a ele."),
    !state.user.level ? h("a.btn.primary", { href: "#/nivel" }, "Fazer o teste de nível (5 min)") : null,
    prog && prog.due ? h("a.due-banner", { href: "#/revisar" }, `Você tem ${prog.due} ${prog.due === 1 ? "item" : "itens"} para revisar hoje`) : null,
    !canListen ? h("p.note", {}, "Seu navegador não dá acesso ao microfone. Aqui você conversa digitando.") : null
  );
  const grid = h("section.scenarios");
  for (const s of state.scenarios) {
    grid.append(h("button.scenario", { onclick: () => startConversation(s.id) },
      h("span.emoji", { "aria-hidden": true }, s.emoji),
      h("strong", {}, s.title),
      h("span.place", {}, s.place),
      h("ul.goals-mini", {}, s.goals.map((g) => h("li", {}, g)))
    ));
  }
  app.append(head, grid);
}

async function startConversation(id) {
  try {
    const c = await api("/conversas", { method: "POST", body: { scenario: id } });
    location.hash = `#/conversa/${c.id}`;
  } catch (e) { toast(e.message); }
}

// ------------------------------------------------------------------ conversa
async function viewConversation(id) {
  const conv = await api(`/conversas/${id}`);
  const level = conv.level || state.user.level || "B1";
  const sc = conv.scenario;
  const say = (text) => speak(text, { rate: rateFor(level), voice: voiceOf(sc) });
  let goalsDone = new Set(conv.goals);
  let busy = false;

  const goalList = h("ul.goal-list");
  const paintGoals = () => goalList.replaceChildren(...sc.goals.map((g, i) => h("li", { class: goalsDone.has(i) ? "done" : "" }, g)));
  paintGoals();

  const side = h("aside.conv-side", {},
    h("p.kicker", {}, sc.emoji, " ", sc.title),
    h("p.place", {}, sc.place),
    h("h3", {}, "Metas"), goalList,
    h("h3", {}, "Frases úteis"),
    h("ul.phrases", {}, sc.phrases.map(([en, pt]) => h("li", {},
      h("button.phrase", { onclick: () => { say(en); input.value = en.replace("…", " "); input.focus(); }, title: "Ouvir e usar" }, en),
      h("span", {}, pt)))),
    h("label.toggle", {}, h("input", { type: "checkbox", checked: state.autoSpeak, onchange: (e) => (state.autoSpeak = e.target.checked) }), " Ler as respostas em voz alta")
  );

  const log = h("div.log", { role: "log" });
  const input = h("textarea", { rows: 1, placeholder: canListen ? "Fale no microfone ou digite em inglês…" : "Digite em inglês…", maxlength: 600 });
  const mic = h("button.mic", { type: "button", title: "Falar (espaço)", "aria-label": "Falar" }, micIcon());
  const send = h("button.btn.primary.send", { type: "button" }, "Enviar");
  const hintBtn = h("button.btn.ghost", { type: "button" }, "Não sei o que dizer");
  const endBtn = h("button.btn.ghost", { type: "button" }, "Terminar conversa");
  const hints = h("div.hints", { hidden: true });
  const status = h("p.status", { "aria-live": "polite" });
  if (!canListen) mic.hidden = true;

  let lastSuggestions = [];
  for (const m of conv.messages) addMessage(m, false);
  const composer = h("div.composer", {}, mic, input, send);
  const foot = h("div.conv-foot", {}, status, h("div", {}, hintBtn, endBtn));
  if (conv.ended) {
    composer.hidden = true;
    foot.replaceChildren(h("p.status", {}, "Esta conversa já terminou."),
      h("div", {}, h("button.btn.ghost", { onclick: async () => showSummary(await api(`/conversas/${id}/fim`, { method: "POST" })) }, "Ver resumo"),
        h("a.btn.primary", { href: "#/inicio" }, "Nova conversa")));
  }
  else {
    const first = conv.messages.filter((m) => m.role === "tutor").at(-1);
    if (first && state.autoSpeak && conv.messages.length === 1) setTimeout(() => say(first.text), 300);
  }

  function addMessage(m, animate = true) {
    if (m.role === "tutor") {
      lastSuggestions = m.suggestions || lastSuggestions;
      const pt = h("p.pt", { hidden: true }, m.reply_pt || "A tradução aparece quando a IA está ligada.");
      const text = h("p.text", {});
      text.innerHTML = markVocab(escapeHtml(m.text), m.vocab || []);
      const bubble = h("div.msg.tutor", { class: animate ? "in" : "" },
        h("span.who", {}, nameOf(sc)),
        text,
        (m.vocab || []).length ? h("ul.vocab", {}, m.vocab.map((v) => h("li", {}, h("mark", {}, v.word), " ", v.meaning))) : null,
        pt,
        h("div.actions", {},
          canSpeak ? h("button.link", { onclick: () => say(m.text) }, "Ouvir de novo") : null,
          h("button.link", { onclick: (e) => { pt.hidden = !pt.hidden; e.target.textContent = pt.hidden ? "Tradução" : "Esconder tradução"; } }, "Tradução"))
      );
      log.append(bubble);
    } else {
      const c = m.correction || { ok: true };
      const said = h("p.text", {});
      said.innerHTML = c.ok ? escapeHtml(m.text) : strike(m.text, c.errors || []);
      log.append(h("div.msg.me", { class: animate ? "in" : "" },
        said,
        c.ok ? h("p.pen.ok", {}, m.better ? "Certinho! Um jeito mais natural:" : "Certinho!") : h("p.pen", {}, c.corrected),
        !c.ok ? h("ul.why", {}, c.errors.map((e) => h("li", {}, h("b", {}, e.type), " ", e.why))) : null,
        m.better ? h("p.pen.better", {}, m.better) : null
      ));
    }
    log.scrollTop = log.scrollHeight;
    requestAnimationFrame(() => log.lastElementChild && log.lastElementChild.scrollIntoView({ block: "end", behavior: animate ? "smooth" : "auto" }));
  }

  async function submit(text, spoken = false) {
    text = (text || "").trim();
    if (!text || busy) return;
    busy = true; input.value = ""; hints.hidden = true; send.disabled = true; mic.disabled = true;
    status.textContent = "A tutora está pensando…";
    const pending = h("div.msg.me.pending", {}, h("p.text", {}, text));
    log.append(pending); pending.scrollIntoView({ block: "end", behavior: "smooth" });
    try {
      const r = await api(`/conversas/${id}/fala`, { method: "POST", body: { text, spoken } });
      pending.remove();
      addMessage({ role: "user", text, correction: r.correction, better: r.better });
      addMessage({ role: "tutor", text: r.reply, reply_pt: r.reply_pt, vocab: r.vocab, suggestions: r.suggestions });
      const before = goalsDone.size;
      goalsDone = new Set(r.goals); paintGoals();
      status.textContent = goalsDone.size > before ? "Meta cumprida!" : r.fallback ? "A IA está sem cota agora; esta resposta veio do modo de treino." : "";
      if (goalsDone.size === 3 && before < 3) toast("Você cumpriu as três metas! Pode continuar ou terminar a conversa.");
      if (state.autoSpeak) say(r.reply);
    } catch (e) {
      pending.remove(); input.value = text; status.textContent = ""; toast(e.message, 6000);
    } finally { busy = false; send.disabled = false; mic.disabled = false; input.focus(); }
  }

  let listening = false;
  async function toggleMic() {
    if (listening) { stopListening(); return; }
    listening = true; mic.classList.add("on");
    try {
      const said = await listen({
        onInterim: (t) => (input.value = t),
        onState: (s) => {
          const working = s === "transcrevendo";
          mic.classList.toggle("on", !working); mic.disabled = working;
          status.textContent = working ? "Transcrevendo…" : "Ouvindo… fale em inglês";
        }
      });
      mic.disabled = false;
      mic.classList.remove("on"); listening = false; status.textContent = "";
      if (said) submit(said, true); else status.textContent = "Não ouvi nada. Tente de novo, mais perto do microfone.";
    } catch (e) {
      mic.classList.remove("on"); mic.disabled = false; listening = false;
      status.textContent = e.message === "not-allowed" ? "Libere o microfone no cadeado da barra de endereço."
        : e.message === "audio-capture" ? "Nenhum microfone encontrado. Conecte um ou digite."
        : e.detail || "Não consegui ouvir. Tente de novo ou digite.";
    }
  }

  mic.onclick = toggleMic;
  send.onclick = () => submit(input.value);
  input.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(input.value); } };
  input.oninput = () => { input.style.height = "auto"; input.style.height = Math.min(140, input.scrollHeight) + "px"; };
  hintBtn.onclick = () => {
    hints.replaceChildren(h("p", {}, "Você pode dizer:"), ...lastSuggestions.map((s) =>
      h("button.phrase", { onclick: () => { input.value = s; say(s); input.focus(); } }, s)));
    hints.hidden = !hints.hidden || !lastSuggestions.length;
  };
  endBtn.onclick = async () => {
    stopSpeaking();
    const s = await api(`/conversas/${id}/fim`, { method: "POST" });
    composer.hidden = true;
    foot.replaceChildren(h("p.status", {}, "Conversa encerrada."), h("div", {}, h("a.btn.primary", { href: "#/inicio" }, "Nova conversa")));
    showSummary(s);
  };
  const onSpace = (e) => {
    if (e.code === "Space" && document.activeElement !== input && canListen && !busy && location.hash.startsWith("#/conversa")) { e.preventDefault(); toggleMic(); }
  };
  addEventListener("keydown", onSpace);
  addEventListener("hashchange", () => removeEventListener("keydown", onSpace), { once: true });

  app.append(h("section.conversation", {}, side,
    h("div.conv-main", {}, log, hints, composer, foot)));
  if (!conv.ended) input.focus();
}

// vozes do Kokoro que combinam com cada personagem
function voiceOf(sc) {
  const v = { aeroporto: "am_michael", restaurante: "af_bella", reuniao: "am_michael", hotel: "bm_george", networking: "am_michael", loja: "am_michael" };
  return v[sc.id] || "af_heart";
}

function nameOf(sc) {
  const m = { entrevista: "Megan", aeroporto: "Daniel", restaurante: "Olivia", reuniao: "Raj", hotel: "Thomas", farmacia: "Sarah", networking: "Alex", loja: "Chris" };
  return m[sc.id] || "Tutora";
}

function micIcon() {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true");
  s.innerHTML = '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>';
  return s;
}

const escapeHtml = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/** Risca na frase original as partes erradas. */
function strike(text, errors) {
  let out = escapeHtml(text);
  for (const e of errors) {
    if (!e.wrong) continue;
    const w = escapeHtml(e.wrong).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    out = out.replace(new RegExp(w, "i"), (m) => `<s>${m}</s>`);
  }
  return out;
}
function markVocab(html, vocab) {
  for (const v of vocab) {
    const w = escapeHtml(v.word).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    html = html.replace(new RegExp(`\\b(${w})\\b`, "i"), `<mark title="${escapeHtml(v.meaning)}">$1</mark>`);
  }
  return html;
}

function showSummary(s) {
  const dlg = h("dialog.summary", {},
    h("p.kicker", {}, s.scenario.emoji, " ", s.scenario.title),
    h("h2", {}, s.accuracy == null ? "Conversa encerrada" : s.accuracy >= 80 ? "Mandou bem!" : s.accuracy >= 50 ? "Boa conversa!" : "Cada erro é uma aula."),
    h("div.stats", {},
      stat(s.turns, s.turns === 1 ? "frase" : "frases"),
      stat(s.accuracy == null ? "–" : `${s.accuracy}%`, "sem erros"),
      stat(s.goals.filter((g) => g.done).length + "/3", "metas")),
    h("ul.goal-list", {}, s.goals.map((g) => h("li", { class: g.done ? "done" : "" }, g.text))),
    s.corrections.length ? h("div", {}, h("h3", {}, "Para revisar"), h("ul.recap", {}, s.corrections.map((c) =>
      h("li", {}, h("span.said", { html: strike(c.said, c.errors) }), h("span.pen", {}, c.corrected))))) : null,
    s.vocab.length ? h("div", {}, h("h3", {}, "Palavras novas"), h("ul.vocab", {}, s.vocab.map((v) => h("li", {}, h("mark", {}, v.word), " ", v.meaning)))) : null,
    h("p.note", {}, "Os erros e as palavras novas entram na sua revisão espaçada."),
    h("div.row", {}, h("a.btn.primary", { href: "#/revisar", onclick: () => dlg.close() }, "Revisar"), h("a.btn.ghost", { href: "#/inicio", onclick: () => dlg.close() }, "Outra conversa"))
  );
  document.body.append(dlg);
  dlg.addEventListener("close", () => dlg.remove());
  dlg.showModal();
}
const stat = (n, label) => h("div.stat", {}, h("strong", {}, String(n)), h("span", {}, label));

// ------------------------------------------------------------------ teste de nível
async function viewPlacement() {
  const qs = await api("/nivel");
  const answers = {};
  let i = 0;
  const box = h("section.placement");
  const bar = h("div.progressbar", {}, h("span"));
  app.append(h("section.page-head", {}, h("h1.title", {}, "Teste de nível"),
    h("p.sub", {}, "20 questões rápidas, do básico ao avançado. Se não souber, chute: o resultado considera o conjunto.")), bar, box);
  const paint = () => {
    $("span", bar).style.width = `${(i / qs.length) * 100}%`;
    const q = qs[i];
    box.replaceChildren(h("p.count", {}, `${i + 1} de ${qs.length}`), h("p.question", {}, q.q.replace("___", "_____")),
      h("div.options", {}, q.options.map((o, k) => h("button.option", { onclick: () => { answers[q.i] = k; i++; i < qs.length ? paint() : finish(); } }, o))));
  };
  const finish = async () => {
    $("span", bar).style.width = "100%";
    box.replaceChildren(h("p", {}, "Calculando…"));
    const r = await api("/nivel", { method: "POST", body: { answers } });
    state.user.level = r.level; paintMe();
    box.replaceChildren(
      h("p.count", {}, "Seu nível"),
      h("p.big-level", {}, r.level), h("p.sub", {}, `${LEVEL_NAMES[r.level]} · ${r.score} de 20 acertos`),
      h("div.levels", {}, Object.entries(r.per_level).map(([lv, n]) => h("div.lv", {}, h("span", {}, lv), h("div.track", {}, h("i", { style: `width:${n * 25}%` })), h("b", {}, `${n}/4`)))),
      r.review.length ? h("details", {}, h("summary", {}, `Ver as ${r.review.length} que você errou`),
        h("ul.recap", {}, r.review.map((x) => h("li", {}, h("span.said", {}, x.q.replace("___", "_____")), h("span.pen", {}, x.right))))) : null,
      h("a.btn.primary", { href: "#/inicio" }, "Começar a conversar")
    );
  };
  paint();
}

// ------------------------------------------------------------------ revisão
async function viewReview() {
  const items = await api("/revisao");
  app.append(h("section.page-head", {}, h("h1.title", {}, "Revisão"),
    h("p.sub", {}, "Erros que você cometeu e palavras novas voltam em intervalos cada vez maiores: 1, 3, 7 e 16 dias.")));
  if (!items.length) {
    app.append(h("div.empty", {}, h("p", {}, "Nada para revisar agora."), h("p.sub", {}, "Converse um pouco: o que você errar volta aqui daqui a uma hora."), h("a.btn.primary", { href: "#/inicio" }, "Conversar")));
    return;
  }
  let i = 0, right = 0;
  const card = h("section.review-card");
  app.append(card);
  const next = () => { i++; i < items.length ? paint() : done(); };
  const paint = () => {
    const it = items[i];
    const head = h("p.count", {}, `${i + 1} de ${items.length} · ${it.kind === "erro" ? "corrija a frase" : "palavra"}`);
    if (it.kind === "erro") {
      const input = h("textarea", { rows: 2, placeholder: "Escreva a frase corrigida" });
      const out = h("div.result");
      const check = h("button.btn.primary", {}, "Conferir");
      check.onclick = async () => {
        const r = await api("/revisao", { method: "POST", body: { kind: "erro", id: it.id, answer: input.value } });
        if (r.correct) right++;
        out.replaceChildren(h("p", { class: r.correct ? "pen ok" : "pen" }, r.correct ? "Isso!" : r.expected), h("p.why", {}, r.why));
        check.replaceWith(h("button.btn.primary", { onclick: next }, i + 1 < items.length ? "Próxima" : "Terminar"));
      };
      input.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); check.click(); } };
      card.replaceChildren(head, h("p.tag", {}, it.type), h("p.said.big", {}, it.prompt), input, check, out);
      input.focus();
    } else {
      const back = h("div.back", { hidden: true }, h("p.meaning", {}, it.meaning), it.example ? h("p.example", {}, it.example) : null);
      const knew = async (k) => { await api("/revisao", { method: "POST", body: { kind: "palavra", id: it.id, knew: k } }); if (k) right++; next(); };
      const actions = h("div.row", {}, h("button.btn.primary", { onclick: () => { back.hidden = false; actions.replaceChildren(
        h("button.btn.ghost", { onclick: () => knew(false) }, "Ainda não sabia"), h("button.btn.primary", { onclick: () => knew(true) }, "Eu sabia")); } }, "Mostrar"));
      card.replaceChildren(head, h("p.word", {}, h("mark", {}, it.prompt)),
        canSpeak ? h("button.link", { onclick: () => speak(it.prompt, { rate: 0.85 }) }, "Ouvir") : null, back, actions);
    }
  };
  const done = () => { card.replaceChildren(h("p.big-level", {}, `${right}/${items.length}`), h("p.sub", {}, "Revisão feita. O que você acertou volta mais tarde; o que errou volta logo."), h("a.btn.primary", { href: "#/inicio" }, "Conversar")); paintMe(); };
  paint();
}

// ------------------------------------------------------------------ progresso
async function viewProgress() {
  const p = await api("/progresso");
  app.append(h("section.page-head", {}, h("h1.title", {}, "Seu progresso"),
    h("p.sub", {}, p.level ? `Nível ${p.level} (${LEVEL_NAMES[p.level]}). ` : "", `Mensagens restantes hoje: ${p.turns_left_today}.`)));
  app.append(h("section.tiles", {},
    stat(p.streak, p.streak === 1 ? "dia seguido" : "dias seguidos"),
    stat(p.conversations, p.conversations === 1 ? "conversa" : "conversas"),
    stat(p.sentences, `frases (${p.spoken} faladas)`),
    stat(p.accuracy == null ? "–" : `${p.accuracy}%`, "frases sem erro"),
    stat(`${p.vocab_learned}/${p.vocab_total}`, "palavras aprendidas")));
  if (!p.history.length) {
    app.append(h("div.empty", {}, h("p", {}, "Ainda não tem conversa para mostrar."), h("a.btn.primary", { href: "#/inicio" }, "Começar")));
    return;
  }
  const chart = h("div.chart", { role: "img", "aria-label": "Porcentagem de frases sem erro em cada conversa" },
    p.history.map((c) => h("div.bar", { title: `${c.scenario}: ${c.accuracy}% em ${c.turns} frases` },
      h("b", {}, `${c.accuracy}%`), h("i", { style: `height:${Math.max(4, c.accuracy) * 0.85}%` }), h("span", {}, c.emoji, h("small", {}, c.date)))));
  const tips = {
    "tempo verbal": "Repare no tempo da frase: ontem pede passado; depois de did/didn't, o verbo volta à forma básica.",
    "concordância": "He, she e it pedem -s no verbo do presente: she works, he goes.",
    "preposição": "Preposições mudam do português: depend on, on Monday, for 3 years.",
    "artigo": "Profissões pedem artigo: I am a student.",
    "falso cognato": "Cuidado com traduções literais: I am 22 years old, there is/are.",
    "vocabulário": "Algumas palavras não têm plural (information, advice) ou mudam de verbo (ask a question).",
    "estrutura": "Algumas estruturas mudam: I agree (sem am), cheaper em vez de more cheap.",
    "ordem das palavras": "Em inglês o adjetivo vem antes do substantivo: a big house.",
    "ortografia": "O pronome I é sempre maiúsculo."
  };
  app.append(h("section.two", {},
    h("div.panel", {}, h("h3", {}, "Frases sem erro por conversa"), chart),
    h("div.panel", {}, h("h3", {}, "Seus erros mais comuns"),
      p.errors_by_type.length ? h("ul.errtypes", {}, p.errors_by_type.map(([t, n]) => h("li", {}, h("div", {}, h("b", {}, t), h("span", {}, ` ${n}×`)), h("p", {}, tips[t] || "")))) : h("p.sub", {}, "Nenhum erro registrado ainda."))));
}

router();
