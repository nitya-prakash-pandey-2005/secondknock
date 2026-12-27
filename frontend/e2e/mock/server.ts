import { randomBytes } from "node:crypto";
import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import path from "node:path";
import { CONTENT_SECURITY_POLICY } from "../../security-headers";
import type {
  Author,
  Brand,
  CallStep,
  Chat,
  Detail,
  EvalRun,
  Me,
  Message,
  Metrics,
  Overview,
  PersonAction,
  Role,
  Spoken,
  TelegramDoor,
  WhatsAppDoor,
} from "../../src/lib/contract";
import { carryOut, choices, type Courier, story, whyNot } from "./acting";
import { brands, conversations, metrics, nextDay, nextSeq, overviewOf, runs, settle, summaryOf } from "./data";
import { type Part, SCHEMA, shapeProblems } from "./shape";

/**
 * Stands in for the SecondKnock server, in tests only. It serves the built site under the real
 * security policy. Every answer and every request is checked against api-schema.json, which is
 * made from the real server's models. Every test starts its own, so tests can break it freely.
 */

export interface Call {
  method: string;
  path: string;
  body: Record<string, unknown>;
  /** The size of the sound that came instead of a body. */
  sound: number;
  csrf: string | undefined;
}

/** What each route takes and gives. The names are the models of the server. */
const ROUTES: [method: string, path: RegExp, part: Part, takes: string | null, gives: string | null][] = [
  ["POST", /^\/api\/auth\/login$/, "desk", "Credentials", "Me"],
  ["POST", /^\/api\/auth\/guest$/, "desk", null, "Me"],
  ["GET", /^\/api\/auth\/me$/, "desk", null, "Me"],
  ["POST", /^\/api\/auth\/logout$/, "desk", null, null],
  ["GET", /^\/api\/console\/conversations$/, "desk", null, "ConversationPage"],
  ["GET", /^\/api\/console\/conversations\/[^/]+$/, "desk", null, "Detail"],
  ["POST", /^\/api\/console\/conversations\/[^/]+\/(takeover|return)$/, "desk", "Seen", "Detail"],
  ["POST", /^\/api\/console\/conversations\/[^/]+\/messages$/, "desk", "PersonMessage", "Detail"],
  ["GET", /^\/api\/console\/overview$/, "desk", null, "Overview"],
  ["GET", /^\/api\/console\/conversations\/[^/]+\/choices$/, "desk", null, "Choices"],
  ["GET", /^\/api\/console\/conversations\/[^/]+\/story$/, "desk", null, "Story"],
  ["POST", /^\/api\/console\/conversations\/[^/]+\/actions$/, "desk", "PersonAction", "Detail"],
  ["POST", /^\/api\/console\/conversations\/[^/]+\/number$/, "desk", null, "PhoneNumber"],
  ["GET", /^\/api\/console\/metrics$/, "desk", null, "Metrics"],
  ["GET", /^\/api\/console\/export\.csv$/, "desk", null, null],
  ["GET", /^\/api\/console\/events$/, "desk", null, null],
  ["GET", /^\/api\/console\/quality$/, "desk", null, "Quality"],
  ["GET", /^\/api\/console\/brands$/, "desk", null, "BrandList"],
  ["PUT", /^\/api\/console\/brands\/[^/]+$/, "desk", "BrandSettings", "BrandView"],
  ["GET", /^\/api\/eval\/conversations\/[^/]+$/, "desk", null, "Detail"],
  ["POST", /^\/api\/chat$/, "chat", "NewChat", "Chat"],
  ["GET", /^\/api\/chat\/[^/]+$/, "chat", null, "Chat"],
  ["POST", /^\/api\/chat\/[^/]+\/messages$/, "chat", "NewMessage", "Chat"],
  ["POST", /^\/api\/chat\/[^/]+\/telegram$/, "chat", null, "TelegramDoor"],
  ["POST", /^\/api\/chat\/[^/]+\/whatsapp$/, "chat", null, "WhatsAppDoor"],
  ["POST", /^\/api\/chat\/[^/]+\/call$/, "chat", null, "Chat"],
  ["POST", /^\/api\/chat\/[^/]+\/call\/answer$/, "chat", "AnswerCall", "CallStep"],
  ["POST", /^\/api\/chat\/[^/]+\/call\/turns$/, "chat", null, "CallStep"],
  ["POST", /^\/api\/chat\/[^/]+\/call\/end$/, "chat", "EndCall", "Chat"],
];

