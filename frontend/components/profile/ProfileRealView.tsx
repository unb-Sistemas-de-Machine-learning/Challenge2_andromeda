"use client";

import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/auth/SessionProvider";
import PageHeader from "@/components/layout/PageHeader";
import Badge from "@/components/ui/Badge";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card, { CardHeader, TextLink } from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
import Icon from "@/components/ui/Icon";
import StatePanel from "@/components/ui/StatePanel";
import { FormAlert } from "@/components/ui/forms";
import {
  Avatar,
  DisclaimerFooter,
  IconTile,
  ProgressBar,
  Skeleton,
} from "@/components/ui/primitives";
import {
  listProfileAssessments,
  type CurrentProfile,
  type ProfileAssessment,
} from "@/lib/api";
import { emailInitial, isUnauthorizedError } from "@/lib/auth";
import { formatDate, formatPercent } from "@/lib/format";
import {
  MIN_VALID_ANSWERS,
  STATUS_BADGES,
  fetchRealProfile,
  formatDateTime,
  rankScores,
  resultHeadline,
  type ImportsSummary,
  type RealProfileData,
} from "@/lib/profileApi";
import { routes } from "@/lib/routes";
import type { Notice } from "@/mocks/dashboard/types";

import styles from "./profile.module.css";
import QuestionnaireModal from "./QuestionnaireModal";

type Phase =
  | { status: "carregando" }
  | { status: "erro" }
  | { status: "pronto"; data: RealProfileData };

// Seções do Figma que ainda não têm endpoint: nada é exibido nem salvo.
export const UNAVAILABLE_SECTIONS: Record<
  "incomes" | "expenses" | "debts" | "goals" | "preferences",
  { title: string; subtitle: string; notice: Notice }
> = {
  incomes: {
    title: "Rendas",
    subtitle: "Salário, renda extra e outras entradas",
    notice: {
      icon: "trending-up",
      title: "Cadastro de rendas ainda não disponível",
      description:
        "A API ainda não recebe rendas. Nenhum valor é exibido ou salvo aqui até a integração existir.",
    },
  },
  expenses: {
    title: "Despesas fixas e assinaturas",
    subtitle: "Aluguel, contas e assinaturas",
    notice: {
      icon: "repeat",
      title: "Despesas fixas ainda não disponíveis",
      description:
        "Não há endpoint para informar despesas fixas nem para confirmar as detectadas nos extratos.",
    },
  },
  debts: {
    title: "Dívidas e parcelamentos",
    subtitle: "Empréstimos, financiamentos e parcelas",
    notice: {
      icon: "credit-card",
      title: "Dívidas e parcelas ainda não disponíveis",
      description: "O cadastro de dívidas e parcelamentos ainda não tem API.",
    },
  },
  goals: {
    title: "Objetivos financeiros",
    subtitle: "Metas e prazos",
    notice: {
      icon: "target",
      title: "Objetivos ainda não integrados",
      description:
        "O cadastro de objetivos e o acompanhamento das metas ainda não têm API.",
    },
  },
  preferences: {
    title: "Preferências",
    subtitle: "Finalidade de uso e perfil de risco",
    notice: {
      icon: "settings",
      title: "Preferências ainda não disponíveis",
      description:
        "Finalidade de uso, perfil de risco e sugestões de alocação ainda não podem ser salvas.",
    },
  },
};

export function UnavailableSection({
  section,
}: {
  section: keyof typeof UNAVAILABLE_SECTIONS;
}) {
  const { title, subtitle, notice } = UNAVAILABLE_SECTIONS[section];
  return (
    <Card>
      <CardHeader title={title} subtitle={subtitle} />
      <DataNotice {...notice} />
    </Card>
  );
}

