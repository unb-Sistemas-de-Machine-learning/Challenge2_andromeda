"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, type FormEvent } from "react";

import PageHeader from "@/components/layout/PageHeader";
import Badge from "@/components/ui/Badge";
import Button, { IconButton } from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import { SelectField, TextField } from "@/components/ui/forms";
import Icon from "@/components/ui/Icon";
import { Chip, SegmentedControl, Toggle } from "@/components/ui/primitives";
import SourceTag from "@/components/ui/SourceTag";
import { monthLabel } from "@/lib/dashboard";
import { formatCurrency, parseCurrencyInput } from "@/lib/format";
import {
  DAY_OPTIONS,
  DEADLINE_OPTIONS,
  DEBT_TYPES,
  EXPENSE_TYPES,
  GOAL_TYPES,
  PURPOSES,
  RISK_PROFILES,
  applyDraft,
  changedSections,
  debtMeta,
  demoProfileHref,
  expenseMeta,
  joinLabels,
  moneyToInput,
  toDraft,
  validateDraft,
  type DebtDraft,
  type ExpenseDraft,
  type GoalDraft,
  type IncomeDraft,
  type ProfileDraft,
} from "@/lib/profile";
import { routes } from "@/lib/routes";
import type { Purpose, RiskProfile } from "@/mocks/profile/types";

import ProfileItemRow from "./ProfileItemRow";
import { useProfile } from "./ProfileProvider";
import { SourceLegend } from "./ProfileView";
import styles from "./profile.module.css";

type ListKey = "incomes" | "expenses" | "debts" | "goals";

const options = <T extends string>(labels: Record<T, string>) =>
  (Object.keys(labels) as T[]).map((value) => ({ value, label: labels[value] }));

const dayOptions = (format: (day: string) => string, empty: string) => [
  { value: "", label: empty },
  ...DAY_OPTIONS.map((day) => ({ value: String(day), label: format(String(day).padStart(2, "0")) })),
];

const RECEIPT_OPTIONS = dayOptions((day) => `Mensal · dia ${day}`, "Sem data fixa");
const DUE_OPTIONS = dayOptions((day) => `Dia ${day}`, "Sem data");
const DEADLINE_SELECT = [
  { value: "", label: "Sem prazo" },
  ...DEADLINE_OPTIONS.map((month) => ({ value: month, label: monthLabel(month) })),
];
const GOAL_TYPE_OPTIONS = [
  { value: "", label: "Selecione" },
  ...(Object.keys(GOAL_TYPES) as (keyof typeof GOAL_TYPES)[]).map((value) => ({
    value,
    label: GOAL_TYPES[value].long,
  })),
];
const RISK_OPTIONS = [{ value: "", label: "Não informar" }, ...options(RISK_PROFILES)];

let nextId = 0;
const newId = (prefix: string) => `${prefix}-novo-${++nextId}`;