type Trouble =
  | { status: number; code: string; message?: string; retryAfter?: number }
  /** The connection breaks before the server has read the request. */
  | "unreachable"
  /** The server does the work, and its answer is lost on the way. */
  | "answer lost";

interface Rule {
  method: string;
  path: RegExp;
  trouble: Trouble;
  times: number;
}

class Refusal extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message = `The server says: ${code}.`,
    readonly retryAfter?: number,
  ) {
    super(message);
    // 502 comes from the proxy. All others have to be codes that the server really uses.
    const known = SCHEMA.desk.errors[code] ?? SCHEMA.chat.errors[code];
    if (status !== 502 && known !== status) throw new Error(`The server has no error ${status} ${code}`);
  }
}

const TYPES: Record<string, string> = {
  ".html": "text/html",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
  ".woff2": "font/woff2",
  ".webp": "image/webp",
  ".mp3": "audio/mpeg",
  ".wasm": "application/wasm",
};
/** The sentences of a call that are not in the chat. */
const CALL_LINES = {
  greeting: "Hello! This is an automated call about your parcel.",
  say_again: "Sorry, we could not hear that well. Please say it once more.",
  still_there: "Are you still there? Please tell us your answer.",
  moment: "One moment, please.",
  trouble: "Sorry, there is a technical problem on our side.",
  goodbye: "Thank you. Goodbye!",
};
const spoken = (text: string): Spoken => ({ text, aloud: text, voice: "en", parts: [], is_private: false });
/** A sentence of which we have a sound file: always the same short one. */
const recorded = (text: string): Spoken => ({ ...spoken(text), parts: ["Thank you. Goodbye!"] });
const COOKIE = "__Host-secondknock";
const PASSWORDS: Record<string, { password: string; role: Role }> = {
  asha: { password: "desk-password", role: "agent" },
  admin: { password: "admin-password", role: "admin" },
};
const HIDDEN = "•••";
/** The secret ID with which a tester opens the first conversation on the page for test chats. */
export const TEST_CHAT = "t".repeat(43);
/** Made-up names belong to nobody, so a guest may read them. */
const firstLetter = (name: string | null) => (name && !name.endsWith(" (demo)") ? name[0] + HIDDEN : name);
const hidden = (text: string | null) => (text ? HIDDEN : null);
const ended = (c: Detail) => ["done", "closed", "opted_out"].includes(c.lifecycle);
const needsHuman = (c: Detail) => c.lifecycle === "handed_over" || c.holder === "human" || c.handover_reason !== null;
const asEvent = (c: Detail, { seq, kind }: Detail["timeline"][number]) =>
  `id: ${seq}\ndata: ${JSON.stringify({ ref: c.ref, kind })}\n\n`;
/** The real server looks back as far, in api/events.py. */
const LOOK_BACK_MS = 10_000;
const saidStop = (c: Detail) => c.lifecycle === "opted_out" || c.shipment.opted_out;

export class MockServer {
  url = "";
  readonly calls: Call[] = [];
  /** What does not fit the real server. Every test must end with an empty list. */
  readonly misfits: string[] = [];
  conversations: Detail[] = conversations();
  brands: Brand[] = brands();
  metrics: Metrics = metrics();
  /** Without one, it is counted from the conversations. */
  overview: Overview | null = null;
  runs: EvalRun[] = runs();
  /** What the courier does when a person acts for a customer, and the number that it has. */
  courier: Courier = "confirms";
  phone: string | null = "+91 90000 00042";
  chat: Chat | null = null;
  /** The request that made the chat. */
  private chatRequest: unknown = null;
  pageSize = 50;
  /** The server has a key for the speech service. */
  hasCalls = false;
  hasTelegram = false;
  hasWhatsApp = false;
  /** The sentences of a call come from our sound files, and not from the browser's voice. */
  isRecorded = false;
  /** What the speech service understands, one entry for each turn. An empty one is noise. */
  hears: string[] = [];
  private callDevice: unknown = null;
  private readonly callSteps = new Map<string, CallStep>();
  /** How many shipments the courier's test system had to make. */
  shipmentsMade = 0;
  /** Holds back every API answer until `release()` is called. */
  private gate: Promise<void> | null = null;
  release: () => void = () => {};

