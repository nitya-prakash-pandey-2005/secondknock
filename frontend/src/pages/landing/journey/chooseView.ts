export interface DeviceFacts {
  reducedMotion: boolean;
  saveData: boolean;
  /** `slow`: drawn by the processor. `none`: not available. */
  webgl: "fast" | "slow" | "none";
  /** Missing where the browser does not tell, as in Safari. */
  memoryGb?: number;
  cores?: number;
  connection?: string;
}

/** The 3D journey is decoration, so any sign of trouble means the still picture. */
export function chooseView(device: DeviceFacts): "3d" | "still" {
  const slowDevice = (device.memoryGb ?? 8) < 4 || (device.cores ?? 8) < 4;
  const slowNetwork = ["slow-2g", "2g", "3g"].includes(device.connection ?? "");
  const fits = device.webgl === "fast" && !device.reducedMotion && !device.saveData && !slowDevice && !slowNetwork;
  return fits ? "3d" : "still";
}

/**
 * Judges the real speed after 30 frames. The middle value is used, because one long frame
 * while things load says nothing.
 */
export function isTooSlow(frameTimesMs: readonly number[]): boolean {
  if (frameTimesMs.length < 30) return false;
  const sorted = [...frameTimesMs].sort((a, b) => a - b);
  return (sorted[Math.floor(sorted.length / 2)] ?? 0) > 60;
}

/** Names of the programs that imitate a graphics chip on the processor. */
export function drawsWithProcessor(rendererName: string): boolean {
  return /swiftshader|llvmpipe|softpipe|software|basic render/i.test(rendererName);
}
