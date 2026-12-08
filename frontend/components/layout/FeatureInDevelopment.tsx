"use client";

import { useEffect, useState } from "react";

import { useSession } from "@/components/auth/SessionProvider";
import PageHeader from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import Card, { CardHeader, TextLink } from "@/components/ui/Card";
import type { IconName } from "@/components/ui/Icon";
import StatePanel from "@/components/ui/StatePanel";
import { DisclaimerFooter, IconTile } from "@/components/ui/primitives";
import { isUnauthorizedError } from "@/lib/auth";
import { formatDate } from "@/lib/format";
import { fetchImportsSummary, type ImportsSummary } from "@/lib/importsApi";
import { routes } from "@/lib/routes";

import styles from "./FeatureInDevelopment.module.css";

type ImportsState =
  | { status: "carregando" }
  | { status: "erro" }
  | { status: "pronto"; summary: ImportsSummary };

// Extratos já importados (GET /imports): o único dado real destas telas hoje.
function ImportsCard({ usage }: { usage: string }) {
  const { expire } = useSession();
  const [state, setState] = useState<ImportsState>({ status: "carregando" });

  useEffect(() => {
    let active = true;
    fetchImportsSummary()
      .then((summary) => active && setState({ status: "pronto", summary }))
      .catch((error: unknown) => {
        if (!active) return;
        if (isUnauthorizedError(error)) {
          void expire();
          return;
        }
        setState({ status: "erro" });
      });
    return () => {
      active = false;
    };
  }, [expire]);

  const summary = state.status === "pronto" ? state.summary : null;
  const text =
    state.status === "carregando"
      ? "Verificando seus extratos…"
      : state.status === "erro"
        ? "Não foi possível consultar suas importações agora."
        : summary && summary.count > 0
          ? `${summary.count} ${summary.count === 1 ? "extrato importado" : "extratos importados"}${
              summary.lastDate ? ` · último em ${formatDate(summary.lastDate)}` : ""
            }`
          : "Nenhum extrato importado ainda.";

  return (
    <Card>
      <CardHeader title="Seus dados" subtitle="Extratos já disponíveis para a análise" />
      <div className={styles.dataRow}>
        <IconTile icon="file-text" tone="subtle" />
        <p
          className="t-small-strong"
          role={state.status === "carregando" ? "status" : undefined}
        >
          {text}
        </p>
      </div>
      <p className={`t-small ${styles.secondary}`}>{usage}</p>
      {summary && summary.count > 0 ? (
        <TextLink href={routes.transacoes}>Ver transações importadas</TextLink>
      ) : (
        <TextLink href={routes.importar}>Importar extrato</TextLink>
      )}
    </Card>
  );
}

// Tela do menu cuja API ainda não existe (modo real, sem ?estado=). Mantém o
// cabeçalho e a grade do Figma, explica o que falta e leva à demonstração
// identificada, sem números nem ações que pareçam funcionar.
export default function FeatureInDevelopment({
  title,
  subtitle,
  icon,
  description,
  upcoming,
  usage,
  demoHref,
}: {
  title: string;
  subtitle: string;
  icon: IconName;
  description: string;
  // O que a tela vai mostrar quando a API existir (descrição, não dado).
  upcoming: { icon: IconName; title: string; description: string }[];
  // Como os extratos importados serão usados por esta tela.
  usage: string;
  demoHref: string;
}) {
  return (
    <>
      <PageHeader
        title={title}
        subtitle={subtitle}
        demo={false}
        actions={
          <ButtonLink href={demoHref} variant="secondary" icon="sparkles">
            Ver demonstração
          </ButtonLink>
        }
      />

      <Card>
        <StatePanel icon={icon} title="Funcionalidade em desenvolvimento">
          {description}
        </StatePanel>
      </Card>

      <div className={styles.grid}>
        <Card>
          <CardHeader
            title="O que esta tela vai mostrar"
            subtitle="Disponível quando o serviço correspondente estiver ativo"
          />
          <ul className={styles.upcoming}>
            {upcoming.map((item) => (
              <li key={item.title} className={styles.upcomingItem}>
                <IconTile icon={item.icon} tone="brand" size={36} />
                <span className={styles.upcomingText}>
                  <span className="t-small-strong">{item.title}</span>
                  <span className={`t-caption ${styles.secondary}`}>{item.description}</span>
                </span>
              </li>
            ))}
          </ul>
        </Card>
        <ImportsCard usage={usage} />
      </div>

      <DisclaimerFooter>
        Esta tela ainda não tem dados reais. Use “Ver demonstração” para conhecer o protótipo, com
        dados fictícios sempre identificados como demonstração.
      </DisclaimerFooter>
    </>
  );
}
