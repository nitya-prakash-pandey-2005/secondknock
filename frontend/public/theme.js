// Runs before anything is drawn, so nobody sees a flash of the other theme. It is a file of its own
// because the security policy allows no code inside the page. src/lib/theme.ts does the rest.
(() => {
  let chosen = null;
  try {
    chosen = localStorage.getItem("secondknock:theme");
  } catch {
    // Storage is blocked. The setting of the computer decides.
  }
  const isDark = chosen ? chosen === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = isDark ? "dark" : "light";
})();
