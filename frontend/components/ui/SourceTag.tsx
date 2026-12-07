import type { DataSource } from "@/mocks/profile/types";

import Icon from "./Icon";
import styles from "./ui.module.css";

const SOURCES: Record<DataSource, { label: string; icon: "pencil" | "file-text" }> = {
  manual: { label: "Informado por você", icon: "pencil" },
  detected: { label: "Detectado nos extratos", icon: "file-text" },
};

// Origem do dado no perfil: informado pelo usuário ou detectado nos extratos.
export default function SourceTag({ source }: { source: DataSource }) {
  const { label, icon } = SOURCES[source];
  return (
    <span className={`t-label ${styles.sourceTag} ${styles[`sourceTag-${source}`]}`}>
      <Icon name={icon} size={12} />
      {label}
    </span>
  );
}
