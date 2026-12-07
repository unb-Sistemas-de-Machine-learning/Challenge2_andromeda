import { Suspense, type ReactNode } from "react";

import Sidebar from "@/components/layout/Sidebar";
import { jakarta } from "@/lib/fonts";

import "@/styles/tokens.css";
import styles from "./app-shell.module.css";

// Shell das telas autenticadas (Dashboard e Perfil): sidebar + área principal.
export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <div className={`app-theme ${jakarta.variable} ${styles.shell}`}>
      {/* A sidebar lê ?estado= para refletir o estado mockado do dashboard. */}
      <Suspense fallback={<div className={styles.sidebarFallback} />}>
        <Sidebar />
      </Suspense>
      <main className={styles.main}>{children}</main>
    </div>
  );
}
