import type { ReactNode } from "react";

import Badge from "@/components/ui/Badge";
import Icon from "@/components/ui/Icon";
import { IconTile } from "@/components/ui/primitives";
import { formatCurrency, formatDateShort, formatPercent } from "@/lib/format";
import { jakarta } from "@/lib/fonts";
import { authPitch, authPreview } from "@/mocks/auth";

import "@/styles/tokens.css";
import styles from "./AuthLayout.module.css";

// Marca do produto, versão para fundo verde-petróleo (Logo/Dark do Figma).
function BrandLogo() {
  return (
    <div className={styles.logo}>
      <span className={styles.logoMark}>
        <Icon name="line-chart" size={18} />
      </span>
      <span className={styles.wordmark}>
        <span className={`t-h3 ${styles.logoName}`}>Analisador</span>
        <span className={`t-caption ${styles.logoTagline}`}>Finanças com IA</span>
      </span>
    </div>
  );
}

// Prévia estática de um KPI e de um alerta, com dados demonstrativos.
function ProductPreview() {
  const { kpi, alert } = authPreview;
  const change = ((kpi.value - kpi.previousValue) / kpi.previousValue) * 100;

  return (
    <div className={styles.preview}>
      <p className={`t-caption ${styles.previewLabel}`}>
        <Icon name="info" size={14} />
        Prévia com dados demonstrativos
      </p>

      <div className={styles.kpiCard}>
        <div className={styles.kpiHeader}>
          <p className={`t-body-md ${styles.kpiLabel}`}>{kpi.label}</p>
          <IconTile icon="wallet" tone="brand" />
        </div>
        <p className="t-kpi">{formatCurrency(kpi.value)}</p>
        <div className={styles.kpiComparison}>
          <span className={`t-label ${styles.delta}`}>
            <Icon name="arrow-down" size={12} />
            {formatPercent(Math.abs(change))}
          </span>
          <span className={`t-small ${styles.muted}`}>
            vs. {kpi.previousLabel}: {formatCurrency(kpi.previousValue)}
          </span>
        </div>
      </div>

      <div className={styles.alertItem}>
        <IconTile icon="alert-triangle" tone="subtle" />
        <div className={styles.alertContent}>
          <div className={styles.alertTop}>
            <p className={`t-small-strong ${styles.alertTitle}`}>{alert.title}</p>
            <Badge tone="danger">{alert.level}</Badge>
          </div>
          <p className={`t-small ${styles.alertDescription}`}>
            {alert.description}
          </p>
          <p className={`t-caption ${styles.alertMeta}`}>
            <Icon name="sparkles" size={12} />
            <span>{alert.method}</span>
            <span aria-hidden="true">·</span>
            <span>{formatDateShort(alert.date)}</span>
          </p>
        </div>
      </div>
    </div>
  );
}

// Painel de produto do desktop (Product panel do Figma).
function ProductPanel() {
  return (
    <aside className={styles.productPanel}>
      <BrandLogo />

      <div className={styles.pitch}>
        <p className={`t-overline ${styles.onBrandMuted}`}>
          {authPitch.overline}
        </p>
        <p className={styles.headline}>{authPitch.headline}</p>
        <p className={`t-body ${styles.onBrandMuted}`}>
          {authPitch.description}
        </p>
        <ul className={styles.highlights}>
          {authPitch.highlights.map((highlight) => (
            <li key={highlight} className={`t-small ${styles.highlight}`}>
              <span className={styles.check} aria-hidden="true">
                <Icon name="check" size={12} />
              </span>
              {highlight}
            </li>
          ))}
        </ul>
        <ProductPreview />
      </div>

      <p className={`t-caption ${styles.footer}`}>{authPitch.footer}</p>
    </aside>
  );
}

// Estrutura das telas de Login e Cadastro: painel de produto + formulário no
// desktop; cabeçalho compacto + formulário abaixo de 1024px.
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className={`app-theme ${jakarta.variable} ${styles.page}`}>
      <ProductPanel />

      <header className={styles.mobileHeader}>
        <div className={styles.mobileHeaderInner}>
          <BrandLogo />
          <p className={styles.mobileHeadline}>{authPitch.headline}</p>
        </div>
      </header>

      <main className={styles.formPanel}>{children}</main>
    </div>
  );
}
