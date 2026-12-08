"use client";

import { useState } from "react";

import PageHeader from "@/components/layout/PageHeader";
import Badge from "@/components/ui/Badge";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import { FormAlert } from "@/components/ui/forms";
import Icon from "@/components/ui/Icon";
import {
  Avatar,
  Chip,
  DisclaimerFooter,
  IconTile,
  ProgressBar,
  Toggle,
} from "@/components/ui/primitives";
import SourceTag from "@/components/ui/SourceTag";
import { formatCurrency, formatDate } from "@/lib/format";
import {
  GOAL_TYPES,
  PURPOSES,
  RISK_PROFILES,
  debtDetail,
  debtMeta,
  demoProfileHref,
  expenseMeta,
  goalStatus,
  incomeMeta,
  profileSummary,
} from "@/lib/profile";
import { routes } from "@/lib/routes";
import { currentUser } from "@/mocks/session";
import type { FixedExpense, Purpose } from "@/mocks/profile/types";

import ProfileItemRow from "./ProfileItemRow";
import { useProfile } from "./ProfileProvider";
import styles from "./profile.module.css";

const DISCLAIMER =
  "Dados demonstrativos para o protótipo acadêmico SML Challenge 2. Nomes, valores e e-mail são fictícios e consistentes com o Dashboard (novembro/2026).";

// Legenda das origens de dado (informado x detectado).
export function SourceLegend({ note }: { note: string }) {
  return (
    <p className={`t-small ${styles.legend}`}>
      <span className="t-small-strong">Origem dos dados:</span>
      <SourceTag source="manual" />
      <SourceTag source="detected" />
      <span className={styles.muted}>{note}</span>
    </p>
  );
}

function SummaryCard({
  label,
  icon,
  value,
  note,
  brand = false,
}: {
  label: string;
  icon: "trending-up" | "repeat" | "wallet";
  value: number;
  note: string;
  brand?: boolean;
}) {
  return (
    <article className={`${styles.summaryCard} ${brand ? styles.summaryCardBrand : ""}`}>
      <div className={styles.summaryHeader}>
        <h2 className={`t-body-md ${styles.summaryLabel}`}>{label}</h2>
        <IconTile icon={icon} tone={brand ? "onBrand" : "brand"} />
      </div>
      <p className="t-kpi">{formatCurrency(value)}</p>
      <p className={`t-small ${styles.summaryNote}`}>{note}</p>
    </article>
  );
}

function Total({ label, value }: { label: string; value: number }) {
  return (
    <p className={styles.total}>
      <span className={`t-small ${styles.secondary}`}>{label}</span>
      <span className="t-num-md">{formatCurrency(value)}/mês</span>
    </p>
  );
}

