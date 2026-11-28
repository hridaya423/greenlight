import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { BRAND } from "./api";
import "./quartz/tokens.css";
import "./quartz/base.css";
import "./soft.css";

document.title = BRAND;
document.body.classList.add("quartz");

const desk = new URLSearchParams(location.search).has("desk");
const chatCss = Object.values(import.meta.glob("./chat.css"));

Promise.all([...chatCss.map((load) => load()), desk && import("./desk.css")]).then(() =>
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  ),
);
