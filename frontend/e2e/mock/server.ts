import { randomBytes, randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import path from "node:path";
import { CONTENT_SECURITY_POLICY } from "../../security-headers";
import type { Author, Brand, Chat, Detail, EvalRun, Me, Message, Metrics, Role } from "../../src/lib/contract";
import { brands, conversations, metrics, nextDay, nextSeq, runs, summaryOf } from "./data";

/**
 * Stands in for the SecondKnock server, in tests only. It serves the built site under the real
 * security policy and follows the API contract from the wave 3 plan. Every test starts its own,
 * so tests can change and break it freely.
 */

export interface Call {
  method: string;
  path: string;
  body: Record<string, unknown>;
  csrf: string | undefined;
}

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
  }
}

const TYPES: Record<string, string> = {
  ".html": "text/html",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
  ".woff2": "font/woff2",
  ".webp": "image/webp",
};
const COOKIE = "__Host-secondknock";
const PASSWORDS: Record<string, { password: string; role: Role }> = {
  asha: { password: "desk-password", role: "agent" },
  admin: { password: "admin-password", role: "admin" },
};
const mask = (text: string | null) => (text ? `${text[0]}•••` : null);

export class MockServer {
  url = "";
  readonly calls: Call[] = [];
  conversations: Detail[] = conversations();
  brands: Brand[] = brands();
  metrics: Metrics = metrics();
  runs: EvalRun[] = runs();
  chat: Chat | null = null;
  pageSize = 50;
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
    const message: Message = { seq: nextSeq(), author, text, at: new Date().toISOString() };
    this.happen(conversation, "message_received", (c) => {
      c.messages.push(message);
      c.last_message = { author, text, at: message.at };
    });
  }

  private tell(conversation: Detail, kind: string) {
    const event = { seq: nextSeq(), actor: "system" as const, kind, at: new Date().toISOString(), data: {} };
    conversation.timeline.push(event);
    for (const stream of this.streams)
      stream.write(`id: ${event.seq}\ndata: ${JSON.stringify({ ref: conversation.ref, kind })}\n\n`);
  }

  // ---------- http ----------

  private async handle(request: IncomingMessage, response: ServerResponse) {
    const url = new URL(request.url ?? "/", this.url);
    if (!url.pathname.startsWith("/api/")) return this.serveFile(url.pathname, response);

    const chunks: Buffer[] = [];
    for await (const chunk of request) chunks.push(chunk as Buffer);
    const text = Buffer.concat(chunks).toString();
    const csrf = request.headers["x-csrf-token"] as string | undefined;
    const call: Call = {
      method: request.method ?? "GET",
      path: url.pathname + url.search,
      body: text ? (JSON.parse(text) as Record<string, unknown>) : {},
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
      if (trouble && trouble !== "answer lost")
        throw new Refusal(trouble.status, trouble.code, trouble.message, trouble.retryAfter);
      const session = this.sessionOf(request);
      if (call.method !== "GET" && session && csrf !== session.csrf_token) throw new Refusal(403, "csrf");
      const answer = this.answer(call, url, session, response);
      if (answer === undefined) return;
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
      if (user?.password !== body.password) throw new Refusal(401, "wrong_login");
      return this.open(response, String(body.login), (user as { role: Role }).role);
    }
    if (route === "POST /api/auth/guest") return this.open(response, "guest", "viewer");
    if (url.pathname.startsWith("/api/chat")) return this.customer(method, url.pathname, body, response);

    if (!me) throw new Refusal(401, "not_signed_in");
    if (route === "GET /api/auth/me") return me;
    if (route === "POST /api/auth/logout") {
      for (const [token, session] of this.sessions) if (session === me) this.sessions.delete(token);
      return null;
    }
    return this.console(method, url, body, me, response);
  }

  private console(method: string, url: URL, body: Record<string, unknown>, me: Me, response: ServerResponse): unknown {
    const [, , , what, id, action] = url.pathname.split("/");
    const isAgent = me.role !== "viewer";
    if (what === "events") {
      if (!this.streamsWork) throw new Refusal(502, "bad_gateway");
      response.writeHead(200, { "Content-Type": "text/event-stream" });
      response.write(": hello\n\n");
      this.streams.add(response);
      response.on("close", () => this.streams.delete(response));
      return undefined;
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
    if (what === "conversations" && !id) return this.list(url.searchParams, isAgent);

    const found = this.conversations.find((c) => c.ref === id);
    if (!found) throw new Refusal(404, "not_found", "There is no such conversation.");
    if (method === "POST") {
      if (!isAgent) throw new Refusal(403, "not_allowed");
      if (action === "messages") this.reply(found, body);
      else {
        if (body.version !== found.version) throw new Refusal(409, "changed");
        const kind = action === "takeover" ? "taken_over" : "returned";
        this.happen(found, kind, (c) => {
          c.holder = action === "takeover" ? "human" : "bot";
          c.handover_reason = null;
          c.lifecycle = "awaiting_customer";
        });
      }
    }
    return this.seenBy(found, isAgent);
  }

  private reply(found: Detail, body: Record<string, unknown>) {
    const text = String(body.text);
    const id = String(body.client_message_id);
    if (this.known.has(id)) return;
    if (/refund|discount/i.test(text))
      throw new Refusal(422, "promise", "This promises money. Please write it without the refund.");
    if (found.lifecycle === "opted_out") throw new Refusal(409, "opted_out");
    if (found.holder !== "human") throw new Refusal(409, "not_yours", "This conversation is not held by you any more.");
    this.known.add(id);
    this.write(found, "human", text);
  }

  private seenBy(d: Detail, isAgent: boolean): Detail {
    if (isAgent) return d;
    const { line1, landmark } = d.facts;
    return {
      ...d,
      customer_name: mask(d.customer_name),
      facts: { ...d.facts, line1: mask(line1), landmark: mask(landmark) },
    };
  }

  private list(query: URLSearchParams, isAgent: boolean) {
    const needsHuman = (c: Detail) => c.lifecycle === "handed_over" && c.holder === "bot";
    const matching = this.conversations
      .filter((c) => !query.get("status") || c.lifecycle === query.get("status"))
      .filter((c) => !query.get("reason") || c.reason === query.get("reason"))
      .filter((c) => !query.get("language") || c.language === query.get("language"))
      .filter((c) => !query.get("awb") || c.awb.includes(query.get("awb") ?? ""))
      .filter((c) => query.get("needs_human") !== "true" || needsHuman(c))
      .sort((a, b) => b.updated_at.localeCompare(a.updated_at));
    const from = Number(query.get("cursor") ?? 0);
    const to = from + this.pageSize;
    const done = this.conversations.filter((c) => ["done", "opted_out", "closed"].includes(c.lifecycle)).length;
    const needs = this.conversations.filter(needsHuman).length;
    return {
      items: matching.slice(from, to).map((c) => summaryOf(this.seenBy(c, isAgent))),
      next_cursor: to < matching.length ? String(to) : null,
      counts: { needs_human: needs, active: this.conversations.length - done - needs, done },
    };
  }

  /** A very small assistant: a day, then a yes, then it is booked. */
  private customer(method: string, name: string, body: Record<string, unknown>, response: ServerResponse): Chat {
    const say = (author: Author, text: string) =>
      this.chat?.messages.push({ seq: nextSeq(), author, text, at: new Date().toISOString() });
    if (name === "/api/chat") {
      this.chat = {
        id: randomUUID(),
        awb: "TEST7001",
        ended: false,
        messages: [],
        courier: { status: "NDR", next_attempt_date: null, next_attempt_slot: null, opted_out: false },
      };
      say("bot", "Hello! This is an automated delivery assistant. Which day and time would suit you?");
      response.statusCode = 201;
      return this.chat;
    }
    const chat = this.chat;
    if (!chat || name.split("/")[3] !== chat.id) throw new Refusal(404, "not_found", "There is no such conversation.");
    if (method === "GET") return chat;
    const text = String(body.text);
    const id = String(body.client_message_id);
    if (this.known.has(id)) return chat;
    this.known.add(id);
    say("customer", text);
    if (/^stop$/i.test(text)) {
      chat.ended = true;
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
    return chat;
  }
}
