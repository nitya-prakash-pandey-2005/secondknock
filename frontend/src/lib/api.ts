import type {
  AnswerCall,
  Brand,
  BrandList,
  BrandSettings,
  CallStep,
  Chat,
  Choices,
  ConversationPage,
  Credentials,
  Detail,
  EndCall,
  Me,
  Metrics,
  NewChat,
  NewMessage,
  Overview,
  PersonAction,
  PersonMessage,
  PhoneNumber,
  Quality,
  Seen,
  Story,
  TelegramDoor,
  WhatsAppDoor,
} from "./contract";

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
  /** One turn of a call, as bare 16-bit samples. It goes instead of a body. */
  sound?: ArrayBuffer;
  /** The request goes on when the page is closed. */
  keepalive?: boolean;
  signal?: AbortSignal;
  /** What to read from a good answer. `nothing` hangs up at once. */
  take?: "json" | "file" | "nothing";
}

function send(path: string, { method = "GET", body, sound, keepalive, signal }: Call): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (sound) headers["Content-Type"] = "audio/pcm";
  if (method !== "GET" && csrfToken) headers["X-CSRF-Token"] = csrfToken;
  const limit = AbortSignal.timeout(method === "GET" ? READ_MS : WRITE_MS);
  return fetch(path, {
    method,
    headers,
    credentials: "same-origin",
    cache: "no-store",
    keepalive,
    body: sound ?? (body === undefined ? undefined : JSON.stringify(body)),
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
    if (options.take === "nothing") {
      void response.body?.cancel();
      return undefined as T;
    }
    try {
      return (await (options.take === "file" ? response.blob() : response.json())) as T;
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
  outcome?: string;
  disputed?: string;
  /** Only those whose first message from us went out on this day or later. */
  from?: string;
  cursor?: string;
}

export interface Period {
  from: string;
  to: string;
}

export const EVENTS_URL = `${CONSOLE}/events`;

const post = <T>(path: string, body?: unknown) => call<T>(path, { method: "POST", body });

export const api = {
  me,
  login: (who: Credentials) => remember(post<Me>("/api/auth/login", who)),
  guest: () => remember(post<Me>("/api/auth/guest")),
  logout: () => post<void>("/api/auth/logout"),

  conversations: (filter: ConversationFilter, signal?: AbortSignal) =>
    call<ConversationPage>(`${CONSOLE}/conversations${query({ ...filter })}`, { signal }),
  conversation: (ref: string, signal?: AbortSignal) => call<Detail>(conversation(ref), { signal }),
  takeOver: (ref: string, seen: Seen) => post<Detail>(`${conversation(ref)}/takeover`, seen),
  giveBack: (ref: string, seen: Seen) => post<Detail>(`${conversation(ref)}/return`, seen),
  reply: (ref: string, message: PersonMessage) => post<Detail>(`${conversation(ref)}/messages`, message),
  choices: (ref: string, signal?: AbortSignal) => call<Choices>(`${conversation(ref)}/choices`, { signal }),
  act: (ref: string, action: PersonAction) => post<Detail>(`${conversation(ref)}/actions`, action),
  /** Read from the courier at this moment. Keep it on the screen only. */
  phoneNumber: (ref: string) => post<PhoneNumber>(`${conversation(ref)}/number`),
  story: (ref: string, signal?: AbortSignal) => call<Story>(`${conversation(ref)}/story`, { signal }),
  /** The browser does not say why it could not open the stream of events. This call fails with the reason. */
  tryEvents: () => call<void>(EVENTS_URL, { take: "nothing" }),

  overview: (signal?: AbortSignal) => call<Overview>(`${CONSOLE}/overview`, { signal }),
  metrics: (period: Period, brand_id: string | undefined, signal?: AbortSignal) =>
    call<Metrics>(`${CONSOLE}/metrics${query({ ...period, brand_id })}`, { signal }),
  exportCsv: (period: Period) => call<Blob>(`${CONSOLE}/export.csv${query({ ...period })}`, { take: "file" }),
  quality: (signal?: AbortSignal) => call<Quality>(`${CONSOLE}/quality`, { signal }),
  brands: (signal?: AbortSignal) => call<BrandList>(`${CONSOLE}/brands`, { signal }),
  saveBrand: (id: string, settings: BrandSettings) =>
    call<Brand>(`${CONSOLE}/brands/${encodeURIComponent(id)}`, { method: "PUT", body: settings }),

  startChat: (start: NewChat) => post<Chat>("/api/chat", start),
  chat: (id: string, signal?: AbortSignal) => call<Chat>(chat(id), { signal }),
  say: (id: string, message: NewMessage) => post<Chat>(`${chat(id)}/messages`, message),

  /** One conversation of the test hooks, as a guest of the desk would see it. */
  testChat: (id: string, signal?: AbortSignal) =>
    call<Detail>(`/api/eval/conversations/${encodeURIComponent(id)}`, { signal }),

  openTelegram: (id: string) => post<TelegramDoor>(`${chat(id)}/telegram`, {}),
  openWhatsApp: (id: string) => post<WhatsAppDoor>(`${chat(id)}/whatsapp`, {}),

  /** Skips the wait for the call that a customer without an answer gets. */
  callMe: (id: string) => post<Chat>(`${chat(id)}/call`, {}),
  answerCall: (id: string, page: AnswerCall) => post<CallStep>(`${chat(id)}/call/answer`, page),
  /** The same `client_message_id` again gives the same answer, and nothing is booked twice. */
  speak: (id: string, turn: { device: string; client_message_id: string }, sound: ArrayBuffer) =>
    call<CallStep>(`${chat(id)}/call/turns${query(turn)}`, { method: "POST", sound }),
  endCall: (id: string, end: EndCall) =>
    call<Chat>(`${chat(id)}/call/end`, { method: "POST", body: end, keepalive: true }),
};
