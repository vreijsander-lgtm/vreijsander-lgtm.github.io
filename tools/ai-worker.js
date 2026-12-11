// Cloudflare Worker voor het hulpje op mijn portfolio.
// Het stuurt de vraag door naar Groq. De sleutel staat als geheim (GROQ_KEY) in Cloudflare, niet in de website.
// Optioneel: zet een variabele MODEL om een ander Groq-model te kiezen.

const ALLOWED = ["https://vreijsander-lgtm.github.io", "http://127.0.0.1:8765"];
// Groq haalt soms modellen weg. Daarom kiest de Worker zelf een slim chatmodel uit de lijst van Groq (beste eerst).
const PREFER = [/gpt-oss-120b/, /kimi-k2/, /llama.*70b/, /qwen3.*(32|27)b/, /llama-4-maverick/, /qwen/, /gpt-oss/];
const SKIP = /whisper|tts|guard|embed|orpheus|playai|vision|audio|compound|safeguard/i;
let picked = null;
const bad = new Set(); // modellen waar dit account geen toegang toe heeft

async function listModels(key) {
  const r = await fetch("https://api.groq.com/openai/v1/models", { headers: { "Authorization": `Bearer ${key}` } });
  const ids = ((await r.json().catch(() => ({}))).data || []).filter(m => m.active !== false).map(m => m.id).filter(id => !SKIP.test(id));
  const sorted = [];
  for (const re of PREFER) for (const id of ids) if (re.test(id) && !sorted.includes(id)) sorted.push(id);
  return sorted;
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";
    const cors = {
      "Access-Control-Allow-Origin": ALLOWED.includes(origin) ? origin : ALLOWED[0],
      "Access-Control-Allow-Methods": "POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Vary": "Origin",
    };
    const reply = (obj, status = 200) =>
      new Response(JSON.stringify(obj), { status, headers: { ...cors, "Content-Type": "application/json" } });

    if (request.method === "OPTIONS") return new Response(null, { headers: cors });
    if (request.method !== "POST") return reply({ error: "Alleen POST", versie: 4 }, 405);
    if (!ALLOWED.includes(origin)) return reply({ error: "Niet toegestaan" }, 403);
    if (!env.GROQ_KEY) return reply({ error: "GROQ_KEY ontbreekt" }, 500);

    let body;
    try { body = await request.json(); } catch { return reply({ error: "Geen geldige JSON" }, 400); }
    const messages = Array.isArray(body.messages) ? body.messages : [];
    // niet te groot: hooguit 12 berichten, systeem-tekst tot 20.000 tekens, andere tot 1.000
    const clean = messages.slice(-12)
      .filter(m => m && ["system", "user", "assistant"].includes(m.role) && typeof m.content === "string")
      .map(m => ({ role: m.role, content: m.content.slice(0, m.role === "system" ? 20000 : 1000) }));
    if (!clean.some(m => m.role === "user")) return reply({ error: "Geen vraag" }, 400);

    const list = env.MODEL ? [env.MODEL] : [...new Set([picked, ...(await listModels(env.GROQ_KEY))])].filter(m => m && !bad.has(m));
    const tried = [];
    let last = { status: 502, error: "Geen model gevonden" };
    for (const model of list.slice(0, 6)) {
      tried.push(model);
      const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
        method: "POST",
        headers: { "Authorization": `Bearer ${env.GROQ_KEY}`, "Content-Type": "application/json" },
        body: JSON.stringify({ model, messages: clean, max_tokens: 600, temperature: 0.4 }),
      });
      const d = await r.json().catch(() => ({}));
      const text = d?.choices?.[0]?.message?.content;
      if (r.ok && text) { picked = model; return reply({ text, model }); }
      last = { status: r.status, error: d?.error?.message || "fout" };
      if (!/model/i.test(last.error)) break; // geen modelprobleem: niet verder proberen
      bad.add(model); if (picked === model) picked = null;
    }
    return reply({ error: last.error, tried, versie: 4 }, last.status === 429 ? 429 : 502);
  },
};
