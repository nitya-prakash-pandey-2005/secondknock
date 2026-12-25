import { Link } from "wouter";

export function Brand() {
  return (
    <Link href="/" className="brand" aria-label="SecondKnock home">
      <img src="/favicon.svg" width="38" height="38" alt="" />
      <span>SecondKnock</span>
    </Link>
  );
}
