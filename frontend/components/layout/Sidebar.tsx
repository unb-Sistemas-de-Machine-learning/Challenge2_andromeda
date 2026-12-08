"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useState } from "react";

import { usePendingAlertsCount } from "@/components/alerts/AlertsProvider";
import { useSession } from "@/components/auth/SessionProvider";
import { ButtonLink } from "@/components/ui/Button";
import Icon, { type IconName } from "@/components/ui/Icon";
import { Avatar } from "@/components/ui/primitives";
import { emailInitial } from "@/lib/auth";
import { formatDate } from "@/lib/format";
import { routes } from "@/lib/routes";
import { getSidebarMock } from "@/mocks/session";

import styles from "./Sidebar.module.css";

interface NavItem {
  label: string;
  icon: IconName;
  href: string | null;
  counter?: number;
}

function NavLink({ item, active }: { item: NavItem; active: boolean }) {
  const content = (
    <>
      <Icon name={item.icon} size={20} />
      <span className={styles.navLabel}>{item.label}</span>
      {item.counter ? (
        <span
          className={`t-label ${styles.counter}`}
          aria-label={`${item.counter} pendentes`}
        >
          {item.counter}
        </span>
      ) : null}
    </>
  );

  // Telas que ainda não existem nesta branch ficam visíveis, mas inativas.
  if (item.href === null) {
    return (
      <span
        className={styles.navItem}
        aria-disabled="true"
        title="Tela ainda não disponível"
      >
        {content}
      </span>
    );
  }

  return (
    <Link
      href={item.href}
      className={`${styles.navItem} ${active ? styles.navItemActive : ""}`}
      aria-current={active ? "page" : undefined}
    >
      {content}
    </Link>
  );
}

export default function Sidebar() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [open, setOpen] = useState(false);
  const { user, logout, loggingOut, logoutError } = useSession();

  const estado = searchParams.get("estado");
  const sidebar = getSidebarMock(estado);
  // Pendentes da Central de alertas, já descontando o que foi tratado na sessão.
  const alertsPending = usePendingAlertsCount(estado);

  const menu: NavItem[] = [
    { label: "Dashboard", icon: "dashboard", href: routes.dashboard },
    { label: "Transações", icon: "transactions", href: routes.transacoes },
    { label: "Recorrentes", icon: "repeat", href: routes.recorrentes },
    {
      label: "Alertas",
      icon: "bell",
      href: routes.alertas,
      counter: alertsPending,
    },
    { label: "Economia", icon: "wallet", href: routes.economia },
    { label: "Objetivos", icon: "target", href: routes.objetivos },
  ];

  const account: NavItem[] = [
    { label: "Perfil financeiro", icon: "user", href: routes.perfil },
    { label: "Questionário de perfil", icon: "file-text", href: routes.questionario },
    { label: "Importações", icon: "upload", href: routes.importar },
  ];

  // Ativo é o item de rota mais específica: /perfil/questionario não marca
  // também "Perfil financeiro".
  const matches = (href: string | null): href is string =>
    href !== null && (pathname === href || pathname.startsWith(`${href}/`));
  const activeHref = [...menu, ...account]
    .map((item) => item.href)
    .filter(matches)
    .sort((a, b) => b.length - a.length)[0];
  const isActive = (href: string | null) => href !== null && href === activeHref;

  return (
    <aside className={`${styles.sidebar} ${open ? styles.sidebarOpen : ""}`}>
      <div className={styles.topRow}>
        <Link href={routes.dashboard} className={styles.brand}>
          <span className={styles.logo}>
            <Icon name="line-chart" size={18} />
          </span>
          <span className={styles.wordmark}>
            <span className="t-h3">Analisador</span>
            <span className={`t-caption ${styles.tertiary}`}>
              Finanças com IA
            </span>
          </span>
        </Link>

        <button
          type="button"
          className={styles.menuToggle}
          aria-expanded={open}
          aria-controls="app-sidebar-content"
          onClick={() => setOpen((value) => !value)}
        >
          <Icon name={open ? "x" : "dashboard"} size={20} />
          <span className="sr-only">{open ? "Fechar menu" : "Abrir menu"}</span>
        </button>
      </div>

      <div id="app-sidebar-content" className={styles.content}>
        <nav aria-label="Menu principal" className={styles.navGroup}>
          <p className={`t-overline ${styles.groupLabel}`}>Menu</p>
          {menu.map((item) => (
            <NavLink key={item.label} item={item} active={isActive(item.href)} />
          ))}
        </nav>

        <nav aria-label="Conta" className={styles.navGroup}>
          <p className={`t-overline ${styles.groupLabel}`}>Conta</p>
          {account.map((item) => (
            <NavLink key={item.label} item={item} active={isActive(item.href)} />
          ))}
        </nav>

        <div className={styles.spacer} />

        <section className={styles.importCard} aria-label="Importar extrato">
          <p className="t-small-strong">Novo extrato?</p>
          <p className={`t-caption ${styles.secondary}`}>
            Envie PDF digital, CSV ou OFX com movimentações de crédito, débito ou
            PIX para atualizar as análises.
          </p>
          <ButtonLink href={routes.importar} icon="upload" fullWidth>
            Importar dados
          </ButtonLink>
          <p className={`t-caption ${styles.tertiary}`}>
            {sidebar.lastImport
              ? `Última importação: ${formatDate(sidebar.lastImport)}`
              : "Nenhuma importação ainda"}
          </p>
        </section>

        {/* A API não retorna nome (C22): mostra só o e-mail da conta. */}
        <div className={styles.user}>
          <Avatar initials={emailInitial(user.email)} />
          <div className={styles.userText}>
            <span className="t-small-strong" title={user.email}>
              {user.email}
            </span>
            <span
              className={`t-caption ${styles.tertiary}`}
              title={`Conta criada em ${new Date(user.created_at).toLocaleDateString("pt-BR")}`}
            >
              Desde {new Date(user.created_at).toLocaleDateString("pt-BR")}
            </span>
          </div>
          <button
            type="button"
            className={styles.logout}
            onClick={() => void logout()}
            disabled={loggingOut}
            aria-busy={loggingOut || undefined}
            title="Sair"
          >
            <Icon name="log-out" size={20} />
            <span className="sr-only">{loggingOut ? "Saindo…" : "Sair"}</span>
          </button>
        </div>
        {logoutError && (
          <p className={`t-caption ${styles.logoutError}`} role="alert">
            {logoutError}
          </p>
        )}
      </div>
    </aside>
  );
}
