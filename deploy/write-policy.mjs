// Prints the site's security policy as a Caddy line, so the policy is written in one place only.
import { CONTENT_SECURITY_POLICY } from "./security-headers.ts";

if (/["{}\n]/.test(CONTENT_SECURITY_POLICY)) throw new Error("The policy would break the Caddyfile.");
console.log(`header Content-Security-Policy "${CONTENT_SECURITY_POLICY}"`);
