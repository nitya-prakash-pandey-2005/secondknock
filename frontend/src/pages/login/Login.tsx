import { Eye } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Redirect, useLocation, useSearch } from "wouter";
import { Brand } from "../../app/Brand";
import { ThemeToggle } from "../../app/ThemeToggle";
import { usePageTitle } from "../../app/usePageTitle";
import { api, ApiError, messageOf } from "../../lib/api";
import type { Me } from "../../lib/contract";
import { loadSession, safeNext, signIn, useSession } from "../../lib/session";
import { Button, ButtonLink, TextField } from "../../ui";
import map from "../landing/journey/still-dark.webp";
import "./login.css";

function explain(error: unknown): string {
  if (!(error instanceof ApiError)) return messageOf(error);
  if (error.code === "wrong_login") return "The name or the password is wrong.";
  if (error.status === 429) {
    const minutes = Math.ceil((error.retryAfter ?? 60) / 60);
    return `Too many tries. Wait ${minutes} ${minutes === 1 ? "minute" : "minutes"} and try again.`;
  }
  return error.message;
}

export default function Login() {
  usePageTitle("Sign in");
  const session = useSession();
  const [, navigate] = useLocation();
  const next = safeNext(new URLSearchParams(useSearch()).get("next"));
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState<"guest" | "login" | null>(null);
  const [problem, setProblem] = useState<{ where: "guest" | "login"; text: string } | null>(null);

  useEffect(() => {
    if (session.status === "unknown") void loadSession();
  }, [session.status]);

  const isGuest = session.status === "in" && session.me.guest;
  if (session.status === "in" && !isGuest) return <Redirect to={next} replace />;

  const enter = async (where: "guest" | "login", how: () => Promise<Me>) => {
    if (busy) return;
    setBusy(where);
    setProblem(null);
    try {
      await signIn(how);
      navigate(next, { replace: true });
    } catch (error) {
      setProblem({ where, text: explain(error) });
      if (where === "login") setPassword("");
    }
    setBusy(null);
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!login.trim() || !password) {
      setProblem({ where: "login", text: "Enter your name and your password." });
      return;
    }
    // The server stores names in small letters. A password is never changed.
    void enter("login", () => api.login({ login: login.trim().toLowerCase(), password }));
  };

  return (
    <div className="login">
      <header>
        <Brand />
        <ThemeToggle />
      </header>
      <main id="main" tabIndex={-1}>
        <h1>
          Open the <span className="word">desk</span>
        </h1>
        {session.status === "out" && session.why === "ended" && (
          <p className="login-note" role="status">
            Your session has ended. Sign in again and you are back where you were.
          </p>
        )}
        <section className="login-guest" aria-labelledby="guest-title">
          <h2 id="guest-title">Look around as a guest</h2>
          <p>
            One click, no account. You see every screen with live data from the demo. Names and addresses are hidden,
            and buttons that change something are switched off.
          </p>
          {isGuest ? (
            <ButtonLink to={next} variant="primary" size="lg" icon={Eye}>
              Go on as a guest
            </ButtonLink>
          ) : (
            <Button
              variant="primary"
              size="lg"
              icon={Eye}
              loading={busy === "guest"}
              onClick={() => void enter("guest", api.guest)}
            >
              Continue as a guest
            </Button>
          )}
          {problem?.where === "guest" && (
            <p className="field-error" role="alert">
              {problem.text}
            </p>
          )}
        </section>
        <form onSubmit={submit} aria-labelledby="team-title" noValidate>
          <h2 id="team-title">Sign in with your team account</h2>
          <TextField
            label="Name"
            name="username"
            autoComplete="username"
            maxLength={100}
            value={login}
            onChange={setLogin}
          />
          <TextField
            label="Password"
            name="password"
            type="password"
            autoComplete="current-password"
            maxLength={128}
            value={password}
            onChange={setPassword}
          />
          {problem?.where === "login" && (
            <p className="field-error" role="alert">
              {problem.text}
            </p>
          )}
          <Button type="submit" size="lg" loading={busy === "login"}>
            Sign in
          </Button>
        </form>
      </main>
      <aside className="login-picture">
        <img src={map} width="1120" height="1120" alt="" />
        <p>Every failed delivery, every message and every courier update in one place.</p>
      </aside>
    </div>
  );
}
