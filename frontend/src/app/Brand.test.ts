import { readFileSync } from "node:fs";
import { expect, it } from "vitest";

const shapes = (file: string) => [...readFileSync(file, "utf8").matchAll(/ d="([^"]+)"/g)].map((match) => match[1]);

it("draws the same mark on the pages as in the browser tab", () => {
  expect(shapes("public/favicon.svg")).toHaveLength(3);
  expect(shapes("src/app/Brand.tsx")).toEqual(shapes("public/favicon.svg"));
});
