// Two overlapping speech bubbles under a magnifying glass. public/favicon.svg has the same
// shapes: change both together.
export default function Logo({ size = 36 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" fill="none" aria-hidden="true">
      <g stroke="#F6F0E0" strokeWidth="2" strokeLinejoin="miter">
        <path d="M3 4H25V19H11L6 24V19H3Z" />
        <path d="M15 16H37V31H34V36L29 31H15Z" />
      </g>
      {/* The lens is filled with the sidebar colour, so it covers the bubbles behind it. */}
      <circle cx="19" cy="18.5" r="7.5" fill="#2B2418" stroke="#FDE100" strokeWidth="2.5" />
      <path d="M24.5 24L30.5 30" stroke="#FDE100" strokeWidth="4.5" />
    </svg>
  )
}
