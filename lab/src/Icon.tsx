const symbols = {
  playground: (
    <>
      <path d="M6 3.5h12M9 3.5v6L3.8 18a1.7 1.7 0 0 0 1.45 2.5h13.5a1.7 1.7 0 0 0 1.45-2.5L15 9.5v-6" />
      <path d="M7 14h10" />
      <circle cx="10" cy="17.4" r=".85" fill="currentColor" stroke="none" />
    </>
  ),
  compare: (
    <>
      <path d="M3 5.5h4M3 12h4M3 18.5h4M17 5.5h4M17 12h4M17 18.5h4" />
      <path d="M7 5.5c5.5 0 4.5 13 10 13M7 12c5 0 5-6.5 10-6.5" opacity=".7" />
    </>
  ),
  review: (
    <>
      <path d="M4 4h8l8.5 8.5a1.5 1.5 0 0 1 0 2.1l-6 6a1.5 1.5 0 0 1-2.1 0L4 12Z" />
      <circle cx="8" cy="8" r="1" />
      <path d="m10.5 14 2 2 3.5-4" />
    </>
  ),
  assess: (
    <>
      <path d="M8 5H5.5v16h13V5H16" />
      <rect x="8" y="2.5" width="8" height="4" rx="1.4" />
      <path d="m8.5 12 2 2 4.5-5M8.5 17h7" />
    </>
  ),
  evaluate: (
    <>
      <path d="M3.5 3.5v16.8h17M8 16v-5M13 16V7M18 16v-7" />
      <path d="M6.5 4.5h13" strokeDasharray="1 3" opacity=".65" />
    </>
  ),
  file: (
    <>
      <path d="M5 2.8h9l5 5v13.4H5zM14 2.8v5h5M8.5 12h7M8.5 16h5" />
    </>
  ),
  upload: (
    <>
      <path d="M13 20H5V3h9l4 4v3M14 3v4h4" />
      <path d="M17.5 21v-8.5m-3.5 3.6 3.5-3.6 3.5 3.6" />
    </>
  ),
  answer: (
    <>
      <path d="M3 4.5h18v12H10l-5.5 4v-4H3z" />
      <path d="M7.2 12c0-2 0-3.1 1.9-4.1M7.2 12h2.3M13 12c0-2 0-3.1 1.9-4.1M13 12h2.3" />
    </>
  ),
  search: (
    <>
      <circle cx="10" cy="10" r="6.5" />
      <path d="m15 15 5.5 5.5" />
    </>
  ),
  chevron: <path d="m8.5 5 7 7-7 7" />,
  download: <path d="M12 3v12m-4-4 4 4 4-4M4 16v4.5h16V16" />,
  close: <path d="m6 6 12 12M6 18 18 6" />,
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
};

export function Icon({ name }: { name: keyof typeof symbols }) {
  return (
    <svg
      className="icon"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {symbols[name]}
    </svg>
  );
}
