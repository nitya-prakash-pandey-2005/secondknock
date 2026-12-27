import { Link } from "wouter";

/** The mark is public/favicon.svg, drawn here once more because its colours follow the theme of the page. */
export function Brand() {
  return (
    <Link href="/" className="brand" aria-label="SecondKnock home">
      <svg viewBox="0 0 64 64" width="38" height="38" aria-hidden="true">
        <path d="M22 4H56V16H27L20 23V40H8V18Z" />
        <path d="M42 60H8V48H37L44 41V24H56V46Z" />
        <path d="M24 24H40V40H24Z" />
      </svg>
      <span>SecondKnock</span>
    </Link>
  );
}
