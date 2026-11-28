(() => {
  if (window.__greenlight) return;
  window.__greenlight = true;

  const me = document.currentScript;
  let origin = "http://localhost:8787";
  try {
    if (me && me.src) origin = new URL(me.src).origin;
  } catch (e) {}
  const target = (me && me.dataset.target) || "toolshop";
  const mock = (me && me.dataset.mock === "1") || new URLSearchParams(location.search).has("mock");
  const KEY = "greenlight:" + target;
  const warm = () => {
    if (mock || state.ticket) return;
    fetch(origin + "/api/warm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target }),
    }).catch(() => {});
  };

  const load = () => {
    try {
      return JSON.parse(sessionStorage.getItem(KEY) || "{}");
    } catch (e) {
      return {};
    }
  };
  const state = Object.assign({ open: false, ticket: null }, load());
  const save = () => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify(state));
    } catch (e) {}
  };

  const host = document.createElement("div");
  host.id = "greenlight-widget";
  host.style.cssText = "all:initial;position:fixed;z-index:2147483000;right:0;bottom:0;width:0;height:0;";
  const root = host.attachShadow({ mode: "open" });

  root.innerHTML = `
<style>
:host {
  all: initial;
  --ink: oklch(25% 0.022 268);
  --paper: oklch(99.4% 0.003 95);
  --mint: oklch(81% 0.105 162);
  --mint-hover: color-mix(in oklch, oklch(81% 0.105 162), oklch(25% 0.022 268) 10%);
  --overlay: 0 0 0 1px oklch(25% 0.022 268 / 0.11), 0 20px 48px -16px oklch(25% 0.022 268 / 0.14), 0 4px 12px -6px oklch(25% 0.022 268 / 0.08);
  --ease: cubic-bezier(0.2, 0, 0, 1);
}
* { box-sizing: border-box; }
.bubble {
  position: fixed; right: 16px; bottom: 16px; width: 64px; height: 64px;
  border-radius: 999px; border: 0; padding: 0; cursor: pointer;
  background: var(--mint); color: var(--ink);
  display: grid; place-items: center;
  box-shadow: var(--overlay);
  transition: background-color 120ms var(--ease);
  -webkit-tap-highlight-color: transparent;
}
.bubble:hover { background: var(--mint-hover); }
.bubble:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }
.bubble svg { width: 28px; height: 28px; position: absolute; transition: opacity 120ms var(--ease); }
.bubble .x { opacity: 0; }
.open .bubble .chat { opacity: 0; }
.open .bubble .x { opacity: 1; }
.panel {
  position: fixed; right: 16px; bottom: 92px;
  width: min(480px, calc(100vw - 32px)); height: min(560px, calc(100vh - 108px));
  border-radius: 22px; overflow: hidden; background: var(--paper);
  box-shadow: var(--overlay);
  opacity: 0; transform: translateY(8px); pointer-events: none; visibility: hidden;
  transition: opacity 160ms var(--ease), transform 160ms var(--ease), visibility 0s 160ms;
}
.open.wide .panel, .open.full .panel { transition: opacity 240ms var(--ease), transform 240ms var(--ease), width 320ms var(--ease), height 320ms var(--ease), right 320ms var(--ease), bottom 320ms var(--ease), border-radius 320ms var(--ease); }
.wide .panel { height: min(800px, calc(100vh - 108px)); }
.full .panel { right: 0; bottom: 0; width: 100vw; height: 100vh; border-radius: 0; }
.open .panel { opacity: 1; transform: none; pointer-events: auto; visibility: visible; transition: opacity 240ms var(--ease), transform 240ms var(--ease); }
iframe { width: 100%; height: 100%; border: 0; display: block; background: var(--paper); }
.toast {
  position: fixed; right: 92px; bottom: 28px; padding: 12px 18px; border-radius: 16px;
  background: var(--paper); color: var(--ink);
  font: 500 14px/20px ui-rounded, "SF Pro Rounded", ui-sans-serif, system-ui, sans-serif; white-space: nowrap;
  box-shadow: var(--overlay);
  opacity: 0; pointer-events: none;
  transition: opacity 120ms var(--ease);
}
.said .toast { opacity: 1; transition-duration: 160ms; }
@media (prefers-reduced-motion: reduce) {
  .bubble, .panel, .toast, .bubble svg { transition: none; }
}
</style>
<div class="wrap">
  <div class="panel" role="dialog" aria-label="Help chat"></div>
  <div class="toast" role="status">Saved. This page now shows it.</div>
  <button class="bubble" type="button" aria-label="Open help chat" aria-expanded="false">
    <svg class="chat" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 3C6.9 3 3 6.5 3 10.9c0 2.4 1.2 4.6 3.1 6L5.4 21l4.2-2.3c.8.2 1.6.3 2.4.3 5.1 0 9-3.5 9-8.1S17.1 3 12 3z"/></svg>
    <svg class="x" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
  </button>
</div>`;

  const wrap = root.querySelector(".wrap");
  const panel = root.querySelector(".panel");
  const bubble = root.querySelector(".bubble");
  let frame = null;

  const src = () => {
    const u = new URL("/", origin);
    u.searchParams.set("embed", "1");
    u.searchParams.set("target", target);
    if (state.ticket) u.searchParams.set("t", state.ticket);
    if (mock) u.searchParams.set("mock", "1");
    return u.toString();
  };

  const render = () => {
    wrap.classList.toggle("open", state.open);
    bubble.setAttribute("aria-expanded", String(state.open));
    bubble.setAttribute("aria-label", state.open ? "Close help chat" : "Open help chat");
    if (state.open && !frame) {
      frame = document.createElement("iframe");
      frame.title = "Help chat";
      frame.allow = "autoplay; microphone; local-network-access";
      frame.src = src();
      panel.appendChild(frame);
    }
  };

  bubble.addEventListener("click", () => {
    state.open = !state.open;
    save();
    render();
  });

  window.addEventListener("message", (e) => {
    if (!frame || e.source !== frame.contentWindow) return;
    const m = e.data;
    if (!m || m.source !== "greenlight") return;
    if (m.type === "size") {
      wrap.classList.toggle("wide", m.mode !== "compact");
      wrap.classList.toggle("full", m.mode === "full");
    }
    if (m.type === "ticket" && m.id) {
      state.ticket = m.id;
      save();
    }
    if (m.type === "reload") {
      state.open = false;
      save();
      render();
      wrap.classList.add("said");
      setTimeout(() => wrap.classList.remove("said"), 6000);
      const shop = document.getElementById("greenlight-host-frame");
      if (shop && shop.tagName === "IFRAME") {
        const to = (me && me.dataset.after) || shop.src;
        shop.src = "about:blank";
        setTimeout(() => (shop.src = to), 60);
      } else location.reload();
    }
  });

  warm();
  setInterval(warm, 45000);

  const mount = () => {
    (document.body || document.documentElement).appendChild(host);
    render();
  };
  if (document.body) mount();
  else document.addEventListener("DOMContentLoaded", mount);
})();
