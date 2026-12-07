import type { ReactNode } from "react";

import styles from "./ui.module.css";

export type BadgeTone =
  | "neutral"
  | "brand"
  | "success"
  | "warning"
  | "danger"
  | "info";

// Rótulo curto de status ou categoria. Sempre com texto, nunca só cor.
export default function Badge({
  tone = "neutral",
  children,
}: {
  tone?: BadgeTone;
  children: ReactNode;
}) {
  return (
    <span className={`t-label ${styles.badge} ${styles[`badge-${tone}`]}`}>
      {children}
    </span>
  );
}
