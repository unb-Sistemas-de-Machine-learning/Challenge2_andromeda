import Link from "next/link";
import type { ReactNode } from "react";

import Icon from "./Icon";
import styles from "./ui.module.css";

interface CardProps {
  children: ReactNode;
  className?: string;
  as?: "section" | "div" | "article";
  labelledBy?: string;
  // Âncora para links internos (ex.: #recomendacoes).
  id?: string;
}

export default function Card({
  children,
  className,
  as: Tag = "section",
  labelledBy,
  id,
}: CardProps) {
  return (
    <Tag
      id={id}
      className={[styles.card, className].filter(Boolean).join(" ")}
      aria-labelledby={labelledBy}
    >
      {children}
    </Tag>
  );
}

interface CardHeaderProps {
  title: string;
  subtitle?: string;
  id?: string;
  action?: { label: string; href: string | null };
  // Conteúdo extra à direita (badge, select etc.).
  aside?: ReactNode;
}

// Cabeçalho padrão: título, subtítulo opcional e link para a tela detalhada.
export function CardHeader({
  title,
  subtitle,
  id,
  action,
  aside,
}: CardHeaderProps) {
  return (
    <header className={styles.cardHeader}>
      <div className={styles.cardHeaderText}>
        <h2 id={id} className="t-h3">
          {title}
        </h2>
        {subtitle && <p className={`t-caption ${styles.muted}`}>{subtitle}</p>}
      </div>
      {aside}
      {action && <TextLink href={action.href}>{action.label}</TextLink>}
    </header>
  );
}

// Link de navegação com seta (componente "Link" do Figma).
// Sem rota (tela ainda não implementada), é exibido desabilitado.
export function TextLink({
  href,
  children,
}: {
  href: string | null;
  children: ReactNode;
}) {
  if (href === null) {
    return (
      <span
        className={`t-small-strong ${styles.textLink} ${styles.textLinkDisabled}`}
        aria-disabled="true"
        title="Tela ainda não disponível"
      >
        {children}
        <Icon name="arrow-right" size={16} />
      </span>
    );
  }

  return (
    <Link href={href} className={`t-small-strong ${styles.textLink}`}>
      {children}
      <Icon name="arrow-right" size={16} />
    </Link>
  );
}
