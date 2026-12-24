import { LogIn, LogOut } from "lucide-react";
import { useState } from "react";
import { messageOf } from "../lib/api";
import { ROLES } from "../lib/labels";
import { loginAddress, signOut, useSession } from "../lib/session";
import { Button, ButtonLink, useToast } from "../ui";

/** Who is signed in, and the way out. Shows nothing on pages that need no sign-in. */
export function AccountBar() {
  const session = useSession();
  const toast = useToast();
  const [leaving, setLeaving] = useState(false);
  if (session.status !== "in") return null;
  const { me } = session;

  if (me.guest)
    return (
      <div className="account">
        <p>
          <strong>Guest view</strong>
          <span>You can look at everything and change nothing.</span>
        </p>
        <ButtonLink to={loginAddress()} size="sm" icon={LogIn}>
          Sign in
        </ButtonLink>
      </div>
    );

  const leave = async () => {
    setLeaving(true);
    try {
      await signOut();
    } catch (error) {
      setLeaving(false);
      toast(`You are still signed in. ${messageOf(error)}`, "alert");
    }
  };
  return (
    <div className="account">
      <p>
        <strong>{me.login}</strong>
        <span>{ROLES[me.role]}</span>
      </p>
      <Button size="sm" variant="ghost" icon={LogOut} loading={leaving} onClick={() => void leave()}>
        Sign out
      </Button>
    </div>
  );
}
