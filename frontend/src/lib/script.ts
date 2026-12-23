/** The language tag for text in Hindi or Tamil letters. Roman letters keep the page's language. */
export function langOf(text: string): "hi" | "ta" | undefined {
  if (/\p{Script=Devanagari}/u.test(text)) return "hi";
  if (/\p{Script=Tamil}/u.test(text)) return "ta";
  return undefined;
}
