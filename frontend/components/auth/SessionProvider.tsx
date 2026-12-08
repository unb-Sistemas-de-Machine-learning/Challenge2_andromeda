"use client";

import { usePathname, useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";

import Button from "@/components/ui/Button";
import StatePanel from "@/components/ui/StatePanel";
import { getCurrentUser, logoutUser, type UserResponse } from "@/lib/api";
import { isUnauthorizedError, loginUrl, type SessionNotice } from "@/lib/auth";

import styles from "./SessionProvider.module.css";

// Revalida a sessão periodicamente e ao voltar para a aba: o cookie da API dura
// 30 minutos e não é renovado (ACCESS_TOKEN_EXPIRE_SECONDS).
const REVALIDATE_INTERVAL = 5 * 60 * 1000;

type Status = "verificando" | "autenticado" | "erro";

interface SessionContextValue {
  user: UserResponse;
  loggingOut: boolean;
  logoutError: string | null;
  logout: () => Promise<void>;
  // Para telas que recebem 401 da API fora da revalidação periódica.
  expire: () => Promise<void>;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function useSession() {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession precisa estar dentro do SessionProvider.");
  return value;
}

// Sessão das telas financeiras: confirma o usuário em /auth/me antes de mostrar
// o conteúdo e manda para o login quando a API responde 401.
export function SessionProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<UserResponse | null>(null);
  const [status, setStatus] = useState<Status>("verificando");
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);

  // Lido dentro dos callbacks sem refazer a verificação a cada navegação.
  const pathRef = useRef(pathname);
  useEffect(() => {
    pathRef.current = pathname;
  }, [pathname]);

  const leave = useCallback(
    (notice: SessionNotice) => {
      const { search } = window.location;
      router.replace(loginUrl(`${pathRef.current}${search}`, notice));
    },
    [router],
  );

  const expire = useCallback(async () => {
    // Remove o cookie inválido; sem isso o proxy deixaria entrar de novo.
    await logoutUser().catch(() => undefined);
    leave("expirada");
  }, [leave]);

  const verify = useCallback(async () => {
    try {
      const current = await getCurrentUser();
      setUser(current);
      setStatus("autenticado");
    } catch (error) {
      if (isUnauthorizedError(error)) {
        await expire();
        return;
      }
      // API fora do ar ou banco indisponível: não é motivo para deslogar.
      setStatus((current) => (current === "autenticado" ? current : "erro"));
    }
  }, [expire]);

  useEffect(() => {
    void verify();

    const interval = window.setInterval(() => void verify(), REVALIDATE_INTERVAL);
    function onVisible() {
      if (document.visibilityState === "visible") void verify();
    }
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearInterval(interval);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [verify]);

  const logout = useCallback(async () => {
    setLoggingOut(true);
    setLogoutError(null);
    try {
      await logoutUser();
      router.replace(loginUrl("/dashboard", "encerrada"));
    } catch {
      // O cookie é httpOnly: só a API consegue apagá-lo.
      setLogoutError("Não foi possível sair. Verifique a conexão e tente novamente.");
      setLoggingOut(false);
    }
  }, [router]);

  if (status === "autenticado" && user) {
    return (
      <SessionContext.Provider value={{ user, loggingOut, logoutError, logout, expire }}>
        {children}
      </SessionContext.Provider>
    );
  }

  return (
    <main className={styles.gate}>
      <h1 className="sr-only">Analisador · Finanças com IA</h1>
      {status === "erro" ? (
        <StatePanel
          icon="alert-triangle"
          tone="danger"
          role="alert"
          title="Não foi possível verificar sua sessão"
          actions={
            <Button
              onClick={() => {
                setStatus("verificando");
                void verify();
              }}
            >
              Tentar novamente
            </Button>
          }
        >
          O servidor não respondeu. Verifique se a API está em execução e tente novamente.
        </StatePanel>
      ) : (
        <p className={`t-small ${styles.loading}`} role="status">
          Verificando sua sessão…
        </p>
      )}
    </main>
  );
}
