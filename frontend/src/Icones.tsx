import type { ReactNode } from "react";

/** Dessin décoratif : le texte du bouton dit déjà ce qu'il fait. */
function Icone({ children }: { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="20"
      height="20"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

export function IconeImage() {
  return (
    <Icone>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <circle cx="8.5" cy="9.5" r="1.5" />
      <path d="m4 18 5-5 3 3 4-4 5 5" />
    </Icone>
  );
}

export function IconeMicro() {
  return (
    <Icone>
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
    </Icone>
  );
}

export function IconeRaccrocher() {
  return (
    <Icone>
      <path d="M3 15v-2c5-5 13-5 18 0v2l-5 1v-3c-2.5-.8-5.5-.8-8 0v3z" />
    </Icone>
  );
}
