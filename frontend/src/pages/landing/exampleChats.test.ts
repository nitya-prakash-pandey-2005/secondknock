import { describe, expect, it } from "vitest";
import { CHAT_LANGUAGES, exampleChat } from "./exampleChats";

const DEVANAGARI = /\p{Script=Devanagari}/u;
const TAMIL = /\p{Script=Tamil}/u;

describe("example chats", () => {
  it("offers English, Hindi, Hinglish and Tamil", () => {
    expect(CHAT_LANGUAGES.map((l) => l.id)).toEqual(["en", "hi", "hinglish", "ta"]);
  });

  it("tells the same story in every language", () => {
    const shape = (id: (typeof CHAT_LANGUAGES)[number]["id"]) => exampleChat(id).map((m) => m.from);
    for (const { id } of CHAT_LANGUAGES) expect(shape(id)).toEqual(shape("en"));
  });

  it("uses the script each language is written in", () => {
    for (const m of exampleChat("hi")) expect(m.text).toMatch(DEVANAGARI);
    for (const m of exampleChat("ta")) expect(m.text).toMatch(TAMIL);
    for (const id of ["en", "hinglish"] as const)
      for (const m of exampleChat(id)) expect(m.text).toMatch(/^[\x20-\x7e]+$/);
  });

  it("says it is automated and how to stop, in the opening message", () => {
    const automated = { en: /automated/i, hi: /ऑटोमेटेड/, hinglish: /automated/i, ta: /தானியங்கி/ };
    for (const { id } of CHAT_LANGUAGES) {
      const opening = exampleChat(id)[0]?.text ?? "";
      expect(opening).toMatch(automated[id]);
      expect(opening).toContain("STOP");
    }
  });
});