  private readonly server: Server;
  private readonly sessions = new Map<string, Me>();
  private readonly rules: Rule[] = [];
  private readonly streams = new Set<ServerResponse>();
  private readonly known = new Set<string>();
  private pending: { date: string; slot: string } | null = null;
  streamsWork = true;
  /** Too many pages of the desk are open. */
  crowded = false;

  constructor() {
    this.server = createServer((request, response) => void this.handle(request, response));
  }

  async start() {
    await new Promise<void>((resolve) => this.server.listen(0, resolve));
    this.url = `http://localhost:${(this.server.address() as AddressInfo).port}`;
  }

  async stop() {
    this.release();
    this.server.closeAllConnections();
    await new Promise((resolve) => this.server.close(resolve));
  }

  // ---------- what tests do to it ----------

  /** The next `times` matching requests go wrong. */
  break(method: string, path: RegExp, trouble: Trouble, times = 1) {
    this.rules.push({ method, path, trouble, times });
  }

  repair() {
    this.rules.length = 0;
  }

  hold() {
    this.gate = new Promise((resolve) => {
      this.release = () => {
        this.gate = null;
        resolve();
      };
    });
  }

  endSessions() {
    this.sessions.clear();
  }

  dropStreams() {
    for (const stream of this.streams) stream.destroy();
    this.streams.clear();
  }

  callsTo(method: string, path: RegExp) {
    return this.calls.filter((c) => c.method === method && path.test(c.path));
  }

  find(name: string): Detail {
    const found = this.conversations.find((c) => c.customer_name === name);
    if (!found) throw new Error(`No conversation of ${name}`);
    return found;
  }

  /** Somebody else does something, and the desk hears of it. */
  happen(conversation: Detail, kind: string, change: (c: Detail) => void) {
    change(conversation);
    conversation.version += 1;
    conversation.updated_at = new Date().toISOString();
    this.tell(conversation, kind);
  }

  write(conversation: Detail, author: Author, text: string) {
    this.store(conversation, author, text, null);
  }

  private store(conversation: Detail, author: Author, text: string, client_message_id: string | null) {
    const at = new Date().toISOString();
    const message: Message = { seq: nextSeq(), author, text, at, client_message_id, spoken: false };
    this.happen(conversation, author === "customer" ? "message_received" : "message_sent", (c) => {
      c.messages.push(message);
      c.last_message = { author, text, at: message.at };
    });
  }

  private tell(conversation: Detail, kind: string) {
    const actor = kind === "message_received" ? "customer" : "human";
    const event = { seq: nextSeq(), actor, kind, at: new Date().toISOString(), data: {} } as const;
    conversation.timeline.push(event);
    for (const stream of this.streams) stream.write(asEvent(conversation, event));
  }

  // ---------- http ----------

  private async handle(request: IncomingMessage, response: ServerResponse) {
    const url = new URL(request.url ?? "/", this.url);
    if (!url.pathname.startsWith("/api/")) return this.serveFile(url.pathname, response);

    const chunks: Buffer[] = [];
    for await (const chunk of request) chunks.push(chunk as Buffer);
    const sent = Buffer.concat(chunks);
    const isSound = request.headers["content-type"] === "audio/pcm";
    const csrf = request.headers["x-csrf-token"] as string | undefined;
    const call: Call = {
      method: request.method ?? "GET",
      path: url.pathname + url.search,
      body: sent.length && !isSound ? (JSON.parse(sent.toString()) as Record<string, unknown>) : {},
      sound: isSound ? sent.length : 0,
      csrf,
    };
    this.calls.push(call);
    if (this.gate) await this.gate;
    // Chrome repeats a request by itself when a reused connection breaks. On a new connection it
    // does not, so what the tests see is the repeat of the app.
    response.setHeader("Connection", "close");

    const rule = this.rules.find((r) => r.times > 0 && r.method === call.method && r.path.test(call.path));
    if (rule) rule.times -= 1;
    const trouble = rule?.trouble;
    if (trouble === "unreachable") return response.destroy();
    try {
      const route = ROUTES.find(([method, path]) => method === call.method && path.test(url.pathname));
      if (!route) this.misfits.push(`no route ${call.method} ${url.pathname}`);
      if (trouble && trouble !== "answer lost")
        throw new Refusal(trouble.status, trouble.code, trouble.message, trouble.retryAfter);
      const session = this.sessionOf(request);
      if (call.method !== "GET" && session && csrf !== session.csrf_token) throw new Refusal(403, "csrf");
      if (route?.[3]) this.check(`request ${call.path}`, shapeProblems(route[2], route[3], call.body));
      const answer = this.answer(call, url, session, response);
      if (answer === undefined) return;
      if (route?.[4]) this.check(`answer ${call.path}`, shapeProblems(route[2], route[4], answer));
      if (trouble === "answer lost") {
        response.writeHead(200, { "Content-Type": "application/json", "Content-Length": 1000 });
        response.write('{"cut":', () => response.destroy());
        return;
      }
      if (typeof answer === "string") response.setHeader("Content-Type", "text/csv").end(answer);
      else if (answer === null) response.writeHead(204).end();
      else response.setHeader("Content-Type", "application/json").end(JSON.stringify(answer));
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      if (error.retryAfter) response.setHeader("Retry-After", error.retryAfter);
      response.writeHead(error.status, { "Content-Type": "application/json" });
      response.end(JSON.stringify({ error: { code: error.code, message: error.message } }));
    }
  }

