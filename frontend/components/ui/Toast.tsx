"use client";

import { useEffect } from "react";

import Icon from "./Icon";
import styles from "./ui.module.css";

// Feedback de ação (Toast do Figma), fixado no canto inferior direito.
// Some sozinho depois de alguns segundos ou ao clicar no "×".
export default function Toast({
  title,
  description,
  tone = "success",
  onClose,
  duration = 6000,
}: {
  title: string;
  description?: string;
  tone?: "success" | "error";
  onClose: () => void;
  duration?: number;
}) {
  useEffect(() => {
    const timer = window.setTimeout(onClose, duration);
    return () => window.clearTimeout(timer);
  }, [onClose, duration, title, description]);

  return (
    <div className={styles.toast} role={tone === "error" ? "alert" : "status"}>
      <span
        className={`${styles.toastIcon} ${tone === "error" ? styles["toastIcon-error"] : ""}`}
      >
        <Icon name={tone === "error" ? "alert-triangle" : "check-circle"} size={16} />
      </span>
      <div className={styles.toastText}>
        <p className="t-small-strong">{title}</p>
        {description && <p className="t-caption">{description}</p>}
      </div>
      <button
        type="button"
        className={styles.toastClose}
        onClick={onClose}
        aria-label="Fechar aviso"
      >
        <Icon name="x" size={16} />
      </button>
    </div>
  );
}
