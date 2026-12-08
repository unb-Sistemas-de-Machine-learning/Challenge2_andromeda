"use client";

import { FormEvent, useEffect, useState } from "react";

import {
  CurrentProfile,
  getCurrentProfile,
  getProfileQuestionnaire,
  listProfileAssessments,
  ProfileAssessment,
  submitProfileAssessment,
} from "@/lib/api";

type Answer = number | null | undefined;

interface ProfileQuestionnaireProps {
  userId: string;
}

export default function ProfileQuestionnaire({
  userId,
}: ProfileQuestionnaireProps) {
  const [questionnaire, setQuestionnaire] =
    useState<Awaited<ReturnType<typeof getProfileQuestionnaire>> | null>(null);
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [profile, setProfile] = useState<CurrentProfile | null>(null);
  const [history, setHistory] = useState<ProfileAssessment[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadProfile() {
      try {
        const [questions, currentProfile, assessments] = await Promise.all([
          getProfileQuestionnaire(),
          getCurrentProfile(),
          listProfileAssessments(),
        ]);
        if (cancelled) return;

        setQuestionnaire(questions);
        setProfile(currentProfile);
        setHistory(assessments);
        setAnswers(
          assessments[0]?.answers ??
            Array<Answer>(questions.perguntas.length).fill(undefined),
        );
      } catch (loadError) {
        if (!cancelled) {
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
  }, []);

  function answerQuestion(questionIndex: number, value: string) {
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

    if (answers.length !== questionnaire.perguntas.length || answers.includes(undefined)) {
      setError("Selecione uma alternativa ou marque uma pergunta como não respondida.");
      return;
    }

    setBusy(true);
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
        ...current.filter((item) => item.assessment_id !== assessment.assessment_id),
      ]);
      setMessage("Seu perfil foi atualizado.");
    } catch (submitError) {
      setError(
        submitError instanceof Error
          ? submitError.message
          : "Não foi possível salvar suas respostas.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <section className="profile-section" aria-busy="true">
        <h2>Perfil financeiro</h2>
        <p>Carregando questionário e resultado...</p>
      </section>
    );
  }

  return (
    <section className="profile-section">
      <h2>Perfil financeiro</h2>
      <p className="profile-intro">
        Responda sobre seus hábitos. O resultado descreve tendências, não é uma
        avaliação definitiva da sua situação financeira.
      </p>

      {profile && (
        <div className="profile-result" aria-live="polite">
          <h3>
            {profile.data.status === "insuficiente"
              ? "Respostas insuficientes"
              : profile.data.status === "misto"
                ? "Perfil misto"
                : "Seu perfil predominante"}
          </h3>
          {profile.data.principal && (
            <p>
              {profile.data.principal}
              {profile.data.secundario ? ` e ${profile.data.secundario}` : ""}
            </p>
          )}
          <p>
            Respostas válidas: {profile.data.respostas_validas}/
            {questionnaire?.perguntas.length ?? 20}
          </p>
          {Object.entries(profile.data.percentuais)
            .sort(([, first], [, second]) => second - first)
            .map(([name, percentage]) => (
              <p key={name}>
                {name}: {percentage.toFixed(1)}%
              </p>
            ))}
        </div>
      )}

      {error && (
        <p className="message error-message" role="alert">
          {error}
        </p>
      )}
      {message && (
        <p className="message success-message" role="status">
          {message}
        </p>
      )}

      {questionnaire ? (
        <form className="profile-form" onSubmit={submit}>
          {questionnaire.perguntas.map((question, questionIndex) => (
            <fieldset className="profile-question" key={question.id}>
              <legend>{question.pergunta}</legend>
              {question.opcoes.map((option, optionIndex) => {
                const value = optionIndex + 1;
                return (
                  <label className="profile-option" key={value}>
                    <input
                      type="radio"
                      name={`question-${question.id}`}
                      value={value}
                      checked={answers[questionIndex] === value}
                      disabled={busy}
                      onChange={(event) =>
                        answerQuestion(questionIndex, event.target.value)
                      }
                    />
                    <span>{option}</span>
                  </label>
                );
              })}
              <label className="profile-option">
                <input
                  type="radio"
                  name={`question-${question.id}`}
                  value="0"
                  checked={answers[questionIndex] === null}
                  disabled={busy}
                  onChange={(event) =>
                    answerQuestion(questionIndex, event.target.value)
                  }
                />
                <span>Não sei / prefiro não responder</span>
              </label>
            </fieldset>
          ))}
          <button className="primary-button" disabled={busy}>
            {busy ? "Salvando..." : "Salvar perfil"}
          </button>
        </form>
      ) : (
        <p>Não foi possível carregar o questionário.</p>
      )}

      {history.length > 0 && (
        <details className="profile-history">
          <summary>Histórico de avaliações ({history.length})</summary>
          <ul>
            {history.map((assessment) => (
              <li key={assessment.assessment_id}>
                {new Date(assessment.completed_at).toLocaleString()} —{" "}
                {assessment.result.status}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
