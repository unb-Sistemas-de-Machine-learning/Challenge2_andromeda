"use client";

import { FormEvent, useEffect, useState } from "react";

import ApiStatus from "@/components/ApiStatus";
import ProfileQuestionnaire from "@/components/ProfileQuestionnaire";
import StatementImporter from "@/components/StatementImporter";
import {
  loginUser,
  registerUser,
  getCurrentUser,
  logoutUser,
  UserResponse,
} from "@/lib/api";

type AuthMode = "login" | "register";

export default function Home() {
  const [mode, setMode] = useState<AuthMode>("login");

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [consentTraining, setConsentTraining] = useState(false);

  const [session, setSession] = useState<UserResponse | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  // Verifica se existe uma sessão válida ao abrir a aplicação.
  useEffect(() => {
    let cancelled = false;

    getCurrentUser()
      .then((user) => {
        if (!cancelled) {
          setSession(user);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setSession(null);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setCheckingSession(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  // Cadastro e login.
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setError("");
    setSuccess("");
    setLoading(true);

    try {
      if (mode === "register") {
        const user = await registerUser({
          email,
          password,
          consent_training: consentTraining,
        });

        setEmail(user.email);
        setPassword("");
        setConsentTraining(false);
        setMode("login");

        setSuccess("Cadastro realizado! Faça login para continuar.");
      } else {
        await loginUser({
          email,
          password,
        });

        // Confirma a sessão utilizando o cookie recebido no login.
        const user = await getCurrentUser();

        setSession(user);
        setPassword("");
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Não foi possível realizar a operação.",
      );
    } finally {
      setLoading(false);
    }
  }

  // Logout.
  async function handleLogout() {
    setError("");
    setSuccess("");
    setLoading(true);

    try {
      await logoutUser();

      setSession(null);
      setPassword("");
      setSuccess("Você saiu da sua conta.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Não foi possível encerrar a sessão.",
      );
    } finally {
      setLoading(false);
    }
  }

  // Verificação inicial da sessão.
  if (checkingSession) {
    return (
      <main className="app-shell">
        <section className="auth-card">
          <div className="brand">
            <h1>FinApp</h1>
            <p>Gestão e análise financeira pessoal.</p>
          </div>

          <div className="auth-heading">
            <h2>Verificando sessão</h2>
            <p>Aguarde enquanto verificamos sua autenticação.</p>
          </div>

          <div className="api-status">
            <ApiStatus />
          </div>
        </section>
      </main>
    );
  }

  // Área autenticada.
  if (session) {
    return (
      <main className="app-shell">
        <section className="dashboard-card">
          <h1>FinApp</h1>

          <p className="dashboard-subtitle">
            Bem-vindo ao seu ambiente financeiro.
          </p>

          <div className="user-info">
            <span>Usuário autenticado</span>
            <strong>{session.email}</strong>
          </div>

          <ProfileQuestionnaire userId={session.user_id} />
          <StatementImporter />

          {error && (
            <p className="message error-message" role="alert">
              {error}
            </p>
          )}

          <div className="api-status">
            <ApiStatus />
          </div>

          <button
            type="button"
            className="secondary-button"
            onClick={handleLogout}
            disabled={loading}
          >
            {loading ? "Saindo..." : "Sair da conta"}
          </button>
        </section>
      </main>
    );
  }

  // Tela de login e cadastro.
  return (
    <main className="app-shell">
      <section className="auth-card">
        <div className="brand">
          <h1>FinApp</h1>
          <p>Gestão e análise financeira pessoal.</p>
        </div>

        <div className="auth-heading">
          <h2>{mode === "login" ? "Bem-vindo de volta" : "Crie sua conta"}</h2>

          <p>
            {mode === "login"
              ? "Entre para acessar seu ambiente financeiro."
              : "Preencha os dados para começar a utilizar o FinApp."}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
          <div className="form-group">
            <label htmlFor="email">Email</label>

            <input
              id="email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="seu@email.com"
              autoComplete="email"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="password">Senha</label>

            <input
              id="password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Digite sua senha"
              autoComplete={
                mode === "login" ? "current-password" : "new-password"
              }
              minLength={mode === "register" ? 8 : undefined}
              maxLength={128}
              required
            />
          </div>

          {mode === "register" && (
            <label className="consent-option">
              <input
                type="checkbox"
                checked={consentTraining}
                onChange={(event) => setConsentTraining(event.target.checked)}
              />

              <span>
                Concordo com a utilização dos meus dados para treinamento dos
                modelos do FinApp.
              </span>
            </label>
          )}

          {error && (
            <p className="message error-message" role="alert">
              {error}
            </p>
          )}

          {success && (
            <p className="message success-message" role="status">
              {success}
            </p>
          )}

          <button type="submit" className="primary-button" disabled={loading}>
            {loading
              ? "Aguarde..."
              : mode === "login"
                ? "Entrar"
                : "Criar conta"}
          </button>
        </form>

        <div className="auth-switch">
          {mode === "login" ? (
            <p>
              Ainda não possui uma conta?{" "}
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setError("");
                  setSuccess("");
                }}
              >
                Cadastre-se
              </button>
            </p>
          ) : (
            <p>
              Já possui uma conta?{" "}
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError("");
                  setSuccess("");
                }}
              >
                Fazer login
              </button>
            </p>
          )}
        </div>

        <div className="api-status">
          <ApiStatus />
        </div>
      </section>
    </main>
  );
}