  private check(what: string, problems: string[]) {
    this.misfits.push(...problems.map((problem) => `${what}: ${problem}`));
  }

  private async serveFile(name: string, response: ServerResponse) {
    const dist = path.join(process.cwd(), "dist");
    const type = TYPES[path.extname(name)];
    const file = type ? path.join(dist, path.normalize(name)) : path.join(dist, "index.html");
    try {
      const content = await readFile(file);
      response.writeHead(200, {
        "Content-Type": type ?? "text/html",
        "Content-Security-Policy": CONTENT_SECURITY_POLICY,
      });
      response.end(content);
    } catch {
      response.writeHead(404).end();
    }
  }

  private sessionOf(request: IncomingMessage): Me | undefined {
    const cookies = (request.headers.cookie ?? "").split("; ");
    const mine = cookies.find((c) => c.startsWith(`${COOKIE}=`));
    return mine ? this.sessions.get(mine.slice(COOKIE.length + 1)) : undefined;
  }

  private open(response: ServerResponse, login: string, role: Role): Me {
    const token = randomBytes(32).toString("hex");
    const me: Me = { login, role, guest: login === "guest", csrf_token: randomBytes(16).toString("hex") };
    this.sessions.set(token, me);
    response.setHeader("Set-Cookie", `${COOKIE}=${token}; Path=/; Secure; HttpOnly; SameSite=Lax`);
    return me;
  }

  // ---------- the contract ----------

  private answer(call: Call, url: URL, me: Me | undefined, response: ServerResponse): unknown {
    const { method, body } = call;
    const route = `${method} ${url.pathname}`;
    if (route === "POST /api/auth/login") {
      const user = PASSWORDS[String(body.login)];
      if (user?.password !== body.password)
        throw new Refusal(401, "wrong_login", "The login or the password is wrong.");
      return this.open(response, String(body.login), (user as { role: Role }).role);
    }
    if (route === "POST /api/auth/guest") return this.open(response, "guest", "viewer");
    if (/^\/api\/chat\/[^/]+\/call/.test(url.pathname)) return this.voiceCall(url, body);
    if (url.pathname.startsWith("/api/chat")) return this.customer(method, url.pathname, body, response);
    if (url.pathname.startsWith("/api/eval/")) {
      const [first] = this.conversations;
      if (!first || url.pathname.split("/")[4] !== TEST_CHAT) throw new Refusal(404, "not_found");
      return this.seenBy(first, { login: "", role: "viewer", guest: true, csrf_token: "" });
    }

    if (!me) throw new Refusal(401, "not_signed_in");
    if (route === "GET /api/auth/me") return me;
    if (route === "POST /api/auth/logout") {
      for (const [token, session] of this.sessions) if (session === me) this.sessions.delete(token);
      return null;
    }
    return this.desk(method, url, body, me, response);
  }

