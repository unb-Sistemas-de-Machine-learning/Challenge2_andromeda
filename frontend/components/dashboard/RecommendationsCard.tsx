"use client";

import { useState } from "react";

import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
import Icon, { type IconName } from "@/components/ui/Icon";
import { IconTile } from "@/components/ui/primitives";
import { demoRoutes } from "@/lib/routes";
import type {
  RecommendationItem,
  RecommendationsData,
} from "@/mocks/dashboard/types";

import { RECOMMENDATIONS_ANCHOR } from "./RecommendationsSummary";
import styles from "./dashboard.module.css";

type Feedback = "util" | "nao-util" | "ja-faco";

const FEEDBACK_OPTIONS: { value: Feedback; label: string; icon: IconName }[] = [
  { value: "util", label: "Útil", icon: "thumbs-up" },
  { value: "nao-util", label: "Não útil", icon: "thumbs-down" },
  { value: "ja-faco", label: "Já faço", icon: "check-circle" },
];

const TYPES = {
  economia: { label: "Oportunidade de economia", icon: "lightbulb" },
  planejamento: { label: "Planejamento financeiro", icon: "target" },
} as const;

// Recomendação (EP07): explica a base de dados usada, rotula a estimativa e
// coleta o feedback do usuário.
function Recommendation({ item }: { item: RecommendationItem }) {
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const type = TYPES[item.type];

  return (
    <article className={`${styles.recommendation} ${styles[`recommendation-${item.type}`] ?? ""}`}>
      <div className={styles.recommendationHeader}>
        <IconTile icon={type.icon} tone="surface" size={28} />
        <p className="t-overline">{type.label}</p>
        <Badge tone="brand">Estimativa</Badge>
      </div>
      <h3 className="t-h3">{item.title}</h3>
      <p className={`t-small ${styles.secondary}`}>{item.description}</p>
      <p className={styles.impact}>
        <span className={`t-num-lg ${styles.brandText}`}>{item.impact}</span>
        <span className={`t-small ${styles.secondary}`}>{item.impactNote}</span>
      </p>
      <div className={styles.basis}>
        <Icon name="info" size={14} />
        <p className="t-caption">{item.basis}</p>
      </div>
      <div className={styles.feedback}>
        <p className={`t-caption ${styles.muted}`} id={`feedback-${item.id}`}>
          {feedback
            ? "Obrigado! Seu retorno ajuda a melhorar as próximas recomendações."
            : "Esta recomendação foi útil?"}
        </p>
        <div
          className={styles.feedbackButtons}
          role="group"
          aria-labelledby={`feedback-${item.id}`}
        >
          {FEEDBACK_OPTIONS.map((option) => (
            <Button
              key={option.value}
              size="sm"
              variant="secondary"
              icon={option.icon}
              aria-pressed={feedback === option.value}
              className={feedback === option.value ? styles.feedbackSelected : undefined}
              onClick={() =>
                setFeedback((current) => (current === option.value ? null : option.value))
              }
            >
              {option.label}
            </Button>
          ))}
        </div>
      </div>
    </article>
  );
}

// Recomendações (Figma 15:540). Sem histórico, mostra o que falta (RNF09).
export default function RecommendationsCard({ data }: { data: RecommendationsData }) {
  return (
    <Card id={RECOMMENDATIONS_ANCHOR} className={styles.recommendationsCard}>
      <CardHeader
        title="Recomendações"
        subtitle={data.subtitle}
        action={{ label: "Ver economia", href: demoRoutes.economia }}
      />
      {data.pending && <DataNotice {...data.pending} />}
      {data.items.map((item) => (
        <Recommendation key={item.id} item={item} />
      ))}
    </Card>
  );
}
