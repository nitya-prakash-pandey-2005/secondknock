import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, forgetSession, onSignedOut } from "./api";

const ME = { login: "asha", role: "agent", guest: false, csrf_token: "token-1" };
const json = (status: number, body: unknown, headers = {}) => new Response(JSON.stringify(body), { status, headers });
const problem = (status: number, code: string, headers = {}) =>
  json(status, { error: { code, message: `About ${code}.` } }, headers);

const fetched = vi.fn<(path: string, init: RequestInit) => Promise<Response>>();
const headersOf = (n: number) => fetched.mock.calls[n]?.[1].headers as Record<string, string>;

beforeEach(() => {
  forgetSession();
  onSignedOut(() => {});
  fetched.mockReset();
  vi.stubGlobal("fetch", fetched);
});
afterEach(() => vi.unstubAllGlobals());

async function signIn() {
  fetched.mockResolvedValueOnce(json(200, ME));
  await api.login({ login: "asha", password: "secret" });
}

describe("the CSRF token", () => {
  it("goes with every change and with no read", async () => {
    await signIn();
    fetched.mockImplementation(async () => json(200, {}));
    await api.takeOver("r1", { version: 4 });
    await api.conversation("r1");
    expect(headersOf(1)["X-CSRF-Token"]).toBe("token-1");
    expect(headersOf(2)["X-CSRF-Token"]).toBeUndefined();
  });

  it("is fetched again when it is out of date, and the same call goes once more", async () => {
    await signIn();
    fetched
      .mockResolvedValueOnce(problem(403, "csrf"))
      .mockResolvedValueOnce(json(200, { ...ME, csrf_token: "token-2" }))
      .mockResolvedValueOnce(json(200, { ref: "r1" }));
    await api.reply("r1", { text: "Hello", client_message_id: "id-1" });
    expect(fetched.mock.calls.map(([path]) => path).slice(1)).toEqual([
      "/api/console/conversations/r1/messages",
      "/api/auth/me",
      "/api/console/conversations/r1/messages",
    ]);
    expect(headersOf(3)["X-CSRF-Token"]).toBe("token-2");
    expect(fetched.mock.calls[3]?.[1].body).toBe(fetched.mock.calls[1]?.[1].body);
  });

  it("does not loop when the server keeps refusing", async () => {
    await signIn();
    fetched.mockImplementation(async (path) => (path === "/api/auth/me" ? json(200, ME) : problem(403, "csrf")));
    await expect(api.takeOver("r1", { version: 1 })).rejects.toMatchObject({ status: 403, code: "csrf" });
    expect(fetched).toHaveBeenCalledTimes(3);
  });
});

describe("errors", () => {
  it("carry the code, the message and the waiting time", async () => {
    fetched.mockResolvedValueOnce(problem(429, "slow_down", { "Retry-After": "40" }));
    await expect(api.guest()).rejects.toMatchObject({ status: 429, message: "About slow_down.", retryAfter: 40 });
  });

  it("from something that is not our server still read well", async () => {
    fetched.mockResolvedValueOnce(new Response("<h1>Bad gateway</h1>", { status: 502 }));
    await expect(api.quality()).rejects.toMatchObject({ status: 502, code: "bad_answer", temporary: true });
  });

  it("tell a lost connection from a refusal", async () => {
    fetched.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    await expect(api.quality()).rejects.toMatchObject({ status: 0, temporary: true });
    expect(new ApiError(422, "promise", "No").temporary).toBe(false);
  });

  it("say that the session ended, but not for a wrong password", async () => {
    const ended = vi.fn();
    onSignedOut(ended);
    fetched.mockResolvedValueOnce(problem(401, "wrong_login"));
    await expect(api.login({ login: "asha", password: "x" })).rejects.toMatchObject({ code: "wrong_login" });
    expect(ended).not.toHaveBeenCalled();
    fetched.mockResolvedValueOnce(problem(401, "not_signed_in"));
    await expect(api.brands()).rejects.toMatchObject({ status: 401 });
    expect(ended).toHaveBeenCalledOnce();
  });
});

describe("addresses", () => {
  it("leave out empty filters and escape the rest", async () => {
    fetched.mockImplementation(async () => json(200, {}));
    await api.conversations({ awb: "A&B=1", reason: "", needs_human: "true" });
    await api.conversation("../auth/me");
    expect(fetched.mock.calls[0]?.[0]).toBe("/api/console/conversations?awb=A%26B%3D1&needs_human=true");
    expect(fetched.mock.calls[1]?.[0]).toBe("/api/console/conversations/..%2Fauth%2Fme");
  });
});
