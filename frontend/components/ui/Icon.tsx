import type { CSSProperties } from "react";

import styles from "./ui.module.css";

// Ícones exportados do Design System em /public/icons (20×20, traço 2px).
export type IconName =
  | "activity"
  | "alert-triangle"
  | "arrow-down"
  | "arrow-right"
  | "arrow-up"
  | "bell"
  | "calendar"
  | "check-circle"
  | "check"
  | "chevron-down"
  | "chevron-left"
  | "chevron-right"
  | "clock"
  | "copy"
  | "credit-card"
  | "dashboard"
  | "file-text"
  | "info"
  | "landmark"
  | "lightbulb"
  | "line-chart"
  | "lock"
  | "log-out"
  | "mail"
  | "pencil"
  | "pie-chart"
  | "plus"
  | "repeat"
  | "search"
  | "settings"
  | "shield-check"
  | "sort"
  | "sparkles"
  | "target"
  | "thumbs-down"
  | "thumbs-up"
  | "transactions"
  | "trash"
  | "trending-down"
  | "trending-up"
  | "upload"
  | "user"
  | "wallet"
  | "x";

interface IconProps {
  name: IconName;
  size?: number;
  // Cor do ícone; por padrão herda a cor do texto (currentColor).
  color?: string;
  className?: string;
  label?: string;
}

// O SVG é aplicado como máscara para que a cor siga os tokens do contexto.
export default function Icon({
  name,
  size = 20,
  color,
  className,
  label,
}: IconProps) {
  const style = {
    width: size,
    height: size,
    "--icon-url": `url(/icons/${name}.svg)`,
    ...(color ? { color } : {}),
  } as CSSProperties;

  return (
    <span
      className={[styles.icon, className].filter(Boolean).join(" ")}
      style={style}
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    />
  );
}
