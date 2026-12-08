import Link from "next/link";
import type { ButtonHTMLAttributes, ReactNode } from "react";

import Icon, { type IconName } from "./Icon";
import styles from "./ui.module.css";

type Variant = "primary" | "secondary" | "ghost";
type Size = "sm" | "md";

interface BaseProps {
  variant?: Variant;
  size?: Size;
  icon?: IconName;
  fullWidth?: boolean;
  children: ReactNode;
}

function buttonClassName(
  variant: Variant,
  size: Size,
  fullWidth: boolean,
  extra?: string,
) {
  return [
    styles.button,
    styles[`button-${variant}`],
    styles[`button-${size}`],
    fullWidth ? styles.fullWidth : "",
    extra ?? "",
  ]
    .filter(Boolean)
    .join(" ");
}

// Botão do Design System. Primary = ação principal, Secondary = alternativa,
// Ghost = ação terciária.
export default function Button({
  variant = "secondary",
  size = "md",
  icon,
  fullWidth = false,
  children,
  className,
  type = "button",
  ...rest
}: BaseProps & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type={type}
      className={buttonClassName(variant, size, fullWidth, className)}
      {...rest}
    >
      {icon && <Icon name={icon} size={size === "sm" ? 16 : 18} />}
      {children}
    </button>
  );
}

// Mesmo visual do botão, mas navegando para outra rota.
export function ButtonLink({
  href,
  variant = "secondary",
  size = "md",
  icon,
  fullWidth = false,
  children,
  className,
}: BaseProps & { href: string; className?: string }) {
  return (
    <Link
      href={href}
      className={buttonClassName(variant, size, fullWidth, className)}
    >
      {icon && <Icon name={icon} size={size === "sm" ? 16 : 18} />}
      {children}
    </Link>
  );
}

// Botão só com ícone (Icon Button do Figma). O rótulo acessível é obrigatório.
export function IconButton({
  icon,
  label,
  className,
  ...rest
}: {
  icon: IconName;
  label: string;
} & Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children" | "aria-label">) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={[styles.iconButton, className].filter(Boolean).join(" ")}
      {...rest}
    >
      <Icon name={icon} size={16} />
    </button>
  );
}
