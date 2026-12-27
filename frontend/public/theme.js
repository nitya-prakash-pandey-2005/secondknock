// Runs before anything is drawn, so nobody sees a flash of the other theme. It is a file of its own
// because the security policy allows no code inside the page. src/lib/theme.ts does the rest.
(() => {
  let chosen = null;
  try {
    chosen = localStorage.getItem("secondknock:theme");
  } catch {
    // Storage is blocked, so there is no choice to keep.
  }
  // Light, until somebody chooses the dark one.
  document.documentElement.dataset.theme = chosen === "dark" ? "dark" : "light";
})();
