import { Link } from "wouter";

export function Brand() {
  return (
    <Link href="/" className="brand" aria-label="SecondKnock home">
      <img src="/favicon.svg" width="32" height="32" alt="" />
      <span>SecondKnock</span>
    </Link>
  );
}
