"use client";

import { FormEvent, ReactNode, useCallback, useEffect, useState } from "react";
import { useSession } from "@/components/auth/SessionProvider";
import { isUnauthorizedError } from "@/lib/auth";

import Badge, { type BadgeTone } from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import StatePanel from "@/components/ui/StatePanel";
import Toast from "@/components/ui/Toast";
import ui from "@/components/ui/ui.module.css";
import {
  CurrentProfile,
  getCurrentProfile,
  getProfileQuestionnaire,
  listProfileAssessments,
  ProfileAssessment,
  submitProfileAssessment,
} from "@/lib/api";

import styles from "./ProfileQuestionnaire.module.css";

type Answer = number | null | undefined;

interface ProfileQuestionnaireProps {
  userId: string;
  // Título da página; fica à esquerda, ao lado dos cards de perfil e histórico.
  header?: ReactNode;
  embedded?: boolean;
  onSaved?: (assessment: ProfileAssessment) => void;
  onDirtyChange?: (dirty: boolean) => void;
  onBusyChange?: (busy: boolean) => void;
}

function resultTitle(status: string) {
  if (status === "insuficiente") return "Respostas insuficientes";
  if (status === "misto") return "Perfil misto";
  return "Seu perfil predominante";
}

function statusBadge(status: string): { label: string; tone: BadgeTone } {
  if (status === "insuficiente")
    return { label: "Insuficiente", tone: "warning" };
  if (status === "misto") return { label: "Misto", tone: "info" };
  return { label: status, tone: "success" };
}

function formatDate(value: string) {
  return new Date(value).toLocaleString("pt-BR", {
    dateStyle: "short",
    timeStyle: "short",
  });
}

function formatPercent(value: number) {
  return `${value.toFixed(1).replace(".", ",")}%`;
}

