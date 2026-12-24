import type { Brand, Chat, ConversationPage, Detail, EvalRun, Language, Me, Metrics, Reason } from "./contract";

const READ_MS = 20_000;
/** A message is answered after the courier write, and the server allows that 90 seconds. */
const WRITE_MS = 95_000;

/** Every failed call becomes this. `status` 0 means that no answer arrived at all. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    /** Seconds the server asked us to wait. */
    readonly retryAfter?: number,
  ) {
    super(message);
  }

  /** The server may or may not have acted, or could not act just now. Asking again may work. */
  get temporary(): boolean {
    return this.status === 0 || this.status === 408 || this.status === 429 || this.status >= 500;
  }
}

export const messageOf = (error: unknown) =>
  error instanceof ApiError ? error.message : "Something went wrong on this page. Reload it and try again.";

let csrfToken: string | null = null;
let signedOut: () => void = () => {};

/** Called when the server no longer knows this session. */
export function onSignedOut(callback: () => void) {
  signedOut = callback;
}

export function forgetSession() {
  csrfToken = null;
}

interface Call {
  method?: "GET" | "POST" | "PUT";
  body?: unknown;
  signal?: AbortSignal;
  /** An answer that is not JSON, such as a file. */
  file?: boolean;
}

function send(path: string, { method = "GET", body, signal }: Call): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET" && csrfToken) headers["X-CSRF-Token"] = csrfToken;
  const limit = AbortSignal.timeout(method === "GET" ? READ_MS : WRITE_MS);
  return fetch(path, {
    method,
    headers,
    credentials: "same-origin",
    cache: "no-store",
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: signal ? AbortSignal.any([signal, limit]) : limit,
  });
}

async function readError(response: Response): Promise<ApiError> {
  const wait = Number(response.headers.get("Retry-After"));
  const retryAfter = Number.isFinite(wait) && wait > 0 ? wait : undefined;
  try {
    const { error } = (await response.json()) as { error: { code: string; message: string } };
    if (typeof error.code === "string" && typeof error.message === "string")
      return new ApiError(response.status, error.code, error.message, retryAfter);
  } catch {
    // Not our shape: for example a page from the proxy while the server restarts.
  }
  return new ApiError(response.status, "bad_answer", "The server could not answer. Try again in a moment.", retryAfter);
}

async function call<T>(path: string, options: Call = {}, mayRenew = true): Promise<T> {
  let response: Response;
  try {
    response = await send(path, options);
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiError(0, "no_connection", "No answer from SecondKnock. Check your connection.");
  }
  if (response.ok) {
    if (response.status === 204) return undefined as T;
    try {
      return (await (options.file ? response.blob() : response.json())) as T;
    } catch {
      // The connection broke in the middle of the answer.
      throw new ApiError(0, "no_connection", "The answer from SecondKnock was cut off. Check your connection.");
    }
  }
  const error = await readError(response);
  // Signing in again in another tab changes the token. The server refused before doing anything,
  // so the same call can go again with the new one.
  if (error.code === "csrf" && mayRenew) {
    const before = csrfToken;
    await me();
    if (csrfToken !== before) return call<T>(path, options, false);
  }
  if (error.status === 401 && error.code !== "wrong_login") signedOut();
  throw error;
}

async function remember(answer: Promise<Me>): Promise<Me> {
  const user = await answer;
  csrfToken = user.csrf_token;
  return user;
}

const me = () => remember(call<Me>("/api/auth/me", {}, false));

function query(values: Record<string, string | undefined>): string {
  const given = Object.entries(values).filter((pair): pair is [string, string] => Boolean(pair[1]));
  return given.length ? `?${new URLSearchParams(given)}` : "";
}

const CONSOLE = "/api/console";
const conversation = (ref: string) => `${CONSOLE}/conversations/${encodeURIComponent(ref)}`;
const chat = (id: string) => `/api/chat/${encodeURIComponent(id)}`;

export interface ConversationFilter {
  status?: string;
  reason?: string;
  language?: string;
  brand_id?: string;
  needs_human?: string;
  awb?: string;
  cursor?: string;
}

export interface Period {
  from: string;
  to: string;
}

export const EVENTS_URL = `${CONSOLE}/events`;

export const api = {
  me,
  login: (login: string, password: string) =>
    remember(call<Me>("/api/auth/login", { method: "POST", body: { login, password } })),
  guest: () => remember(call<Me>("/api/auth/guest", { method: "POST" })),
  logout: () => call<void>("/api/auth/logout", { method: "POST" }),

  conversations: (filter: ConversationFilter, signal?: AbortSignal) =>
    call<ConversationPage>(`${CONSOLE}/conversations${query({ ...filter })}`, { signal }),
  conversation: (ref: string, signal?: AbortSignal) => call<Detail>(conversation(ref), { signal }),
  takeOver: (ref: string, version: number) =>
    call<Detail>(`${conversation(ref)}/takeover`, { method: "POST", body: { version } }),
  giveBack: (ref: string, version: number) =>
    call<Detail>(`${conversation(ref)}/return`, { method: "POST", body: { version } }),
  reply: (ref: string, text: string, client_message_id: string) =>
    call<Detail>(`${conversation(ref)}/messages`, { method: "POST", body: { text, client_message_id } }),

  metrics: (period: Period, brand_id: string | undefined, signal?: AbortSignal) =>
    call<Metrics>(`${CONSOLE}/metrics${query({ ...period, brand_id })}`, { signal }),
  exportCsv: (period: Period) => call<Blob>(`${CONSOLE}/export.csv${query({ ...period })}`, { file: true }),
  quality: (signal?: AbortSignal) => call<{ items: EvalRun[] }>(`${CONSOLE}/quality`, { signal }),
  brands: (signal?: AbortSignal) => call<{ items: Brand[] }>(`${CONSOLE}/brands`, { signal }),
  saveBrand: ({ id, ...brand }: Brand) =>
    call<Brand>(`${CONSOLE}/brands/${encodeURIComponent(id)}`, { method: "PUT", body: brand }),

  startChat: (reason: Reason, language: Language) =>
    call<Chat>("/api/chat", { method: "POST", body: { reason, language } }),
  chat: (id: string, signal?: AbortSignal) => call<Chat>(chat(id), { signal }),
  say: (id: string, text: string, client_message_id: string) =>
    call<Chat>(`${chat(id)}/messages`, { method: "POST", body: { text, client_message_id } }),
};
