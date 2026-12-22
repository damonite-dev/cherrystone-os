// The Cherrystone website. Almost everything is plain files in ../site.
// The one thing that isn't: /api/specs, used by the "Will it run?" page.
// You type a computer's name, and Workers AI (Cloudflare's built-in AI,
// no API key needed) guesses its specs. The page shows the guess, lets
// you fix it, and decides yes / maybe / no itself with the real rules.

const MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";

const SYSTEM = `You identify computers by their name and give their usual specs from what you know.
Reply with JSON only.
- found: false if this isn't a real computer model you recognize (a random word, a phone, a game console, nonsense).
- name: the full proper model name.
- year: the year it first came out (a number).
- ram_gb: how much RAM it most commonly shipped with, in GB (a number, like 0.5, 1, 2, 4).
- cpu: the processor it most commonly had.
- bits: 64 if that processor can run 64-bit (x86-64) software, 32 if it can only run 32-bit, 0 if you don't know.
- kind: "pc" for Windows or Linux laptops, desktops and netbooks; "chromebook"; "mac"; "other" for tablets, phones, consoles and ARM computers.
- confident: true only if you are sure about this exact model, false if you are guessing.`;

const SCHEMA = {
  type: "object",
  properties: {
    found: { type: "boolean" },
    name: { type: "string" },
    year: { type: "number" },
    ram_gb: { type: "number" },
    cpu: { type: "string" },
    bits: { type: "number" },
    kind: { type: "string", enum: ["pc", "chromebook", "mac", "other"] },
    confident: { type: "boolean" }
  },
  required: ["found", "name", "year", "ram_gb", "cpu", "bits", "kind", "confident"]
};

function json(data, status = 200, extra = {}) {
  return new Response(JSON.stringify(data), {
    status, headers: { "content-type": "application/json; charset=utf-8", ...extra }
  });
}

// keep only sane values, so the page never shows something weird
function tidy(d) {
  if (!d || d.found === false) return { found: false };
  const num = (v, lo, hi) => (typeof v === "number" && v >= lo && v <= hi ? v : null);
  const str = (v, n) => (typeof v === "string" ? v.slice(0, n).trim() : "");
  return {
    found: true,
    name: str(d.name, 80),
    year: num(d.year, 1975, new Date().getFullYear()),
    ram_gb: num(d.ram_gb, 0.03, 256),
    cpu: str(d.cpu, 80),
    bits: d.bits === 64 || d.bits === 32 ? d.bits : 0,
    kind: ["pc", "chromebook", "mac", "other"].includes(d.kind) ? d.kind : "other",
    confident: d.confident === true
  };
}

async function specs(request, env, ctx) {
  if (request.method !== "POST") return json({ error: "use POST" }, 405);
  let name = "";
  try { name = String((await request.json()).name || ""); } catch (e) {}
  name = name.replace(/\s+/g, " ").trim().slice(0, 80);
  if (name.length < 3) return json({ error: "type your computer's name" }, 400);

  // same name = same answer, so remember answers for a week
  const key = new Request("https://cache.cherrystone/specs/" + encodeURIComponent(name.toLowerCase()));
  const cached = await caches.default.match(key);
  if (cached) return cached;

  let out;
  try {
    out = await env.AI.run(MODEL, {
      messages: [{ role: "system", content: SYSTEM }, { role: "user", content: name }],
      response_format: { type: "json_schema", json_schema: SCHEMA },
      max_tokens: 300,
      temperature: 0
    });
  } catch (e) {
    return json({ error: "the lookup isn't working right now" }, 503);
  }
  let d = out && out.response;
  if (typeof d === "string") {
    try { d = JSON.parse(d.slice(d.indexOf("{"), d.lastIndexOf("}") + 1)); } catch (e) { d = null; }
  }
  const res = json(tidy(d), 200, { "cache-control": "public, max-age=604800" });
  ctx.waitUntil(caches.default.put(key, res.clone()));
  return res;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/api/specs") return specs(request, env, ctx);
    return env.ASSETS.fetch(request);
  }
};
