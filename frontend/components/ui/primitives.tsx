"use client";

import type { ReactNode } from "react";

import Icon from "./Icon";
import styles from "./ui.module.css";

// Selo que identifica dados simulados do protótipo.
export function DemoPill() {
  return (
    <span className={`t-label ${styles.demoPill}`}>
      <Icon name="info" size={14} />
      Dados demonstrativos
    </span>
  );
}

// Avatar com as iniciais do usuário.
export function Avatar({ initials }: { initials: string }) {
  return (
    <span className={`t-label ${styles.avatar}`} aria-hidden="true">
      {initials}
    </span>
  );
}

// Barra de progresso; value é um percentual de 0 a 100.
export function ProgressBar({
  value,
  label,
  height = 8,
  color,
}: {
  value: number;
  label: string;
  height?: number;
  color?: string;
}) {
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div
      className={styles.progress}
      style={{ height }}
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(clamped)}
    >
      <div
        className={styles.progressFill}
        style={{ width: `${clamped}%`, ...(color ? { background: color } : {}) }}
      />
    </div>
  );
}

// Controle segmentado acessível (radiogroup).
export function SegmentedControl<T extends string>({
  options,
  value,
  onChange,
  label,
  size = "md",
}: {
  // disabled: opção indisponível (ex.: período sem histórico suficiente).
  options: { value: T; label: string; disabled?: boolean; hint?: string }[];
  value: T;
  onChange: (value: T) => void;
  label: string;
  size?: "sm" | "md";
}) {
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={`${styles.segmented} ${size === "sm" ? styles.segmentedSm : ""}`}
    >
      {options.map((option) => {
        const selected = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={selected}
            disabled={option.disabled}
            title={option.disabled ? option.hint : undefined}
            className={`${selected ? "t-small-strong" : "t-small"} ${styles.segment} ${
              selected ? styles.segmentSelected : ""
            }`}
            onClick={() => onChange(option.value)}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

// Interruptor liga/desliga.
export function Toggle({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean;
  onChange?: (checked: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled || !onChange}
      className={`${styles.toggle} ${checked ? styles.toggleOn : ""}`}
      onClick={() => onChange?.(!checked)}
    >
      <span className={styles.toggleThumb} />
    </button>
  );
}

// Chip de seleção (ex.: finalidade de uso).
export function Chip({
  selected,
  children,
  onClick,
}: {
  selected: boolean;
  children: ReactNode;
  onClick?: () => void;
}) {
  const content = (
    <>
      {selected && <Icon name="check" size={14} />}
      {children}
    </>
  );

  if (!onClick) {
    return (
      <span
        className={`t-label ${styles.chip} ${selected ? styles.chipSelected : ""}`}
      >
        {content}
      </span>
    );
  }

  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onClick}
      className={`t-label ${styles.chip} ${selected ? styles.chipSelected : ""}`}
    >
      {content}
    </button>
  );
}

// Rodapé com aviso sobre os dados demonstrativos.
export function DisclaimerFooter({ children }: { children: ReactNode }) {
  return (
    <footer className={`t-caption ${styles.disclaimer}`}>
      <Icon name="info" size={16} />
      <p>{children}</p>
    </footer>
  );
}

// Bloco com ícone em fundo suave (Icon Tile do Figma).
export function IconTile({
  icon,
  tone = "brand",
  size = 32,
}: {
  icon: Parameters<typeof Icon>[0]["name"];
  tone?: "brand" | "subtle" | "danger" | "warning" | "info" | "onBrand" | "surface";
  size?: number;
}) {
  return (
    <span
      className={`${styles.iconTile} ${styles[`iconTile-${tone}`]}`}
      style={{ width: size, height: size }}
    >
      <Icon name={icon} size={size >= 40 ? 20 : size <= 28 ? 14 : 16} />
    </span>
  );
}

// Bloco de carregamento (Skeleton do Figma).
export function Skeleton({
  width,
  height = 12,
  radius,
}: {
  width: number | string;
  height?: number;
  radius?: number;
}) {
  return (
    <span
      className={styles.skeleton}
      style={{ width, height, ...(radius !== undefined ? { borderRadius: radius } : {}) }}
      aria-hidden="true"
    />
  );
}
