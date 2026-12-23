import { describe, expect, it } from "vitest";
import { chooseView, type DeviceFacts, drawsWithProcessor, isTooSlow } from "./chooseView";

const capable: DeviceFacts = {
  reducedMotion: false,
  saveData: false,
  webgl: "fast",
  memoryGb: 8,
  cores: 8,
  connection: "4g",
};

describe("chooseView", () => {
  it("shows the 3D journey on a capable device", () => {
    expect(chooseView(capable)).toBe("3d");
  });

  it("shows it when the browser does not say how strong the device is, as Safari does", () => {
    const { memoryGb: _m, cores: _c, connection: _n, ...safari } = capable;
    expect(chooseView(safari)).toBe("3d");
  });

  it.each<[string, Partial<DeviceFacts>]>([
    ["reduced motion", { reducedMotion: true }],
    ["data saver", { saveData: true }],
    ["no WebGL", { webgl: "none" }],
    ["WebGL drawn by the processor", { webgl: "slow" }],
    ["little memory", { memoryGb: 2 }],
    ["few cores", { cores: 2 }],
    ["a 3G connection", { connection: "3g" }],
    ["a 2G connection", { connection: "slow-2g" }],
  ])("keeps the still picture for %s", (_name, change) => {
    expect(chooseView({ ...capable, ...change })).toBe("still");
  });
});

describe("drawsWithProcessor", () => {
  it.each([
    "ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)",
    "llvmpipe (LLVM 15.0.7, 256 bits)",
    "Microsoft Basic Render Driver",
  ])("recognises %s", (name) => expect(drawsWithProcessor(name)).toBe(true));

  it.each(["Adreno (TM) 619", "Mali-G57 MC2", "Apple GPU", "ANGLE (Intel, Intel(R) UHD Graphics Direct3D11)"])(
    "accepts %s",
    (name) => expect(drawsWithProcessor(name)).toBe(false),
  );
});

describe("isTooSlow", () => {
  it("accepts 30 frames a second and one long frame while loading", () => {
    expect(isTooSlow([400, ...Array<number>(40).fill(33)])).toBe(false);
  });
  it("gives up when most frames take longer than 60 ms", () => {
    expect(isTooSlow(Array<number>(40).fill(80))).toBe(true);
  });
  it("waits for enough frames before judging", () => {
    expect(isTooSlow([500, 500])).toBe(false);
  });
});
