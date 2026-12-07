import type { ReactNode } from "react";

import { DemoPill } from "@/components/ui/primitives";

import styles from "./PageHeader.module.css";

interface PageHeaderProps {
  title: string;
  subtitle: string;
  // Botões à direita do selo "Dados demonstrativos".
  actions?: ReactNode;
}

export default function PageHeader({ title, subtitle, actions }: PageHeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.title}>
        <h1 className="t-h1">{title}</h1>
        <p className={`t-body ${styles.subtitle}`}>{subtitle}</p>
      </div>
      <div className={styles.aside}>
        <DemoPill />
        {actions}
      </div>
    </header>
  );
}
