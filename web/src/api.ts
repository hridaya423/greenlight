import sampleJson from "./sample-ticket.json";

export type TicketState =
  | "queued"
  | "working"
  | "filming"
  | "awaiting_approval"
  | "executing"
  | "done"
  | "denied"
  | "failed";

export type Step = {
  index: number;
  kind: string;
  tool_name: string;
  x?: number | null;
  y?: number | null;
  element?: string | null;
  text?: string | null;
  reasoning: string;
  screenshot?: string | null;
  page_url?: string | null;
  timestamp?: string | null;
};

export type Shot = {
  index: number;
  kind: "click" | "type" | "approval" | "proof";
  image: string;
  x?: number | null;
  y?: number | null;
  element?: string | null;
  typed?: string | null;
  caption: string;
  audio?: string | null;
  duration_ms: number;
  page_url?: string | null;
};

export type Film = {
  ticket_id: string;
  question: string;
  language: string;
  title: string;
  shots: Shot[];
  total_duration_ms: number;
};

export type RunMetrics = { steps: number; seconds: number; input_tokens: number };

export type Ticket = {
  id: string;
  question: string;
  target: string;
  language: string;
  customer: string;
  state: TicketState;
  created_at: string;
  session_id?: string | null;
  agent_view_url?: string | null;
  live_steps: Step[];
  film?: Film | null;
  approval?: { summary: string; final_button: string; x?: number | null; y?: number | null } | null;
  result?: { verified: boolean; confirmation_text: string; proof_image?: string | null } | null;
  metrics: { run?: RunMetrics | null; remembered: boolean; baseline?: RunMetrics | null };
  route_repaired: boolean;
  error?: string | null;
};

export type Preset = { question: string; language: string };
export type Workspace = { key: string; name: string; kind: string; site: string; presets: Preset[]; routes_learned: number };
export type Config = { default: string; targets: Workspace[] };
export type Stats = {
  finished: number;
  verified: number;
  products: number;
  cold_steps: number | null;
  remembered_steps: number | null;
  healed: number | null;
};

export const BRAND = "Greenlight";

export const mock = new URLSearchParams(location.search).has("mock");

async function http<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json();
}

const sample = sampleJson as unknown as Ticket;
const shot = (n: number) => `/media/runs/sample/shots/${String(n).padStart(2, "0")}.png`;
const ago = (s: number) => new Date(Date.now() - s * 1000).toISOString();

const coldSteps: Step[] = [
  { index: 0, kind: "navigate", tool_name: "go_to_web", reasoning: "Open the store admin to find where manufacturers live.", screenshot: shot(0) },
  { index: 1, kind: "wait", tool_name: "wait_web", reasoning: "The admin is behind a security check. Waiting for it to load.", screenshot: shot(1) },
  { index: 2, kind: "click", tool_name: "click_web", x: 0.144, y: 0.281, element: "Verify you are human checkbox", reasoning: "Tick the verification box to reach the admin.", screenshot: shot(2) },
  { index: 3, kind: "wait", tool_name: "wait_web", reasoning: "Signing in with the demo account.", screenshot: shot(3) },
  ...sample.film!.shots.map((s, i) => ({
    index: 4 + i,
    kind: s.kind === "approval" ? "tool" : s.kind,
    tool_name: s.kind === "approval" ? "request_approval" : s.kind === "type" ? "write" : "click_web",
    x: s.x,
    y: s.y,
    element: s.element,
    text: s.typed,
    reasoning:
      s.kind === "approval"
        ? "The form is complete. Stopping before Save to ask the customer."
        : `${s.caption.replace(/\.$/, "")}, the next step toward adding the manufacturer.`,
    screenshot: s.image,
  })),
];

const doneResult = {
  verified: true,
  confirmation_text: "The new manufacturer has been added successfully.",
  proof_image: shot(9),
};

const store: Ticket[] = [
  { ...sample, created_at: ago(240) },
  {
    ...sample,
    id: "m-done",
    question: "How do I add a new manufacturer called Northwind Test?",
    state: "done",
    created_at: ago(1500),
    result: doneResult,
    metrics: {
      run: { steps: 5, seconds: 41, input_tokens: 52000 },
      remembered: true,
      baseline: { steps: 14, seconds: 98, input_tokens: 120000 },
    },
  },
  {
    ...sample,
    id: "m-denied",
    question: "Comment ajouter un fabricant appelé Northwind Test ?",
    language: "fr",
    state: "denied",
    created_at: ago(2600),
  },
  {
    ...sample,
    id: "m-failed",
    question: "How do I refund order 1042?",
    state: "failed",
    created_at: ago(3900),
    film: null,
    approval: null,
    error: "The agent could not find order 1042 in the Orders list. Nothing was changed in your account.",
  },
];