// Perfil Financeiro, edição (Figma 78:580). O rascunho fica no estado local e só
// substitui o perfil ao salvar; itens detectados não são editados aqui.
export default function ProfileEditForm() {
  const router = useRouter();
  const { profile, setProfile, setNotice } = useProfile();
  const saved = useMemo(() => toDraft(profile), [profile]);
  const [draft, setDraft] = useState<ProfileDraft>(saved);
  const [touched, setTouched] = useState<Set<string>>(new Set());
  const [submitCount, setSubmitCount] = useState(0);

  const errors = validateDraft(draft);
  const visibleErrors = Object.keys(errors).filter(
    (key) => submitCount > 0 || touched.has(key) || key === "incomes",
  );
  const errorFor = (key: string) => (visibleErrors.includes(key) ? errors[key] : undefined);
  const sections = changedSections(saved, draft);
  const dirty = sections.length > 0;

  // Depois de tentar salvar com erros, leva o foco ao primeiro campo inválido.
  useEffect(() => {
    if (submitCount === 0) return;
    document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [submitCount]);

  const touch = (key: string) =>
    setTouched((current) => (current.has(key) ? current : new Set(current).add(key)));

  function updateList<K extends ListKey>(
    key: K,
    id: string,
    patch: Partial<ProfileDraft[K][number]>,
  ) {
    setDraft((current) => ({
      ...current,
      [key]: (current[key] as { id: string }[]).map((item) =>
        item.id === id ? { ...item, ...patch } : item,
      ),
    }));
  }

  function removeFromList(key: ListKey, id: string) {
    setDraft((current) => ({
      ...current,
      [key]: (current[key] as { id: string }[]).filter((item) => item.id !== id),
    }));
  }

  function addToList<K extends ListKey>(key: K, item: ProfileDraft[K][number]) {
    setDraft((current) => ({ ...current, [key]: [...current[key], item] }));
  }

  // Campo monetário: ao sair, normaliza para "R$ 1.234,56" quando o número é legível.
  function moneyProps(key: string, value: string, onValue: (value: string) => void) {
    return {
      value,
      inputMode: "decimal" as const,
      placeholder: "R$ 0,00",
      error: errorFor(key),
      onChange: (event: { target: { value: string } }) => onValue(event.target.value),
      onBlur: () => {
        touch(key);
        const parsed = parseCurrencyInput(value);
        if (!Number.isNaN(parsed)) onValue(moneyToInput(parsed));
      },
    };
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitCount((count) => count + 1);
    if (Object.keys(errors).length > 0) return;
    setProfile(applyDraft(profile, draft));
    setNotice("Perfil atualizado. As próximas análises e recomendações usarão as novas informações.");
    router.push(demoProfileHref(routes.perfil));
  }

  function handleCancel() {
    if (dirty && !window.confirm("Descartar as alterações não salvas?")) return;
    router.push(demoProfileHref(routes.perfil));
  }

  const errorCount = visibleErrors.length;
  const bannerParts = [
    dirty ? `Alterações não salvas em ${joinLabels(sections)}.` : "",
    errorCount > 0
      ? `${errorCount} ${errorCount === 1 ? "campo precisa" : "campos precisam"} de correção antes de salvar.`
      : "",
  ].filter(Boolean);

  const actions = (
    <>
      <Button variant="secondary" onClick={handleCancel}>
        Cancelar
      </Button>
      <Button type="submit" variant="primary" icon="check">
        Salvar alterações
      </Button>
    </>
  );

    const confirmedDetected = draft.detectedExpenses.filter((item) => item.status === "confirmada");
  const suggestedDetected = draft.detectedExpenses.filter((item) => item.status === "sugerida");

  return (
    <form className={styles.editForm} onSubmit={handleSubmit} noValidate>
      <PageHeader
        title="Editar perfil financeiro"
        subtitle="Atualize as informações usadas nas análises. Campos com * são obrigatórios."
        actions={actions}
      />

      {bannerParts.length > 0 && (
        <p className={`t-small ${styles.unsaved}`} role="status">
          <Icon name="alert-triangle" size={16} className={styles.unsavedIcon} />
          {bannerParts.join(" ")}
        </p>
      )}

      <SourceLegend note="Itens detectados não são editados aqui: confirme, descarte ou remova do perfil." />

      <div className={styles.body}>
        <div className={styles.column}>
          {/* Rendas */}
          <Card>
            <CardHeader
              title="Rendas *"
              subtitle="Informe ao menos uma renda. Valores aproximados são suficientes."
            />
            {errors.incomes && (
              <p className={`t-small ${styles.listError}`} role="alert">
                {errors.incomes}
              </p>
            )}
            {draft.incomes.map((income: IncomeDraft) => {
              const base = `incomes.${income.id}`;
              return (
                <div key={income.id} className={styles.editItem}>
                  <div className={styles.editItemTop}>
                    <SourceTag source="manual" />
                    {income.isNew && <Badge tone="neutral">Novo</Badge>}
                    <IconButton
                      icon="trash"
                      label={`Remover renda ${income.description || "sem descrição"}`}
                      className={styles.pushRight}
                      onClick={() => removeFromList("incomes", income.id)}
                    />
                  </div>
                  <div className={`${styles.fieldsRow} ${styles.incomeFields}`}>
                    <TextField
                      id={`${base}.description`}
                      label="Descrição"
                      value={income.description}
                      placeholder="Ex.: Salário"
                      onChange={(event) =>
                        updateList("incomes", income.id, { description: event.target.value })
                      }
                    />
                    <div className={styles.segmentField}>
                      <span className={`t-label ${styles.secondary}`} id={`${base}.kind-label`}>
                        Tipo *
                      </span>
                      <SegmentedControl
                        label="Tipo de renda"
                        size="sm"
                        value={income.kind}
                        onChange={(kind) => updateList("incomes", income.id, { kind })}
                        options={[
                          { value: "fixa", label: "Fixa" },
                          { value: "variavel", label: "Variável" },
                        ]}
                      />
                    </div>
                    <TextField
                      id={`${base}.amount`}
                      label="Valor aproximado *"
                      helper={income.amountHint}
                      {...moneyProps(`${base}.amount`, income.amount, (amount) =>
                        updateList("incomes", income.id, { amount }),
                      )}
                    />
                    <SelectField
                      id={`${base}.day`}
                      label="Recebimento"
                      options={RECEIPT_OPTIONS}
                      value={income.day}
                      onChange={(event) =>
                        updateList("incomes", income.id, { day: event.target.value })
                      }
                    />
                  </div>
                  {income.detail && !income.amountHint && (
                    <p className={`t-caption ${styles.detail}`}>
                      <Icon name="sparkles" size={12} />
                      <span>{income.detail}</span>
                    </p>
                  )}
                </div>
              );
            })}
            <Button
              size="sm"
              variant="ghost"
              icon="plus"
              className={styles.addButton}
              onClick={() =>
                addToList("incomes", {
                  id: newId("inc"),
                  description: "",
                  kind: "fixa",
                  amount: "",
                  day: "",
                  isNew: true,
                })
              }
            >
              Adicionar renda
            </Button>
          </Card>

          {/* Despesas fixas */}
          <Card>
            <CardHeader
              title="Despesas fixas e assinaturas"
              subtitle="Aluguel, parcelas e assinaturas que você paga todo mês."
            />
            <p className={`t-overline ${styles.muted}`}>Informadas por você</p>
            {draft.expenses.map((expense: ExpenseDraft) => {
              const base = `expenses.${expense.id}`;
              return (
                <div key={expense.id} className={`${styles.fieldsRow} ${styles.expenseFields}`}>
                  <TextField
                    id={`${base}.name`}
                    label="Nome"
                    value={expense.name}
                    placeholder="Ex.: Aluguel"
                    onChange={(event) =>
                      updateList("expenses", expense.id, { name: event.target.value })
                    }
                  />
                  <SelectField
                    id={`${base}.type`}
                    label="Tipo"
                    options={options(EXPENSE_TYPES)}
                    value={expense.type}
                    onChange={(event) =>
                      updateList("expenses", expense.id, {
                        type: event.target.value as ExpenseDraft["type"],
                      })
                    }
                  />
                  <TextField
                    id={`${base}.amount`}
                    label="Valor *"
                    {...moneyProps(`${base}.amount`, expense.amount, (amount) =>
                      updateList("expenses", expense.id, { amount }),
                    )}
                  />
                  <SelectField
                    id={`${base}.dueDay`}
                    label="Vencimento"
                    options={DUE_OPTIONS}
                    value={expense.dueDay}
                    onChange={(event) =>
                      updateList("expenses", expense.id, { dueDay: event.target.value })
                    }
                  />
                  <IconButton
                    icon="trash"
                    label={`Remover despesa ${expense.name || "sem nome"}`}
                    className={styles.rowRemove}
                    onClick={() => removeFromList("expenses", expense.id)}
                  />
                </div>
              );
            })}
            <Button
              size="sm"
              variant="ghost"
              icon="plus"
              className={styles.addButton}
              onClick={() =>
                addToList("expenses", {
                  id: newId("exp"),
                  name: "",
                  type: "assinatura",
                  amount: "",
                  dueDay: "",
                  isNew: true,
                })
              }
            >
              Adicionar despesa fixa
            </Button>

            {draft.detectedExpenses.length > 0 && (
              <>
                <p className={`t-overline ${styles.muted}`}>Detectadas nos extratos</p>
                {confirmedDetected.map((expense) => (
                  <div key={expense.id}>
                    <ProfileItemRow
                      icon="repeat"
                      title={expense.name}
                      source="detected"
                      meta={expenseMeta(expense)}
                      detail={expense.detail}
                      value={formatCurrency(expense.amount)}
                    />
                    <div className={styles.suggestionActions}>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() =>
                          setDraft((current) => ({
                            ...current,
                            detectedExpenses: current.detectedExpenses.filter(
                              (item) => item.id !== expense.id,
                            ),
                          }))
                        }
                      >
                        Remover do perfil
                      </Button>
                    </div>
                  </div>
                ))}
                {suggestedDetected.map((expense) => (
                  <div key={expense.id} className={styles.suggestion}>
                    <ProfileItemRow
                      icon="repeat"
                      title={expense.name}
                      source="detected"
                      meta={expenseMeta(expense)}
                      detail={expense.detail}
                      value={formatCurrency(expense.amount)}
                      bordered={false}
                    />
                    <div className={styles.suggestionActions}>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          setDraft((current) => ({
                            ...current,
                            detectedExpenses: current.detectedExpenses.map((item) =>
                              item.id === expense.id ? { ...item, status: "confirmada" } : item,
                            ),
                          }))
                        }
                      >
                        Confirmar
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() =>
                          setDraft((current) => ({
                            ...current,
                            detectedExpenses: current.detectedExpenses.filter(
                              (item) => item.id !== expense.id,
                            ),
                          }))
                        }
                      >
                        Descartar
                      </Button>
                    </div>
                  </div>
                ))}
              </>
            )}
          </Card>

          {/* Dívidas */}
          <Card>
            <CardHeader
              title="Dívidas e parcelamentos"
              subtitle="Opcional. Inclua empréstimos e financiamentos que não aparecem nos extratos."
            />
            {draft.detectedDebts.map((debt) => (
              <ProfileItemRow
                key={debt.id}
                icon="credit-card"
                title={debt.description}
                source="detected"
                meta={debtMeta(debt)}
                detail="Atualizado automaticamente a cada importação."
                value={formatCurrency(debt.installment)}
              />
            ))}
            {draft.debts.map((debt: DebtDraft) => {
              const base = `debts.${debt.id}`;
              return (
                <div key={debt.id} className={styles.editItem}>
                  <div className={styles.editItemTop}>
                    <SourceTag source="manual" />
                    {debt.isNew && <Badge tone="neutral">Novo</Badge>}
                    <IconButton
                      icon="trash"
                      label={`Remover dívida ${debt.description || "sem descrição"}`}
                      className={styles.pushRight}
                      onClick={() => removeFromList("debts", debt.id)}
                    />
                  </div>
                  <div className={`${styles.fieldsRow} ${styles.debtFields}`}>
                    <TextField
                      id={`${base}.description`}
                      label="Descrição"
                      value={debt.description}
                      placeholder="Ex.: Empréstimo pessoal"
                      onChange={(event) =>
                        updateList("debts", debt.id, { description: event.target.value })
                      }
                    />
                    <SelectField
                      id={`${base}.type`}
                      label="Tipo"
                      options={options(DEBT_TYPES)}
                      value={debt.type}
                      onChange={(event) =>
                        updateList("debts", debt.id, {
                          type: event.target.value as DebtDraft["type"],
                        })
                      }
                    />
                    <TextField
                      id={`${base}.installment`}
                      label="Valor da parcela *"
                      {...moneyProps(`${base}.installment`, debt.installment, (installment) =>
                        updateList("debts", debt.id, { installment }),
                      )}
                    />
                    <TextField
                      id={`${base}.remaining`}
                      label="Parcelas restantes"
                      inputMode="numeric"
                      value={debt.remaining}
                      error={errorFor(`${base}.remaining`)}
                      onChange={(event) =>
                        updateList("debts", debt.id, { remaining: event.target.value })
                      }
                      onBlur={() => touch(`${base}.remaining`)}
                    />
                  </div>
                </div>
              );
            })}
            <Button
              size="sm"
              variant="ghost"
              icon="plus"
              className={styles.addButton}
              onClick={() =>
                addToList("debts", {
                  id: newId("debt"),
                  description: "",
                  type: "emprestimo",
                  installment: "",
                  remaining: "",
                  isNew: true,
                })
              }
            >
              Adicionar dívida
            </Button>
          </Card>
        </div>

        <div className={`${styles.column} ${styles.side}`}>
          {/* Dados pessoais */}
          <Card>
            <CardHeader title="Dados pessoais" />
            <TextField
              id="personal.name"
              label="Nome *"
              value={draft.personal.name}
              autoComplete="name"
              error={errorFor("personal.name")}
              onChange={(event) =>
                setDraft((current) => ({ ...current, personal: { name: event.target.value } }))
              }
              onBlur={() => touch("personal.name")}
            />
            <TextField
              id="personal.email"
              label="E-mail de acesso"
              value={profile.personal.email}
              helper="O e-mail de acesso não pode ser alterado nesta tela."
              disabled
            />
            <TextField id="personal.usage" label="Uso" value={profile.personal.usage} disabled />
          </Card>

          {/* Objetivos */}
          <Card>
            <CardHeader title="Objetivos financeiros" />
            {draft.goals.map((goal: GoalDraft) => {
              const base = `goals.${goal.id}`;
              return (
                <div key={goal.id} className={styles.editItem}>
                  <div className={styles.editItemTop}>
                    <SourceTag source="manual" />
                    {goal.isNew && <Badge tone="neutral">Novo</Badge>}
                    <IconButton
                      icon="trash"
                      label={`Remover objetivo ${goal.name || "sem nome"}`}
                      className={styles.pushRight}
                      onClick={() => removeFromList("goals", goal.id)}
                    />
                  </div>
                  <SelectField
                    id={`${base}.type`}
                    label="Tipo *"
                    options={GOAL_TYPE_OPTIONS}
                    value={goal.type}
                    error={errorFor(`${base}.type`)}
                    onChange={(event) =>
                      updateList("goals", goal.id, {
                        type: event.target.value as GoalDraft["type"],
                      })
                    }
                    onBlur={() => touch(`${base}.type`)}
                  />
                  <TextField
                    id={`${base}.name`}
                    label="Nome do objetivo"
                    value={goal.name}
                    placeholder="Ex.: Viagem de férias"
                    onChange={(event) => updateList("goals", goal.id, { name: event.target.value })}
                  />
                  <div className={styles.pairFields}>
                    <TextField
                      id={`${base}.target`}
                      label="Valor *"
                      {...moneyProps(`${base}.target`, goal.target, (target) =>
                        updateList("goals", goal.id, { target }),
                      )}
                    />
                    <SelectField
                      id={`${base}.deadline`}
                      label="Prazo"
                      options={DEADLINE_SELECT}
                      value={goal.deadline}
                      onChange={(event) =>
                        updateList("goals", goal.id, { deadline: event.target.value })
                      }
                    />
                  </div>
                  <div className={styles.toggleLine}>
                    <span className="t-small-strong">Objetivo principal</span>
                    <Toggle
                      checked={goal.principal}
                      label={`Definir ${goal.name || "objetivo"} como principal`}
                      onChange={(principal) =>
                        // Só um objetivo pode ser o principal.
                        setDraft((current) => ({
                          ...current,
                          goals: current.goals.map((item) => ({
                            ...item,
                            principal: item.id === goal.id ? principal : principal ? false : item.principal,
                          })),
                        }))
                      }
                    />
                  </div>
                </div>
              );
            })}
            <Button
              size="sm"
              variant="ghost"
              icon="plus"
              className={styles.addButton}
              onClick={() =>
                addToList("goals", {
                  id: newId("goal"),
                  type: "",
                  name: "",
                  target: "",
                  deadline: "",
                  principal: draft.goals.length === 0,
                  isNew: true,
                })
              }
            >
              Adicionar objetivo
            </Button>
          </Card>

          {/* Preferências */}
          <Card>
            <CardHeader title="Preferências" />
            <div className={styles.prefGroup}>
              <p className={`t-label ${styles.secondary}`} id="finalidade-label">
                Finalidade de uso
              </p>
              <div className={styles.chips} role="group" aria-labelledby="finalidade-label">
                {(Object.keys(PURPOSES) as Purpose[]).map((purpose) => {
                  const selected = draft.preferences.purposes.includes(purpose);
                  return (
                    <Chip
                      key={purpose}
                      selected={selected}
                      onClick={() =>
                        setDraft((current) => ({
                          ...current,
                          preferences: {
                            ...current.preferences,
                            purposes: selected
                              ? current.preferences.purposes.filter((item) => item !== purpose)
                              : [...current.preferences.purposes, purpose],
                          },
                        }))
                      }
                    >
                      {PURPOSES[purpose]}
                    </Chip>
                  );
                })}
              </div>
            </div>
            <SelectField
              id="preferences.risk"
              label="Perfil de risco (opcional)"
              options={RISK_OPTIONS}
              helper="Usado só para sugerir a divisão entre reserva e investimentos."
              value={draft.preferences.risk ?? ""}
              onChange={(event) =>
                setDraft((current) => ({
                  ...current,
                  preferences: {
                    ...current.preferences,
                    risk: (event.target.value || null) as RiskProfile | null,
                  },
                }))
              }
            />
            <div className={styles.toggleLine}>
              <span className="t-small-strong">Sugestões de alocação</span>
              <Toggle
                checked={draft.preferences.allocationSuggestions}
                label="Sugestões de alocação"
                onChange={(allocationSuggestions) =>
                  setDraft((current) => ({
                    ...current,
                    preferences: { ...current.preferences, allocationSuggestions },
                  }))
                }
              />
            </div>
            <div className={styles.toggleLine}>
              <span className="t-small-strong">Aprender com minhas correções</span>
              <Toggle
                checked={draft.preferences.learnFromCorrections}
                label="Aprender com minhas correções"
                onChange={(learnFromCorrections) =>
                  setDraft((current) => ({
                    ...current,
                    preferences: { ...current.preferences, learnFromCorrections },
                  }))
                }
              />
            </div>
          </Card>
        </div>
      </div>

      <div className={styles.actionBar}>
        <Icon name="info" size={16} className={styles.actionBarIcon} />
        <p className={`t-small ${styles.secondary}`}>
          As alterações atualizam as próximas análises e recomendações. Transações já
          importadas não são alteradas.
        </p>
        <div className={styles.actionBarButtons}>{actions}</div>
      </div>
    </form>
  );
}
