import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./app/App";
import { followTheme } from "./lib/theme";
import "./styles/tokens.css";
import "./styles/fonts.css";
import "./styles/base.css";
import "./ui/ui.css";
import "./ui/charts.css";
import "./app/shell.css";
import "./pages/landing/landing.css";

const root = document.getElementById("root");
if (!root) throw new Error("index.html has no #root element");
followTheme();
createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
