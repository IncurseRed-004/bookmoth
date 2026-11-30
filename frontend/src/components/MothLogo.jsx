/**
 * Minimal moth silhouette whose open wings form the pages of an open book.
 */
export default function MothLogo({ size = 32, flutter = false, showWordmark = true }) {
  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <svg
        width={size}
        height={size}
        viewBox="0 0 64 64"
        fill="none"
        aria-hidden="true"
        className={flutter ? "animate-moth-flutter" : ""}
      >
        {/* Left wing / book page */}
        <path
          d="M31 22C23 11 8 11 8 27C8 39 17 47 31 45V22Z"
          fill="#E0A458"
          stroke="currentColor"
          strokeWidth="2.6"
          strokeLinejoin="round"
        />
        {/* Right wing / book page */}
        <path
          d="M33 22C41 11 56 11 56 27C56 39 47 47 33 45V22Z"
          fill="#E0A458"
          stroke="currentColor"
          strokeWidth="2.6"
          strokeLinejoin="round"
        />
        {/* Subtle page crease lines */}
        <path
          d="M17 25C21 24 25 25 27 27"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          opacity="0.55"
        />
        <path
          d="M47 25C43 24 39 25 37 27"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          opacity="0.55"
        />
        {/* Body / spine */}
        <rect x="30" y="18" width="4" height="30" rx="2" fill="currentColor" />
        {/* Antennae */}
        <path
          d="M31 18C29 12 25 10 21 10"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
        <path
          d="M33 18C35 12 39 10 43 10"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      </svg>
      {showWordmark && (
        <span className="font-wordmark text-xl font-bold tracking-tight">
          Bookmoth
        </span>
      )}
    </span>
  );
}