export default function ProfileQuestionnaire({
  userId,
  header,
  embedded = false,
  onSaved,
  onDirtyChange,
  onBusyChange,
}: ProfileQuestionnaireProps) {
  const { expire } = useSession();
  const [questionnaire, setQuestionnaire] = useState<Awaited<
    ReturnType<typeof getProfileQuestionnaire>
  > | null>(null);
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [profile, setProfile] = useState<CurrentProfile | null>(null);
  const [history, setHistory] = useState<ProfileAssessment[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [attempted, setAttempted] = useState(false);
  const [retry, setRetry] = useState(0);

  const closeToast = useCallback(() => setMessage(""), []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");

    async function loadProfile() {
      try {
        const [questions, currentProfile, assessments] = await Promise.all([
          getProfileQuestionnaire(),
          embedded ? Promise.resolve(null) : getCurrentProfile(),
          listProfileAssessments().catch((error: unknown) => {
            if (isUnauthorizedError(error)) throw error;
            return [];
          }),
        ]);
        if (cancelled) return;

        setQuestionnaire(questions);
        setProfile(currentProfile);
        setHistory(assessments);
        const previous = assessments[0];
        setAnswers(
          previous?.questionnaire_version === questions.versao &&
            previous.answers.length === questions.perguntas.length
            ? previous.answers
            : Array<Answer>(questions.perguntas.length).fill(undefined),
        );
      } catch (loadError) {
        if (!cancelled) {
          if (isUnauthorizedError(loadError)) {
            void expire();
            return;
          }
          setError(
            loadError instanceof Error
              ? loadError.message
              : "Não foi possível carregar o perfil.",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadProfile();
    return () => {
      cancelled = true;
    };
  }, [userId, embedded, retry, expire]);

  function answerQuestion(questionIndex: number, value: string) {
    onDirtyChange?.(true);
    const parsed = Number(value);
    setAnswers((current) =>
      current.map((answer, index) =>
        index === questionIndex ? (parsed === 0 ? null : parsed) : answer,
      ),
    );
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!questionnaire || busy) return;

    if (
      answers.length !== questionnaire.perguntas.length ||
      answers.includes(undefined)
    ) {
      setAttempted(true);
      setError(
        "Selecione uma alternativa ou marque uma pergunta como não respondida.",
      );

      const firstMissing = questionnaire.perguntas.find(
        (_, index) => answers[index] === undefined,
      );
      if (firstMissing) {
        const field = document.getElementById(`pergunta-${firstMissing.id}`);
        field?.scrollIntoView({ behavior: "smooth", block: "center" });
        field
          ?.querySelector<HTMLInputElement>("input")
          ?.focus({ preventScroll: true });
      }
      return;
    }

    setBusy(true);
    onBusyChange?.(true);
    setError("");
    setMessage("");
    try {
      const assessment = await submitProfileAssessment(
        answers.map((answer) => answer ?? null),
      );
      const updatedProfile: CurrentProfile = {
        user_id: userId,
        data: assessment.result,
        updated_at: assessment.completed_at,
      };
      setProfile(updatedProfile);
      setHistory((current) => [
        assessment,
        ...current.filter(
          (item) => item.assessment_id !== assessment.assessment_id,
        ),
      ]);
      setAttempted(false);
      setMessage("Seu perfil foi atualizado.");
      onDirtyChange?.(false);
      onSaved?.(assessment);
    } catch (submitError) {
      if (isUnauthorizedError(submitError)) {
        void expire();
        return;
      }
      setError(
        submitError instanceof Error
          ? submitError.message
          : "Não foi possível salvar suas respostas.",
      );
    } finally {
      setBusy(false);
      onBusyChange?.(false);
    }
  }

  if (loading) {
    return (
      <div className={styles.page} aria-busy="true">
        <div className={styles.top}>
          <div className={styles.headerArea}>{header}</div>
          <div className={styles.summary}>
            <span
              className={ui.skeleton}
              style={{ width: "100%", height: 260, borderRadius: 14 }}
            />
            <span
              className={ui.skeleton}
              style={{ width: "100%", height: 260, borderRadius: 14 }}
            />
          </div>
        </div>
        <Card>
          <span className={ui.skeleton} style={{ width: "35%", height: 18 }} />
          <div
            className={styles.skeletonStack}
            role="status"
            aria-label="Carregando questionário"
          >
            {[0, 1, 2].map((n) => (
              <div key={n} className={styles.skeletonBlock}>
                <span
                  className={ui.skeleton}
                  style={{ width: "70%", height: 16 }}
                />
                <span
                  className={ui.skeleton}
                  style={{ width: "100%", height: 40 }}
                />
                <span
                  className={ui.skeleton}
                  style={{ width: "100%", height: 40 }}
                />
              </div>
            ))}
          </div>
        </Card>
      </div>
    );
  }

  if (!questionnaire) {
    return (
      <div className={styles.page}>
        {header}
        <Card>
          <StatePanel
            icon="alert-triangle"
            tone="danger"
            title="Não foi possível carregar o questionário"
            role="alert"
            actions={
              <Button
                variant="primary"
                onClick={() => setRetry((value) => value + 1)}
              >
                Tentar novamente
              </Button>
            }
          >
            {error || "Não foi possível carregar o questionário."}
          </StatePanel>
        </Card>
      </div>
    );
  }

  const total = questionnaire.perguntas.length;
  const answeredCount = answers.filter((answer) => answer !== undefined).length;
  const progress = total ? (answeredCount / total) * 100 : 0;

  return (
    <>
      <div className={styles.page}>
        {!embedded && (
          <div className={styles.top}>
            <div className={styles.headerArea}>{header}</div>

            <div className={styles.summary}>
              {/* Perfil atual */}
              <Card className={styles.resultCard} labelledBy="result-title">
                {profile ? (
                  <>
                    <div className={styles.resultMain} aria-live="polite">
                      <p
                        id="result-title"
                        className={`t-caption ${styles.resultLabel}`}
                      >
                        {resultTitle(profile.data.status)}
                      </p>
                      {profile.data.principal && (
                        <p className={`t-num-lg ${styles.resultName}`}>
                          <span className={styles.cap}>
                            {profile.data.principal}
                          </span>
                          {profile.data.secundario && (
                            <>
                              {" e "}
                              <span className={styles.cap}>
                                {profile.data.secundario}
                              </span>
                            </>
                          )}
                        </p>
                      )}
                      <p className={`t-caption ${styles.resultLabel}`}>
                        {profile.data.respostas_validas}/{total} respostas
                        válidas
                      </p>
                    </div>

                    <ul className={styles.percentages}>
                      {Object.entries(profile.data.percentuais)
                        .sort(([, first], [, second]) => second - first)
                        .map(([name, percentage]) => (
                          <li key={name} className={styles.percentage}>
                            <div className={`t-small ${styles.percentageHead}`}>
                              <span className={styles.percentageName}>
                                {name}
                              </span>
                              <span
                                className={`t-small-strong ${styles.percentageValue}`}
                              >
                                {formatPercent(percentage)}
                              </span>
                            </div>
                            <div className={styles.bar} aria-hidden="true">
                              <div
                                className={styles.barFill}
                                style={{
                                  width: `${Math.min(100, Math.max(0, percentage))}%`,
                                }}
                              />
                            </div>
                          </li>
                        ))}
                    </ul>
                  </>
                ) : (
                  <div className={styles.resultMain}>
                    <p
                      id="result-title"
                      className={`t-small-strong ${styles.resultName}`}
                    >
                      Você ainda não tem um perfil
                    </p>
                    <p className={`t-small ${styles.resultLabel}`}>
                      Responda ao questionário e salve para ver seu resultado
                      aqui.
                    </p>
                  </div>
                )}
              </Card>

              {/* Histórico, com rolagem vertical */}
              <Card labelledBy="history-title">
                <CardHeader
                  id="history-title"
                  title="Histórico de avaliações"
                  aside={
                    history.length > 0 ? (
                      <Badge tone="neutral">{history.length}</Badge>
                    ) : undefined
                  }
                />
                {history.length > 0 ? (
                  <div className={styles.historyBody}>
                    <ul
                      className={styles.historyList}
                      tabIndex={0}
                      aria-label="Lista de avaliações"
                    >
                      {history.map((assessment) => {
                        const badge = statusBadge(assessment.result.status);
                        return (
                          <li
                            key={assessment.assessment_id}
                            className={styles.historyItem}
                          >
                            <span className={styles.historyText}>
                              <span
                                className={`t-small-strong ${styles.historyDate}`}
                              >
                                {formatDate(assessment.completed_at)}
                              </span>
                              {assessment.result.principal && (
                                <span
                                  className={`t-caption ${styles.historyPrincipal}`}
                                >
                                  {assessment.result.principal}
                                </span>
                              )}
                            </span>
                            <Badge tone={badge.tone}>{badge.label}</Badge>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ) : (
                  <p className={`t-small ${styles.emptyText}`}>
                    Nenhuma avaliação salva ainda.
                  </p>
                )}
              </Card>
            </div>
          </div>
        )}
        {/* Questionário */}
        <Card labelledBy="questionnaire-title">
          <CardHeader
            id="questionnaire-title"
            title="Suas respostas"
            subtitle="Responda sobre seus hábitos. Você pode refazer quando quiser."
            aside={
              <Badge tone={answeredCount === total ? "success" : "neutral"}>
                {answeredCount}/{total}
              </Badge>
            }
          />

          <div className={ui.disclaimer}>
            <Icon name="info" size={16} />
            <p className="t-small">
              O resultado descreve tendências, não é uma avaliação definitiva da
              sua situação financeira.
            </p>
          </div>

          {error && (
            <div
              className={`${styles.banner} ${styles["banner-danger"]}`}
              role="alert"
            >
              <Icon name="alert-triangle" size={20} />
              <p className={`t-small ${styles.bannerText}`}>{error}</p>
            </div>
          )}

          <form className={styles.questions} onSubmit={submit} noValidate>
            {questionnaire.perguntas.map((question, questionIndex) => {
              const missing = attempted && answers[questionIndex] === undefined;
              const name = `question-${question.id}`;

              return (
                <fieldset
                  key={question.id}
                  id={`pergunta-${question.id}`}
                  className={`${styles.question} ${missing ? styles.questionMissing : ""}`}
                >
                  <legend className="sr-only">{question.pergunta}</legend>

                  <div className={styles.questionHead} aria-hidden="true">
                    <span className={`t-label ${styles.questionNumber}`}>
                      {questionIndex + 1}
                    </span>
                    <p className={`t-body-md ${styles.questionTitle}`}>
                      {question.pergunta.replace(/^\d+\.\s*/, "")}
                    </p>
                  </div>

                  <div className={styles.options}>
                    {question.opcoes.map((option, optionIndex) => {
                      const value = optionIndex + 1;
                      const selected = answers[questionIndex] === value;

                      return (
                        <label
                          key={value}
                          className={`t-small ${styles.option} ${selected ? styles.optionSelected : ""}`}
                          aria-disabled={busy}
                        >
                          <input
                            type="radio"
                            className="sr-only"
                            name={name}
                            value={value}
                            checked={selected}
                            disabled={busy}
                            onChange={(event) =>
                              answerQuestion(questionIndex, event.target.value)
                            }
                          />
                          <span className={styles.radio} aria-hidden="true" />
                          <span>{option}</span>
                        </label>
                      );
                    })}

                    <label
                      className={`t-small ${styles.option} ${styles.optionSkip} ${answers[questionIndex] === null ? styles.optionSelected : ""}`}
                      aria-disabled={busy}
                    >
                      <input
                        type="radio"
                        className="sr-only"
                        name={name}
                        value="0"
                        checked={answers[questionIndex] === null}
                        disabled={busy}
                        onChange={(event) =>
                          answerQuestion(questionIndex, event.target.value)
                        }
                      />
                      <span className={styles.radio} aria-hidden="true" />
                      <span>Não sei / prefiro não responder</span>
                    </label>
                  </div>
                </fieldset>
              );
            })}

            <div className={styles.footer}>
              <div className={styles.footerProgress}>
                <p className={`t-small ${styles.progressText}`}>
                  <span>
                    {answeredCount} de {total} perguntas
                  </span>
                </p>
                <div className={styles.bar} aria-hidden="true">
                  <div
                    className={styles.barFill}
                    style={{ width: `${progress}%` }}
                  />
                </div>
              </div>
              <Button
                type="submit"
                variant="primary"
                icon="check"
                className={styles.submit}
                disabled={busy}
              >
                {busy ? "Salvando…" : "Salvar perfil"}
              </Button>
            </div>
          </form>
        </Card>
      </div>

      {message && <Toast title={message} onClose={closeToast} />}
    </>
  );
}
