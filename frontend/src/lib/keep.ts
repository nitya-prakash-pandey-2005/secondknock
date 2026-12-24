/**
 * Small values that must survive a reload of this tab, and nothing longer. A browser may refuse
 * storage, so there is always a copy in memory.
 */
const PREFIX = "secondknock:";
const memory = new Map<string, string>();

export function keep(key: string, value: unknown) {
  const text = JSON.stringify(value);
  memory.set(key, text);
  try {
    sessionStorage.setItem(PREFIX + key, text);
  } catch {
    // Blocked or full. The copy in memory still works until the page is reloaded.
  }
}

export function kept<T>(key: string): T | null {
  let text = memory.get(key) ?? null;
  try {
    text = sessionStorage.getItem(PREFIX + key) ?? text;
    return text === null ? null : (JSON.parse(text) as T);
  } catch {
    return null;
  }
}

export function drop(key: string) {
  memory.delete(key);
  try {
    sessionStorage.removeItem(PREFIX + key);
  } catch {
    // Nothing was stored.
  }
}

/** Forgets every value whose key starts like this. */
export function dropAll(start: string) {
  for (const key of [...memory.keys()]) if (key.startsWith(start)) drop(key);
  try {
    for (const key of Object.keys(sessionStorage)) if (key.startsWith(PREFIX + start)) sessionStorage.removeItem(key);
  } catch {
    // Nothing was stored.
  }
}