  private desk(method: string, url: URL, body: Record<string, unknown>, me: Me, response: ServerResponse): unknown {
    const [, , , what, id, action] = url.pathname.split("/");
    const isAgent = me.role !== "viewer";
    if (what === "events") {
      if (this.crowded) throw new Refusal(429, "too_many_streams", "Too many open pages.", 30);
      if (!this.streamsWork) throw new Refusal(502, "bad_gateway");
      response.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-store" });
      response.write("retry: 3000\n\n");
      // A new stream starts with the last moments, like the real one. Otherwise a change between
      // the first look at the list and the start of the stream would be lost.
      const since = Date.now() - LOOK_BACK_MS;
      for (const c of this.conversations) {
        const recent = c.timeline.filter((e) => Date.parse(e.at) >= since);
        for (const e of recent) response.write(asEvent(c, e));
      }
      this.streams.add(response);
      response.on("close", () => this.streams.delete(response));
      return undefined;
    }
    if (what === "overview") {
      const seen = this.conversations.map((c) => this.seenBy(c, me));
      return { ...overviewOf(seen), ...this.overview };
    }
    if (what === "metrics") return this.metrics;
    if (what === "quality") return { items: this.runs };
    if (what === "export.csv") {
      if (!isAgent) throw new Refusal(403, "not_allowed");
      return "awb,action\nTEST1,reattempt\n";
    }
    if (what === "brands") {
      if (method === "GET") return { items: this.brands };
      if (me.role !== "admin") throw new Refusal(403, "not_allowed");
      this.brands = this.brands.map((b) => (b.id === id ? { ...b, ...body } : b));
      return this.brands.find((b) => b.id === id);
    }
    if (what === "conversations" && !id) return this.list(url.searchParams, me);

    const found = this.conversations.find((c) => c.ref === id);
    if (!found) throw new Refusal(404, "not_found", "This was not found.");
    if (action === "story") return story(found, me);
    if (action && !isAgent) throw new Refusal(403, "not_allowed");
    if (action === "choices") return choices();
    if (action === "number") {
      this.happen(found, "number_viewed", () => {});
      return { phone: this.phone };
    }
    if (method === "POST") {
      if (action === "actions") this.act(found, body as unknown as PersonAction, me);
      else if (action === "messages") this.reply(found, body, me);
      else this.changeHolder(found, action === "takeover", body.version, me);
    }
    return this.seenBy(found, me);
  }

  private changeHolder(found: Detail, takesOver: boolean, version: unknown, me: Me) {
    const mayReturn = found.held_by?.login === me.login || (found.holder === "human" && me.role === "admin");
    const isOver =
      found.timeline.some((e) => e.kind === "conversation_replaced") ||
      found.lifecycle === "closed" ||
      (found.lifecycle === "opted_out" && !found.handover_reason);
    const mayDoIt = takesOver ? found.holder === "bot" && !isOver : mayReturn;
    if (version !== found.version || !mayDoIt)
      throw new Refusal(409, "changed", "The conversation has changed. Please look at it again.");
    this.happen(found, takesOver ? "taken_over" : "given_back", (c) => {
      c.holder = takesOver ? "human" : "bot";
      c.held_by = takesOver ? { login: me.login, me: true } : null;
      if (takesOver) return;
      c.handover_reason = c.suggested_reply = null;
      if (!ended(c)) c.lifecycle = "awaiting_customer";
    });
  }

  private act(found: Detail, action: PersonAction, me: Me) {
    if (this.known.has(action.action_id)) return;
    const refusal = whyNot(found, action, me);
    if (refusal) throw new Refusal(...refusal);
    this.known.add(action.action_id);
    const news = carryOut(found, action, me, this.courier);
    if (news) this.write(found, "bot", news);
    else this.happen(found, "write_sent", () => {});
  }

  private reply(found: Detail, body: Record<string, unknown>, me: Me) {
    const text = String(body.text).trim();
    const id = String(body.client_message_id);
    if (!text) throw new Refusal(422, "empty_message", "Please write a message first.");
    if (/refund|discount/i.test(text))
      throw new Refusal(
        422,
        "promise",
        "This message could be read as a promise of a refund, a discount or something for free. Please say it in another way.",
      );
    if (this.known.has(id)) return;
    if (saidStop(found)) throw new Refusal(409, "opted_out", "The customer said STOP. Nobody may write.");
    if (found.held_by?.login !== me.login)
      throw new Refusal(409, "not_yours", "Please take over the conversation first.");
    this.known.add(id);
    this.store(found, "human", text, id);
  }

