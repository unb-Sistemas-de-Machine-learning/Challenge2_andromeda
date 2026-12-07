import type { ReactNode } from "react";

import { TextLink } from "./Card";
import type { IconName } from "./Icon";
import { IconTile, ProgressBar } from "./primitives";
import styles from "./DataNotice.module.css";

interface DataNoticeProps {
  icon: IconName;
  title: string;
  description: ReactNode;
  // Progresso até o mínimo de histórico (ex.: 1 de 2 meses).
  progress?: { current: number; total: number; unit: string };
  action?: { label: string; href: string | null };
}

// Aviso de dados ou histórico insuficiente (RNF09, RN05). Substitui gráficos e
// análises sem base suficiente: nunca mostrar gráfico zerado.
export default function DataNotice({
  icon,
  title,
  description,
  progress,
  action,
}: DataNoticeProps) {
  return (
    <div className={styles.notice} role="note">
      <div className={styles.header}>
        <IconTile icon={icon} tone="surface" />
        <p className="t-small-strong">{title}</p>
      </div>
      <p className={`t-small ${styles.description}`}>{description}</p>
      {progress && (
        <div className={styles.progress}>
          <ProgressBar
            value={(progress.current / progress.total) * 100}
            label={`${progress.current} de ${progress.total} ${progress.unit}`}
          />
          <span className={`t-label ${styles.progressLabel}`}>
            {progress.current} de {progress.total} {progress.unit}
          </span>
        </div>
      )}
      {action && <TextLink href={action.href}>{action.label}</TextLink>}
    </div>
  );
}
