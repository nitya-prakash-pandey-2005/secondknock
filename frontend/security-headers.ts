/**
 * The policy the built page must work under. The preview server sends it, so the browser
 * tests fail if a change needs an inline script or another host. The production server must
 * send the same value.
 */
export const CONTENT_SECURITY_POLICY = [
  "default-src 'none'",
  // The noise remover of a call is WebAssembly from our own site. This allows no other "eval".
  "script-src 'self' 'wasm-unsafe-eval'",
  "style-src 'self'",
  "img-src 'self'",
  "font-src 'self'",
  "connect-src 'self'",
  "manifest-src 'self'",
  "base-uri 'none'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");