  /** The masks of a viewer are simpler here: the server also hides single words of a customer. */
  private seenBy(stored: Detail, me: Me): Detail {
    const d = settle(stored);
    const held_by = d.held_by && { login: d.held_by.login, me: d.held_by.login === me.login };
    if (me.role !== "viewer") return { ...d, held_by };
    const words = <T extends { author: Author; text: string }>(m: T): T =>
      m.author === "human" ? { ...m, text: HIDDEN } : m;
    return {
      ...d,
      customer_name: firstLetter(d.customer_name),
      held_by: held_by && { ...held_by, login: held_by.login[0] + HIDDEN },
      last_message: d.last_message && words(d.last_message),
      last_customer_message: d.last_customer_message && words(d.last_customer_message),
      messages: d.messages.map(words),
      facts: {
        ...d.facts,
        line1: hidden(d.facts.line1),
        landmark: hidden(d.facts.landmark),
        pincode: hidden(d.facts.pincode),
      },
    };
  }

  private list(query: URLSearchParams, me: Me) {
    // The counts follow these filters and not the ones below.
    const counted = this.conversations
      .filter((c) => !query.get("reason") || c.reason === query.get("reason"))
      .filter((c) => !query.get("language") || c.language === query.get("language"))
      .filter((c) => !query.get("awb") || c.awb.toLowerCase().includes((query.get("awb") ?? "").toLowerCase()));
    const matching = counted
      .filter((c) => !query.get("status") || c.lifecycle === query.get("status"))
      .filter((c) => query.get("needs_human") !== "true" || needsHuman(c))
      .filter((c) => query.get("disputed") !== "true" || c.facts.attempt_disputed)
      .filter((c) => !query.get("outcome") || settle(c).outcome === query.get("outcome"))
      .filter((c) => !query.get("from") || c.started_at >= (query.get("from") ?? ""))
      .sort((a, b) => Number(needsHuman(b)) - Number(needsHuman(a)) || b.updated_at.localeCompare(a.updated_at));
    const from = Number(query.get("cursor") ?? 0);
    const to = from + this.pageSize;
    return {
      items: matching.slice(from, to).map((c) => summaryOf(this.seenBy(c, me))),
      next_cursor: to < matching.length ? String(to) : null,
      counts: {
        needs_human: counted.filter(needsHuman).length,
        active: counted.filter((c) => !needsHuman(c) && !ended(c)).length,
        done: counted.filter((c) => !needsHuman(c) && ended(c)).length,
      },
    };
  }

  /** A very small assistant: a day, then a yes, then it is booked. */
  private customer(
    method: string,
    name: string,
    body: Record<string, unknown>,
    response: ServerResponse,
  ): Chat | TelegramDoor | WhatsAppDoor {
    if (name === "/api/chat") {
      response.statusCode = 201;
      // The same request again leads to the same chat, and makes no second shipment.
      if (this.chat && this.chatRequest === body.client_request_id) return this.chat;
      this.chatRequest = body.client_request_id;
      this.shipmentsMade += 1;
      this.chat = {
        id: randomBytes(32).toString("base64url"),
        awb: "TEST7001",
        ended: false,
        messages: [],
        courier: { status: "NDR", next_attempt_date: null, next_attempt_slot: null, opted_out: false },
        call: null,
        can_call: this.hasCalls,
        telegram: this.hasTelegram ? "offered" : "off",
        whatsapp: this.hasWhatsApp ? "offered" : "off",
      };
      this.say("bot", "Hello! This is an automated delivery assistant. Which day and time would suit you?");
      return this.chat;
    }
    const chat = this.chat;
    if (!chat || name.split("/")[3] !== chat.id)
      throw new Refusal(404, "unknown_conversation", "There is no such conversation.");
    if (method === "GET") return chat;
    if (name.endsWith("/telegram")) {
      if (!this.hasTelegram) throw new Refusal(404, "no_telegram", "Telegram is not switched on here.");
      return { url: `https://t.me/test_bot?start=${randomBytes(24).toString("base64url")}` };
    }
    if (name.endsWith("/whatsapp")) {
      // Without the settings the real server has no such address at all.
      if (!this.hasWhatsApp) throw new Refusal(404, "not_found", "Not found.");
      const to = "https://wa.me/15550100000?text=";
      return {
        join: "join two-words",
        join_url: `${to}join%20two-words`,
        url: `${to}connect%20${randomBytes(24).toString("base64url")}`,
      };
    }
    if (chat.call && chat.call.state !== "ended") chat.call = { state: "ended", outcome: "typed" };
    this.hear(chat, String(body.text), String(body.client_message_id));
    return chat;
  }