// Resultado atual do questionário (GET /profiles/me).
function BehaviorCard({
  profile,
  onQuestionnaire,
}: {
  profile: CurrentProfile | null;
  onQuestionnaire: () => void;
}) {
  if (!profile) {
    return (
      <Card>
        <CardHeader
          title="Perfil comportamental"
          subtitle="Resultado do questionário de perfil"
        />
        <DataNotice
          icon="file-text"
          title="Você ainda não respondeu ao questionário"
          description="Responda às perguntas sobre seus hábitos para identificar seu perfil financeiro predominante."
        />
        <Button variant="primary" icon="file-text" onClick={onQuestionnaire}>
          Fazer primeiro questionário
        </Button>
      </Card>
    );
  }

  const result = profile.data;
  const headline = resultHeadline(result);
  const badge = STATUS_BADGES[result.status];
  const scores = rankScores(result);

  return (
    <Card>
      <CardHeader
        title="Perfil comportamental"
        subtitle={`Resultado do questionário · atualizado em ${formatDateTime(profile.updated_at)}`}
        aside={badge && <Badge tone={badge.tone}>{badge.label}</Badge>}
      />

      <div className={styles.result}>
        <IconTile icon="user" tone="brand" size={40} />
        <div className={styles.userText}>
          <p className={`t-overline ${styles.brandText}`}>
            {headline.overline}
          </p>
          <p className="t-h1">{headline.title}</p>
          <p className={`t-caption ${styles.muted}`}>
            {result.status === "insuficiente"
              ? `${result.respostas_validas} respostas válidas; o resultado exige ao menos ${MIN_VALID_ANSWERS}.`
              : result.status === "misto"
                ? `Os dois perfis ficaram próximos: ${result.respostas_validas} respostas válidas.`
                : `${result.respostas_validas} respostas válidas${
                    result.secundario
                      ? ` · segundo perfil: ${result.secundario}`
                      : ""
                  }`}
          </p>
        </div>
      </div>

      <ul className={styles.scores} aria-label="Pontuação por perfil">
        {scores.map((score) => (
          <li key={score.name} className={styles.score}>
            <p className={styles.scoreHead}>
              <span className="t-small-strong">{score.name}</span>
              <span className={`t-small ${styles.secondary}`}>
                {score.percent !== undefined &&
                  `${formatPercent(score.percent)} · `}
                {score.points} {score.points === 1 ? "ponto" : "pontos"}
              </span>
            </p>
            {score.percent !== undefined && (
              <ProgressBar
                value={score.percent}
                label={`${score.name}: ${formatPercent(score.percent)}`}
              />
            )}
          </li>
        ))}
      </ul>

      <Button variant="ghost" icon="arrow-right" onClick={onQuestionnaire}>
        Refazer questionário
      </Button>
    </Card>
  );
}

