import type { ReactNode } from "react";

import Icon, { type IconName } from "@/components/ui/Icon";
import { IconTile } from "@/components/ui/primitives";
import SourceTag from "@/components/ui/SourceTag";
import type { DataSource } from "@/mocks/profile/types";

import styles from "./profile.module.css";

// Item do perfil (Profile Item Row, Figma 73:243): renda, despesa fixa ou dívida,
// com a origem do dado e a evidência vinda dos extratos.
export default function ProfileItemRow({
  icon,
  title,
  source,
  meta,
  detail,
  value,
  valueNote = "por mês",
  bordered = true,
}: {
  icon: IconName;
  title: string;
  source: DataSource;
  meta: string;
  detail?: string;
  value: ReactNode;
  valueNote?: string;
  bordered?: boolean;
}) {
  return (
    <div className={`${styles.itemRow} ${bordered ? styles.itemRowBordered : ""}`}>
      <IconTile icon={icon} tone="subtle" size={36} />
      <div className={styles.itemText}>
        <div className={styles.itemTop}>
          <p className="t-small-strong">{title}</p>
          <SourceTag source={source} />
        </div>
        <p className={`t-caption ${styles.muted}`}>{meta}</p>
        {detail && (
          <p className={`t-caption ${styles.detail}`}>
            <Icon name="sparkles" size={12} />
            <span>{detail}</span>
          </p>
        )}
      </div>
      <div className={styles.itemValue}>
        <span className="t-num-md">{value}</span>
        <span className={`t-caption ${styles.muted}`}>{valueNote}</span>
      </div>
    </div>
  );
}
