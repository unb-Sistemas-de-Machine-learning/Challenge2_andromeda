import type { ReactNode } from "react";

import Icon, { type IconName } from "./Icon";
import styles from "./ui.module.css";

// Estado de página (State Panel do Figma): vazio, sem resultados de filtro ou
// erro de carregamento. A ação muda de variante e rótulo conforme o caso.
export default function StatePanel({
  icon,
  tone = "brand",
  title,
  children,
  actions,
  role,
}: {
  icon: IconName;
  tone?: "brand" | "danger";
  title: string;
  children: ReactNode;
  actions?: ReactNode;
  role?: "status" | "alert";
}) {
  return (
    <div className={styles.statePanel} role={role}>
      <span
        className={`${styles.statePanelIcon} ${tone === "danger" ? styles["statePanelIcon-danger"] : ""}`}
      >
        <Icon name={icon} size={24} />
      </span>
      <h3 className={styles.statePanelTitle}>{title}</h3>
      <p className={`t-body ${styles.statePanelText}`}>{children}</p>
      {actions && <div className={styles.statePanelActions}>{actions}</div>}
    </div>
  );
}