// Avaliações salvas, da mais recente para a mais antiga (GET /profiles/assessments).
// Se a consulta falhar, o erro fica só neste cartão, com nova tentativa local.
function HistoryCard({ initial }: { initial: ProfileAssessment[] | null }) {
  const { expire } = useSession();
  const [assessments, setAssessments] = useState(initial);
  const [retrying, setRetrying] = useState(false);

  async function retry() {
    setRetrying(true);
    try {
      setAssessments(await listProfileAssessments());
    } catch (error) {
      if (isUnauthorizedError(error)) {
        void expire();
        return;
      }
      setAssessments(null);
    } finally {
      setRetrying(false);
    }
  }

  const subtitle =
    assessments === null
      ? "Não foi possível carregar o histórico"
      : assessments.length === 0
        ? "Nenhuma avaliação salva"
        : `${assessments.length} ${assessments.length === 1 ? "avaliação salva" : "avaliações salvas"}`;

  return (
    <Card>
      <CardHeader title="Histórico de avaliações" subtitle={subtitle} />
      {assessments === null ? (
        <div className={styles.sectionError}>
          <FormAlert
            tone="error"
            title="Histórico indisponível no momento."
            description="O restante do perfil continua atualizado. Tente carregar o histórico novamente em instantes."
          />
          <div>
            <Button
              size="sm"
              onClick={() => void retry()}
              disabled={retrying}
              aria-busy={retrying || undefined}
            >
              {retrying ? "Carregando…" : "Tentar novamente"}
            </Button>
          </div>
        </div>
      ) : assessments.length === 0 ? (
        <p className={`t-small ${styles.muted}`}>
          As avaliações aparecem aqui depois que você salvar o questionário.
        </p>
      ) : (
        <ul className={styles.history}>
          {assessments.map((assessment) => {
            const badge = STATUS_BADGES[assessment.result.status];
            const headline = resultHeadline(assessment.result);
            return (
              <li key={assessment.assessment_id} className={styles.historyItem}>
                <span className={styles.userText}>
                  <span className="t-small-strong">
                    {formatDateTime(assessment.completed_at)}
                  </span>
                  <span className={`t-caption ${styles.muted}`}>
                    {assessment.result.status === "insuficiente"
                      ? `${assessment.result.respostas_validas} respostas válidas`
                      : headline.title}
                  </span>
                </span>
                {badge && <Badge tone={badge.tone}>{badge.label}</Badge>}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

function DataSourcesCard({ imports }: { imports: ImportsSummary | null }) {
  const subtitle =
    imports === null
      ? "Não foi possível consultar as importações"
      : imports.count === 0
        ? "Nenhum extrato importado"
        : `${imports.count} ${imports.count === 1 ? "extrato importado" : "extratos importados"}${
            imports.lastDate
              ? ` · último em ${formatDate(imports.lastDate)}`
              : ""
          }`;

  return (
    <Card>
      <CardHeader title="Fontes de dados" subtitle={subtitle} />
      <div className={styles.sourceItem}>
        <IconTile icon="file-text" tone="subtle" />
        <div className={styles.userText}>
          <p className="t-small-strong">Extratos importados</p>
          <p className={`t-caption ${styles.muted}`}>PDF digital, CSV ou OFX</p>
        </div>
      </div>
      <TextLink href={routes.importar}>Ver importações</TextLink>
      <p className={`t-caption ${styles.privacy}`}>
        <Icon name="shield-check" size={16} />
        Seus dados são usados apenas para gerar as suas análises e
        recomendações.
      </p>
    </Card>
  );
}

function LoadingProfile() {
  return (
    <div className={styles.body} role="status">
      <span className="sr-only">Carregando seu perfil…</span>
      {[0, 1].map((column) => (
        <div key={column} className={styles.column} aria-hidden="true">
          {[0, 1].map((index) => (
            <Card key={index}>
              <Skeleton width="40%" height={16} />
              <Skeleton
                width="100%"
                height={column === 0 ? 120 : 64}
                radius={8}
              />
            </Card>
          ))}
        </div>
      ))}
    </div>
  );
}

// Perfil Financeiro com os dados reais (sem ?estado=). Só o questionário de
// perfil e os dados da conta têm API; as demais seções explicam o que falta.
export default function ProfileRealView({
  openQuestionnaire = false,
}: {
  openQuestionnaire?: boolean;
}) {
  const { user, expire } = useSession();
  const [phase, setPhase] = useState<Phase>({ status: "carregando" });
  const [questionnaireOpen, setQuestionnaireOpen] = useState(openQuestionnaire);
  const [savedNotice, setSavedNotice] = useState(false);

  function assessmentSaved(assessment: ProfileAssessment) {
    setPhase((current) =>
      current.status !== "pronto"
        ? current
        : {
            status: "pronto",
            data: {
              ...current.data,
              profile: {
                user_id: user.user_id,
                data: assessment.result,
                updated_at: assessment.completed_at,
              },
              assessments:
                current.data.assessments === null
                  ? null
                  : [
                      assessment,
                      ...current.data.assessments.filter(
                        (item) =>
                          item.assessment_id !== assessment.assessment_id,
                      ),
                    ],
            },
          },
    );
    setQuestionnaireOpen(false);
    setSavedNotice(true);
  }

  const load = useCallback(async () => {
    setPhase({ status: "carregando" });
    try {
      setPhase({ status: "pronto", data: await fetchRealProfile() });
    } catch (error) {
      // Sessão expirada volta para o login; os demais erros mostram "Tentar novamente".
      if (isUnauthorizedError(error)) {
        void expire();
        return;
      }
      setPhase({ status: "erro" });
    }
  }, [expire]);

  useEffect(() => {
    void load();
  }, [load]);

  const data = phase.status === "pronto" ? phase.data : null;

  return (
    <>
      <PageHeader
        title="Perfil financeiro"
        subtitle="Informações usadas para personalizar suas análises e recomendações."
        demo={false}
        actions={
          <>
            <ButtonLink
              href={routes.perfilEditar}
              variant="secondary"
              icon="pencil"
            >
              Editar perfil
            </ButtonLink>
            <Button
              onClick={() => setQuestionnaireOpen(true)}
              disabled={!data}
              variant="primary"
              icon="file-text"
            >
              {!data
                ? "Questionário de perfil"
                : data.profile
                  ? "Refazer questionário"
                  : "Fazer primeiro questionário"}
            </Button>
          </>
        }
      />

      {savedNotice && (
        <FormAlert
          tone="success"
          title="Perfil atualizado. Suas respostas foram salvas."
        />
      )}
      {phase.status === "carregando" && <LoadingProfile />}

      {phase.status === "erro" && (
        <Card>
          <StatePanel
            icon="alert-triangle"
            tone="danger"
            role="alert"
            title="Não foi possível carregar o perfil"
            actions={
              <Button onClick={() => void load()}>Tentar novamente</Button>
            }
          >
            Ocorreu um problema ao buscar seu perfil. Verifique sua conexão e
            tente novamente em alguns instantes.
          </StatePanel>
        </Card>
      )}

      {data && (
        <div className={styles.body}>
          <div className={styles.column}>
            <BehaviorCard
              profile={data.profile}
              onQuestionnaire={() => setQuestionnaireOpen(true)}
            />
            <HistoryCard
              key={data.profile?.updated_at ?? "empty"}
              initial={data.assessments}
            />
            <UnavailableSection section="incomes" />
            <UnavailableSection section="expenses" />
            <UnavailableSection section="debts" />
          </div>

          <div className={`${styles.column} ${styles.side}`}>
            <Card>
              <CardHeader title="Dados pessoais" />
              {/* A API não retorna nome (C22): mostra só o e-mail da conta. */}
              <div className={styles.user}>
                <Avatar initials={emailInitial(user.email)} />
                <div className={styles.userText}>
                  <p className="t-body-md">{user.email}</p>
                  <p className={`t-caption ${styles.muted}`}>E-mail da conta</p>
                </div>
              </div>
              <dl className={styles.facts}>
                <div>
                  <dt className={styles.secondary}>Conta criada em</dt>
                  <dd className="t-small-strong">
                    {new Date(user.created_at).toLocaleDateString("pt-BR")}
                  </dd>
                </div>
                <div>
                  <dt className={styles.secondary}>
                    Uso dos dados para treinar modelos
                  </dt>
                  <dd className="t-small-strong">
                    {user.consent_training ? "Autorizado" : "Não autorizado"}
                  </dd>
                </div>
              </dl>
            </Card>
            <UnavailableSection section="goals" />
            <UnavailableSection section="preferences" />
            <DataSourcesCard imports={data.imports} />
          </div>
        </div>
      )}

      {questionnaireOpen && data && (
        <QuestionnaireModal
          first={!data.profile}
          onClose={() => setQuestionnaireOpen(false)}
          onSaved={assessmentSaved}
        />
      )}

      <DisclaimerFooter>
        Perfil calculado a partir das suas respostas ao questionário. Renda,
        despesas, dívidas, objetivos e preferências aparecem aqui quando os
        serviços correspondentes estiverem disponíveis. As análises não
        constituem consultoria financeira.
      </DisclaimerFooter>
    </>
  );
}
