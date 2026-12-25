import { defineConfig } from "@playwright/test";

const BUILT = "http://localhost:4173";
const DEVELOPMENT = "http://localhost:5174";
const phone = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true };
const desktop = { viewport: { width: 1440, height: 900 } };

// The gallery needs the development server. The pictures are made for people, on request:
// set PICTURES to the folder they should go to, or FRAMES for the two films of the README.
const OTHERS = [
  "gallery.spec.ts",
  ...(process.env.PICTURES ? [] : ["pictures.spec.ts"]),
  ...(process.env.FRAMES ? [] : ["walk.spec.ts"]),
];

export default defineConfig({
  testDir: "e2e",
  forbidOnly: !!process.env.CI,
  // Two browsers at once is what a laptop or a small CI machine can hold.
  workers: 2,
  reporter: "list",
  use: {
    baseURL: BUILT,
    trace: "retain-on-failure",
    launchOptions: { args: ["--enable-unsafe-swiftshader"] },
  },
  projects: [
    { name: "phone", testIgnore: OTHERS, use: phone },
    { name: "desktop", testIgnore: OTHERS, use: desktop },
    { name: "gallery-phone", testMatch: "gallery.spec.ts", use: { ...phone, baseURL: DEVELOPMENT } },
    { name: "gallery-desktop", testMatch: "gallery.spec.ts", use: { ...desktop, baseURL: DEVELOPMENT } },
  ],
  webServer: [
    { command: "npm run preview -- --port 4173 --strictPort", url: BUILT },
    { command: "npm run dev -- --port 5174 --strictPort", url: DEVELOPMENT },
  ],
});