const workspaces: Workspace[] = [
  {
    key: "toolshop",
    name: "Tool Shop",
    kind: "Online shop",
    site: "practicesoftwaretesting.com",
    routes_learned: 0,
    presets: [
      { question: "How do I add my phone number 07700900123 to my account?", language: "en" },
      { question: "I just moved to 221B Baker Street, London. How do I change my address?", language: "en" },
    ],
  },
  {
    key: "zendesk",
    name: "Zendesk Admin Center",
    kind: "Helpdesk",
    site: "northwind.zendesk.com",
    routes_learned: 3,
    presets: [
      { question: "How do I create a group called Northwind Support?", language: "en" },
      { question: "How do I create a macro called Northwind Thanks?", language: "en" },
    ],
  },
  {
    key: "nopcommerce",
    name: "nopCommerce admin",
    kind: "Store back office",
    site: "admin-demo.nopcommerce.com",
    routes_learned: 1,
    presets: [
      { question: "How do I add a new manufacturer called Northwind Test?", language: "en" },
      { question: "How do I create a 10% discount called Northwind Test?", language: "en" },
      { question: "Comment ajouter un fabricant appelé Northwind Test ?", language: "fr" },
    ],
  },
  {
    key: "orangehrm",
    name: "OrangeHRM",
    kind: "HR software",
    site: "opensource-demo.orangehrmlive.com",
    routes_learned: 0,
    presets: [
      { question: "How do I add a new employee called Northwind Tester?", language: "en" },
      { question: "How do I add a job title called Northwind Analyst?", language: "en" },
    ],
  },
];

const broken = new Set<string>();
const SAVED = "greenlight:mock";
const saved = (() => {
  try {
    return JSON.parse(sessionStorage.getItem(SAVED) ?? "[]") as Ticket[];
  } catch {
    return [];
  }
})();
store.unshift(...saved);
let seq = saved.length;
const persist = () => {
  try {
    sessionStorage.setItem(SAVED, JSON.stringify(store.filter((t) => /^m-\d+$/.test(t.id))));
  } catch {}
};

function patch(id: string, p: Partial<Ticket>) {
  const t = store.find((x) => x.id === id);
  if (t) Object.assign(t, p);
}

function simulate(t: Ticket) {
  const remembered = store.some((x) => x.id !== t.id && x.state === "done" && x.question === t.question);
  const repaired = remembered && broken.delete(t.target);
  const steps = remembered && !repaired ? coldSteps.slice(4) : coldSteps;
  const every = 1300;
  t.state = "working";
  t.agent_view_url = "https://agp.eu.hcompany.ai";
  t.route_repaired = repaired;
  t.metrics = { remembered, run: null, baseline: remembered ? { steps: 9, seconds: 98, input_tokens: 120000 } : null };
  steps.forEach((s, i) => setTimeout(() => t.live_steps.push({ ...s, index: i }), 400 + i * every));
  const filmAt = 400 + steps.length * every + 600;
  setTimeout(() => patch(t.id, { state: "filming" }), filmAt);
  setTimeout(
    () =>
      patch(t.id, {
        state: "awaiting_approval",
        film: { ...sample.film!, ticket_id: t.id, question: t.question },
        approval: sample.approval,
        metrics: {
          ...t.metrics,
          run: { steps: steps.length, seconds: Math.round((filmAt / 1000) * 7), input_tokens: steps.length * 11800 },
        },
      }),
    filmAt + 3200,
  );
}

const mockApi = {
  stats: async (): Promise<Stats> => ({ finished: 15, verified: 14, products: 3, cold_steps: 12.4, remembered_steps: 8.7, healed: 1 }),
  config: async (): Promise<Config> => ({ default: "nopcommerce", targets: workspaces.map((w) => ({ ...w })) }),
  list: async () => store.map((t) => ({ ...t })),
  get: async (id: string) => {
    const t = store.find((x) => x.id === id);
    if (!t) throw new Error("not found");
    persist();
    return { ...t, live_steps: [...t.live_steps] };
  },
  warm: async (_target: string): Promise<unknown> => ({ ok: true }),
  create: async (question: string, language: string, target: string) => {
    const t: Ticket = {
      id: `m-${++seq}`,
      question,
      target,
      language,
      customer: "Alex at Northwind",
      state: "queued",
      created_at: new Date().toISOString(),
      live_steps: [],
      metrics: { remembered: false },
      route_repaired: false,
    };
    store.unshift(t);
    simulate(t);
    return { ...t };
  },
  approve: async (id: string) => {
    patch(id, { state: "executing" });
    setTimeout(() => {
      const t = store.find((x) => x.id === id)!;
      if (!t.metrics.remembered) workspaces.find((w) => w.key === t.target)!.routes_learned++;
      patch(id, { state: "done", result: doneResult });
    }, 4500);
    return mockApi.get(id);
  },
  deny: async (id: string) => {
    patch(id, { state: "denied" });
    return mockApi.get(id);
  },
  breakRoutes: async (target: string) => {
    broken.add(target);
    return { changed: 1 };
  },
  addTarget: async (url: string, name: string): Promise<Config> => {
    const site = new URL(url.includes("://") ? url : `https://${url}`).host.replace(/^www\./, "");
    workspaces.push({ key: site, name: name.trim() || site, kind: "Added just now", site, presets: [], routes_learned: 0 });
    return mockApi.config();
  },
};

const realApi: typeof mockApi = {
  stats: () => http("/api/stats"),
  config: () => http("/api/config"),
  list: () => http("/api/tickets"),
  get: (id) => http(`/api/tickets/${id}`),
  create: (question, language, target) => http("/api/tickets", { question, language, target }),
  warm: (target) => http("/api/warm", { target }),
  approve: (id) => http(`/api/tickets/${id}/approve`, {}),
  deny: (id) => http(`/api/tickets/${id}/deny`, {}),
  breakRoutes: (target) => http("/api/routes/break", { target }),
  addTarget: (url, name) => http("/api/targets", { url, name }),
};

export const api = mock ? mockApi : realApi;