// Perfil Financeiro, visualização (Figma 76:209).
export default function ProfileView() {
  const { profile, setProfile, notice, setNotice } = useProfile();
  const [lastAction, setLastAction] = useState<{
    type: "confirmada" | "descartada";
    item: FixedExpense;
  } | null>(null);

  const summary = profileSummary(profile);
  const confirmedExpenses = profile.expenses.filter((item) => item.status === "confirmada");
  const suggestions = profile.expenses.filter((item) => item.status === "sugerida");
  const manualDebts = profile.debts.filter((item) => item.source === "manual");

  // Confirmar coloca a sugestão no perfil; descartar a remove. Ambos podem ser desfeitos.
  function resolveSuggestion(item: FixedExpense, type: "confirmada" | "descartada") {
    setProfile({
      ...profile,
      expenses:
        type === "confirmada"
          ? profile.expenses.map((expense) =>
              expense.id === item.id ? { ...expense, status: "confirmada" } : expense,
            )
          : profile.expenses.filter((expense) => expense.id !== item.id),
    });
    setLastAction({ type, item });
  }

  function undo() {
    if (!lastAction) return;
    const others = profile.expenses.filter((expense) => expense.id !== lastAction.item.id);
    setProfile({ ...profile, expenses: [...others, lastAction.item] });
    setLastAction(null);
  }

  return (
    <>
      <PageHeader
        title="Perfil financeiro"
        subtitle="Informações usadas para personalizar suas análises e recomendações."
        actions={
          <ButtonLink href={demoProfileHref(routes.perfilEditar)} variant="primary" icon="pencil">
            Editar perfil
          </ButtonLink>
        }
      />

      {notice && (
        <div className={styles.notice}>
          <FormAlert tone="success" title={notice} />
          <Button size="sm" variant="ghost" onClick={() => setNotice(null)}>
            Fechar
          </Button>
        </div>
      )}

      <SourceLegend note="Itens detectados nos extratos só entram no perfil depois que você confirma." />

      <div className={styles.summary}>
        <SummaryCard
          label="Renda mensal informada"
          icon="trending-up"
          value={summary.income}
          note={summary.breakdown}
        />
        <SummaryCard
          label="Compromissos fixos"
          icon="repeat"
          value={summary.commitments}
          note={summary.commitmentsNote}
        />
        <SummaryCard
          label="Renda após compromissos fixos"
          icon="wallet"
          value={summary.afterCommitments}
          note="Estimativa, antes dos gastos variáveis"
          brand
        />
      </div>

      <div className={styles.body}>
        <div className={styles.column}>
          <Card>
            <CardHeader title="Rendas" subtitle="Obrigatório · informe ao menos uma renda" />
            <div>
              {profile.incomes.map((income, index) => (
                <ProfileItemRow
                  key={income.id}
                  icon={index === 0 ? "trending-up" : "line-chart"}
                  title={income.description}
                  source={income.source}
                  meta={incomeMeta(income)}
                  detail={income.detail}
                  value={`${income.kind === "variavel" ? "≈ " : ""}${formatCurrency(income.amount)}`}
                />
              ))}
            </div>
            <Total label="Total informado" value={summary.income} />
          </Card>

          <Card>
            <CardHeader
              title="Despesas fixas e assinaturas"
              subtitle={`${formatCurrency(summary.fixed)}/mês confirmados`}
            />
            <div>
              {confirmedExpenses.map((expense) => (
                <ProfileItemRow
                  key={expense.id}
                  icon="repeat"
                  title={expense.name}
                  source={expense.source}
                  meta={expenseMeta(expense)}
                  detail={expense.detail}
                  value={formatCurrency(expense.amount)}
                />
              ))}
            </div>

            {suggestions.map((expense) => (
              <div key={expense.id} className={styles.suggestion}>
                <ProfileItemRow
                  icon="repeat"
                  title={expense.name}
                  source={expense.source}
                  meta={expenseMeta(expense)}
                  detail={expense.detail}
                  value={formatCurrency(expense.amount)}
                  bordered={false}
                />
                <div className={styles.suggestionActions}>
                  <Button size="sm" variant="secondary" onClick={() => resolveSuggestion(expense, "confirmada")}>
                    Confirmar
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => resolveSuggestion(expense, "descartada")}>
                    Descartar
                  </Button>
                </div>
              </div>
            ))}

            {lastAction && (
              <p className={`t-small ${styles.statusLine}`} role="status">
                <Icon name="check-circle" size={16} className={styles.statusIcon} />
                {lastAction.type === "confirmada"
                  ? `${lastAction.item.name} confirmada e incluída nos compromissos fixos.`
                  : `Sugestão “${lastAction.item.name}” descartada.`}
                <button type="button" className={styles.linkButton} onClick={undo}>
                  Desfazer
                </button>
              </p>
            )}

            <Total label="Total confirmado" value={summary.fixed} />
          </Card>

          <Card>
            <CardHeader
              title="Dívidas e parcelamentos"
              subtitle="Opcional · usado para estimar seus compromissos"
            />
            {profile.debts.length > 0 && (
              <div>
                {profile.debts.map((debt) => (
                  <ProfileItemRow
                    key={debt.id}
                    icon="credit-card"
                    title={debt.description}
                    source={debt.source}
                    meta={debtMeta(debt)}
                    detail={debtDetail(debt)}
                    value={formatCurrency(debt.installment)}
                  />
                ))}
              </div>
            )}
            {manualDebts.length === 0 && (
              <p className={`t-small ${styles.muted}`}>
                Nenhuma dívida informada manualmente. Empréstimos e financiamentos que não
                aparecem nos extratos podem ser adicionados em “Editar perfil”.
              </p>
            )}
          </Card>
        </div>

        <div className={`${styles.column} ${styles.side}`}>
          <Card>
            <CardHeader title="Dados pessoais" />
            <div className={styles.user}>
              <Avatar initials={currentUser.initials} />
              <div className={styles.userText}>
                <p className="t-body-md">{profile.personal.name}</p>
                <p className={`t-caption ${styles.muted}`}>{profile.personal.email}</p>
              </div>
            </div>
            <dl className={styles.facts}>
              <div>
                <dt className={styles.secondary}>Conta criada em</dt>
                <dd className="t-small-strong">{formatDate(profile.personal.createdAt)}</dd>
              </div>
              <div>
                <dt className={styles.secondary}>Uso</dt>
                <dd className="t-small-strong">{profile.personal.usage}</dd>
              </div>
            </dl>
          </Card>

          <Card>
            <CardHeader
              title="Objetivos financeiros"
              subtitle={
                profile.goals.length === 0
                  ? "Nenhum objetivo cadastrado"
                  : `${profile.goals.length} ${profile.goals.length === 1 ? "objetivo ativo" : "objetivos ativos"}`
              }
            />
            {profile.goals.map((goal) => {
              const status = goalStatus(goal);
              return (
                <div key={goal.id} className={styles.goal}>
                  <div className={styles.goalTop}>
                    <p className={`t-overline ${styles.brandText}`}>{GOAL_TYPES[goal.type].short}</p>
                    {goal.principal && <Badge tone="brand">Principal</Badge>}
                    {status.over && <Badge tone="warning">Acima do limite</Badge>}
                  </div>
                  <p className="t-small-strong">{goal.name}</p>
                  <p className={`t-small ${styles.secondary}`}>{status.value}</p>
                  {status.hasProgress && (
                    <ProgressBar
                      value={status.percent}
                      label={`${goal.name}: ${Math.round(status.percent)}%`}
                      color={status.over ? "var(--color-status-warning-solid)" : undefined}
                    />
                  )}
                  <p className={`t-caption ${styles.muted}`}>{status.note}</p>
                </div>
              );
            })}
          </Card>

          <Card>
            <CardHeader title="Preferências" />
            <div className={styles.prefGroup}>
              <p className={`t-label ${styles.secondary}`}>Finalidade de uso</p>
              <div className={styles.chips}>
                {(Object.keys(PURPOSES) as Purpose[]).map((purpose) => (
                  <Chip key={purpose} selected={profile.preferences.purposes.includes(purpose)}>
                    {PURPOSES[purpose]}
                  </Chip>
                ))}
              </div>
            </div>
            <div className={styles.prefGroup}>
              <p className={styles.prefRow}>
                <span className={`t-label ${styles.secondary}`}>Perfil de risco (opcional)</span>
                <span className="t-small-strong">
                  {profile.preferences.risk ? RISK_PROFILES[profile.preferences.risk] : "Não informado"}
                </span>
              </p>
              <p className={`t-caption ${styles.muted}`}>
                Usado só para sugerir a divisão entre reserva e investimentos. Não indicamos
                produtos nem instituições.
              </p>
            </div>
            <div className={styles.toggleRow}>
              <div>
                <p className="t-small-strong">Sugestões de alocação</p>
                <p className={`t-caption ${styles.muted}`}>
                  Mostrar quanto destinar à economia, reserva e investimentos.
                </p>
              </div>
              <Toggle checked={profile.preferences.allocationSuggestions} label="Sugestões de alocação" />
            </div>
            <div className={styles.toggleRow}>
              <div>
                <p className="t-small-strong">Aprender com minhas correções</p>
                <p className={`t-caption ${styles.muted}`}>
                  Correções de categoria valem para as próximas classificações, sem alterar o
                  passado.
                </p>
              </div>
              <Toggle checked={profile.preferences.learnFromCorrections} label="Aprender com minhas correções" />
            </div>
          </Card>

          <Card>
            <CardHeader title="Fontes de dados" subtitle={profile.dataSources.summary} />
            {profile.dataSources.items.map((item) => (
              <div
                key={item.id}
                className={`${styles.sourceItem} ${item.available ? "" : styles.sourceItemDisabled}`}
              >
                <IconTile icon={item.icon} tone="subtle" />
                <div className={styles.userText}>
                  <p className="t-small-strong">{item.name}</p>
                  <p className={`t-caption ${styles.muted}`}>{item.description}</p>
                </div>
              </div>
            ))}
            <p className={`t-caption ${styles.privacy}`}>
              <Icon name="shield-check" size={16} />
              Seus dados são usados apenas para gerar as suas análises e recomendações.
            </p>
          </Card>
        </div>
      </div>

      <DisclaimerFooter>{DISCLAIMER}</DisclaimerFooter>
    </>
  );
}
