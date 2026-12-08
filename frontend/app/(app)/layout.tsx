import { Suspense, type ReactNode } from "react";

import { AlertsProvider } from "@/components/alerts/AlertsProvider";
import { SessionProvider } from "@/components/auth/SessionProvider";
import Sidebar from "@/components/layout/Sidebar";
import { jakarta } from "@/lib/fonts";

import "@/styles/tokens.css";
import styles from "./app-shell.module.css";

// Shell das telas autenticadas: sidebar + área principal. O proxy.ts barra quem
// não tem cookie de sessão; o SessionProvider confirma o usuário na API. O
// AlertsProvider mantém as ações nos alertas para o contador da sidebar e do Dashboard.
export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <div className={`app-theme ${jakarta.variable} ${styles.shell}`}>
      <SessionProvider>
        <AlertsProvider>
          {/* A sidebar lê ?estado= para refletir o estado mockado da tela. */}
          <Suspense fallback={<div className={styles.sidebarFallback} />}>
            <Sidebar />
          </Suspense>
          <main className={styles.main}>{children}</main>
        </AlertsProvider>
      </SessionProvider>
    </div>
  );
}
