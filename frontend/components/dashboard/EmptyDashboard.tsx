"use client";

import { useState } from "react";

import Badge from "@/components/ui/Badge";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import Icon, { type IconName } from "@/components/ui/Icon";
import { DisclaimerFooter, IconTile } from "@/components/ui/primitives";
import { formatCurrency } from "@/lib/format";
import { demoProfileHref } from "@/lib/profile";
import { routes } from "@/lib/routes";
import type { EmptyDashboard as EmptyDashboardData } from "@/mocks/dashboard/types";

import styles from "./EmptyDashboard.module.css";

const FORMATS = ["PDF digital", "CSV", "OFX"];

const FEATURES: { icon: IconName; title: string; description: string }[] = [
  {
    icon: "wallet",
    title: "Indicadores do mês",
    description: "Receitas, despesas e saldo comparados ao mês anterior.",
  },
  {
    icon: "pie-chart",
    title: "Gastos por categoria",
    description: "Classificação automática que você pode corrigir quando quiser.",
  },
  {
    icon: "bell",
    title: "Alertas explicados",
    description:
      "Gastos acima do habitual e possíveis cobranças duplicadas, com o motivo.",
  },
  {
    icon: "lightbulb",
    title: "Recomendações",
    description: "Sugestões de economia e planejamento com base no seu histórico.",
  },
];

const STEPS = [
  {
    title: "Exporte o extrato",
    description:
      "No app ou site do banco, baixe o extrato do cartão ou da conta em PDF, CSV ou OFX.",
  },
  {
    title: "Envie o arquivo",
    description:
      "Identificamos o formato, extraímos e padronizamos as transações automaticamente.",
  },
  {
    title: "Confira e confirme",
    description:
      "Revise os dados e as categorias sugeridas antes de salvar. Correções ajudam o sistema a aprender.",
  },
];

// Estado vazio (Figma 22:633): perfil concluído, nenhum extrato importado.
// Nenhum gráfico é exibido sem dados.
export default function EmptyDashboard({ data }: { data: EmptyDashboardData }) {
  const [showHelp, setShowHelp] = useState(false);

  return (
    <>
      <section className={styles.hero} aria-labelledby="primeiros-passos">
        <div className={styles.heroContent}>
          <span className={styles.heroIcon}>
            <Icon name="upload" size={28} />
          </span>

          <div className={styles.titleGroup}>
            <p className="t-overline">Primeiros passos</p>
            <h2 id="primeiros-passos" className="t-h1">
              Importe seu primeiro extrato para começar
            </h2>
            <p className={`t-body ${styles.secondary}`}>
              As análises dependem das suas movimentações. Com o extrato, calculamos
              receitas, despesas e saldo, organizamos seus gastos por categoria e
              identificamos recorrências, alertas e oportunidades de economia.
            </p>
          </div>

          <div className={styles.formats}>
            <p className={styles.chips}>
              <span className="t-small-strong">Formatos aceitos:</span>
              {FORMATS.map((format) => (
                <Badge key={format} tone="brand">
                  {format}
                </Badge>
              ))}
            </p>
            <p className={`t-caption ${styles.muted}`}>
              Movimentações de crédito, débito e PIX. Se o seu banco oferecer CSV ou OFX,
              prefira esses formatos. PDFs escaneados não são aceitos.
            </p>
          </div>

          <div className={styles.actions}>
            <ButtonLink href={routes.importar} variant="primary" icon="upload">
              Importar dados
            </ButtonLink>
            <Button
              variant="ghost"
              aria-expanded={showHelp}
              aria-controls="ajuda-extrato"
              onClick={() => setShowHelp((current) => !current)}
            >
              Como exportar o extrato do meu banco?
            </Button>
          </div>

          {showHelp && (
            <div id="ajuda-extrato" className={`t-small ${styles.help}`}>
              <p>
                No app ou internet banking, procure por “Extrato” ou “Fatura”, escolha
                o período e use a opção de exportar ou compartilhar.
              </p>
              <p>
                Prefira CSV ou OFX quando estiverem disponíveis. Se só houver PDF, baixe
                o arquivo original do banco, não uma foto ou digitalização.
              </p>
            </div>
          )}

          <p className={`t-caption ${styles.privacy}`}>
            <Icon name="shield-check" size={16} />
            Seus dados financeiros são usados apenas para gerar as suas análises.
          </p>
        </div>

        <div className={styles.features}>
          <h3 className="t-h3">Depois da importação, você verá</h3>
          <ul>
            {FEATURES.map((feature) => (
              <li key={feature.title} className={styles.feature}>
                <IconTile icon={feature.icon} tone="brand" size={36} />
                <span className={styles.featureText}>
                  <span className="t-small-strong">{feature.title}</span>
                  <span className={`t-caption ${styles.secondary}`}>
                    {feature.description}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <ol className={styles.steps}>
        {STEPS.map((step, index) => (
          <li key={step.title} className={styles.step}>
            <span className={`t-label ${styles.stepNumber}`}>{index + 1}</span>
            <span className={styles.stepText}>
              <span className="t-small-strong">{step.title}</span>
              <span className={`t-small ${styles.secondary}`}>{step.description}</span>
            </span>
          </li>
        ))}
      </ol>

      {/* Sem API de perfil financeiro, o modo real não mostra este cartão. */}
      {data.profileHighlights.length > 0 && (
        <Card>
          <CardHeader
            title="Já recebemos do seu perfil"
            subtitle="Essas informações serão usadas junto com o extrato"
            action={{ label: "Editar perfil", href: demoProfileHref(routes.perfil) }}
          />
          <ul className={styles.profileItems}>
            {data.profileHighlights.map((item) => (
              <li key={item.label} className={styles.profileItem}>
                <IconTile icon={item.icon} tone="surface" />
                <span className={styles.profileText}>
                  <span className={`t-caption ${styles.secondary}`}>{item.label}</span>
                  <span className="t-num-lg">{formatCurrency(item.value)}</span>
                  <span className={`t-caption ${styles.muted}`}>{item.note}</span>
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <DisclaimerFooter>{data.disclaimer}</DisclaimerFooter>
    </>
  );
}