  /** In a call, everything that is written down was spoken. */
  private say(author: Author, text: string, client_message_id: string | null = null) {
    const isSpoken = this.chat?.call?.state === "active";
    const at = new Date().toISOString();
    this.chat?.messages.push({ seq: nextSeq(), author, text, at, client_message_id, spoken: isSpoken });
  }

  private hear(chat: Chat, text: string, id: string) {
    const say = this.say.bind(this);
    if (this.known.has(id)) return;
    this.known.add(id);
    say("customer", text, id);
    if (/^stop$/i.test(text)) {
      chat.ended = true;
      chat.can_call = false;
      chat.courier = { ...chat.courier, opted_out: true };
      say("bot", "We have stopped these messages. You will not receive any more from us.");
    } else if (/^(yes|haan)$/i.test(text) && this.pending) {
      const { date, slot } = this.pending;
      chat.courier = {
        ...chat.courier,
        status: "REATTEMPT_SCHEDULED",
        next_attempt_date: date,
        next_attempt_slot: slot,
      };
      this.pending = null;
      say("bot", "Your delivery is booked for tomorrow, evening.");
    } else if (/tomorrow|kal/i.test(text)) {
      this.pending = { date: nextDay(1), slot: "evening" };
      say("bot", "Delivery: tomorrow, evening. Is this correct? Please reply Yes.");
    } else say("bot", "Sorry, we did not understand that.");
  }

  /** It rings, somebody answers, and every turn is heard as the next of `hears`. */
  private voiceCall(url: URL, body: Record<string, unknown>): Chat | CallStep {
    const [, , , id, , action] = url.pathname.split("/");
    const chat = this.chat;
    if (!chat || id !== chat.id) throw new Refusal(404, "unknown_conversation", "There is no such conversation.");
    if (!action) {
      if (chat.call) return chat;
      if (!chat.can_call) throw new Refusal(409, "cannot_call", "There is nothing to call about now.");
      this.say("bot", "We have not heard from you. Shall we bring your parcel tomorrow?");
      this.ring();
      return chat;
    }
    const device = action === "turns" ? url.searchParams.get("device") : body.device;
    if (this.callDevice && device !== this.callDevice)
      throw new Refusal(409, "other_window", "The call is in another window.");
    if (action === "end") {
      if (chat.call && chat.call.state !== "ended") {
        const reason = body.reason as NonNullable<Chat["call"]>["outcome"];
        chat.call = { state: "ended", outcome: reason };
        if (reason !== "typed") this.say("bot", "Our delivery team will take this over.");
      }
      return chat;
    }
    const turn = url.searchParams.get("client_message_id") ?? "";
    const before = this.callSteps.get(turn);
    if (before) return { ...before, chat };
    if (!chat.call || chat.call.state === "ended") throw new Refusal(409, "call_over", "This call is over.");
    if (action === "answer") {
      this.callDevice = device;
      chat.call = { state: "active", outcome: null };
      return this.step(chat, null, [CALL_LINES.greeting, "Which day and time would suit you?"]);
    }
    const heard = this.hears.shift();
    if (!heard) return this.step(chat, null, [CALL_LINES.say_again]);
    const known = chat.messages.length + 1;
    this.hear(chat, heard, turn);
    const answers = chat.messages.slice(known).map((m) => m.text);
    const isBooked = chat.courier.status !== "NDR";
    if (chat.ended || isBooked) chat.call = { state: "ended", outcome: chat.ended ? "stopped" : "completed" };
    const step = this.step(chat, heard, isBooked ? [...answers, CALL_LINES.goodbye] : answers);
    this.callSteps.set(turn, step);
    return step;
  }

  /** The reminder has had no answer, or the visitor did not want to wait. */
  ring() {
    if (!this.chat) return;
    this.chat.can_call = false;
    this.chat.call = { state: "ringing", outcome: null };
  }

  private step(chat: Chat, heard: string | null, say: string[]): CallStep {
    const { say_again, still_there, moment, trouble } = CALL_LINES;
    return {
      chat: structuredClone(chat),
      language: "en",
      heard,
      say: say.map(this.isRecorded ? recorded : spoken),
      is_over: chat.call?.state === "ended",
      prompts: {
        say_again: spoken(say_again),
        still_there: spoken(still_there),
        moment: spoken(moment),
        trouble: spoken(trouble),
      },
    };
  }
}
