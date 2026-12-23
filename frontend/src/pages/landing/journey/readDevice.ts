import { type DeviceFacts, drawsWithProcessor } from "./chooseView";

// Not in TypeScript's list, because Safari and Firefox do not have them.
interface BrowserHints {
  deviceMemory?: number;
  connection?: { saveData?: boolean; effectiveType?: string };
}

/**
 * `slow` means the browser draws with the processor instead of a graphics chip.
 * The renderer says so in its name.
 */
function readWebgl(): DeviceFacts["webgl"] {
  const gl = document.createElement("canvas").getContext("webgl2");
  if (!gl) return "none";
  const names = gl.getExtension("WEBGL_debug_renderer_info");
  const renderer = String(gl.getParameter(names ? names.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  gl.getExtension("WEBGL_lose_context")?.loseContext();
  return drawsWithProcessor(renderer) ? "slow" : "fast";
}

export function readDevice(): DeviceFacts {
  const { deviceMemory, connection } = navigator as Navigator & BrowserHints;
  return {
    reducedMotion: matchMedia("(prefers-reduced-motion: reduce)").matches,
    saveData: connection?.saveData === true || matchMedia("(prefers-reduced-data: reduce)").matches,
    webgl: readWebgl(),
    memoryGb: deviceMemory,
    cores: navigator.hardwareConcurrency,
    connection: connection?.effectiveType,
  };
}
