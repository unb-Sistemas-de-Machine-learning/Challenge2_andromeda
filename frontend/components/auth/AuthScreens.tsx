"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { getCurrentUser, loginUser, registerUser } from "@/lib/api";
import {
  authAlertFromError,
  authRoutes,
  hasErrors,
  registerSuccessAlert,
  sessionNoticeAlerts,
  validateLogin,
  validateRegister,
  type AuthAlert,
  type LoginErrors,
  type LoginValues,
  type RegisterErrors,
  type RegisterValues,
  type SessionNotice,
} from "@/lib/auth";

import AuthLayout from "./AuthLayout";
import LoginForm from "./LoginForm";
import RegisterForm from "./RegisterForm";

// Telas reais de Login e Cadastro, ligadas a /auth/* (lib/api.ts). A sessão é
// o cookie httpOnly gravado pela API no login; o front nunca lê o token.

// E-mail recém-cadastrado, para preencher o login (nunca a senha).
const REGISTERED_EMAIL_KEY = "finapp:email-cadastrado";

const DEFAULT_NEXT = "/dashboard";

function withNext(path: string, next: string, extra?: Record<string, string>) {
  const params = new URLSearchParams(extra);
  if (next !== DEFAULT_NEXT) params.set("proximo", next);
  const query = params.toString();
  return query ? `${path}?${query}` : path;
}

// Quem já tem sessão válida não precisa ver o formulário.
function useRedirectIfAuthenticated(next: string) {
  const router = useRouter();
  useEffect(() => {
    let cancelled = false;
    getCurrentUser()
      .then(() => {
        if (!cancelled) router.replace(next);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [router, next]);
}

export function LoginScreen({
  next,
  notice,
  registered,
}: {
  next: string;
  notice: SessionNotice | null;
  registered: boolean;
}) {
  const router = useRouter();
  const [values, setValues] = useState<LoginValues>({ email: "", password: "" });
  const [errors, setErrors] = useState<LoginErrors>({});
  const [alert, setAlert] = useState<AuthAlert | null>(
    registered ? registerSuccessAlert : notice ? sessionNoticeAlerts[notice] : null,
  );
  const [loading, setLoading] = useState(false);

  useRedirectIfAuthenticated(next);

  useEffect(() => {
    if (!registered) return;
    let email: string | null = null;
    try {
      email = window.sessionStorage.getItem(REGISTERED_EMAIL_KEY);
      window.sessionStorage.removeItem(REGISTERED_EMAIL_KEY);
    } catch {
      // Armazenamento indisponível: o usuário digita o e-mail.
    }
    if (email) setValues((current) => (current.email ? current : { ...current, email }));
  }, [registered]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (loading) return;
    const nextErrors = validateLogin(values);
    setErrors(nextErrors);
    if (hasErrors(nextErrors)) {
      setAlert(null);
      return;
    }

    setLoading(true);
    setAlert(null);
    try {
      await loginUser({ email: values.email.trim(), password: values.password });
      // Mantém o botão em "Entrando..." até a navegação terminar.
      router.replace(next);
    } catch (error) {
      setAlert(authAlertFromError(error));
      setValues((current) => ({ ...current, password: "" }));
      setLoading(false);
    }
  }

  return (
    <AuthLayout>
      <LoginForm
        values={values}
        onChange={(patch) => setValues((current) => ({ ...current, ...patch }))}
        onSubmit={handleSubmit}
        onSwitchToRegister={() => router.push(withNext(authRoutes.cadastro, next))}
        errors={errors}
        alert={alert}
        loading={loading}
      />
    </AuthLayout>
  );
}

const emptyRegister: RegisterValues = {
  name: "",
  email: "",
  password: "",
  confirmPassword: "",
  consentTraining: false,
};

export function RegisterScreen({ next }: { next: string }) {
  const router = useRouter();
  const [values, setValues] = useState<RegisterValues>(emptyRegister);
  const [errors, setErrors] = useState<RegisterErrors>({});
  const [alert, setAlert] = useState<AuthAlert | null>(null);
  const [loading, setLoading] = useState(false);

  useRedirectIfAuthenticated(next);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (loading) return;
    // A API não recebe nome (C22): o campo fica oculto e não é exigido.
    const nextErrors = validateRegister(values, { requireName: false });
    setErrors(nextErrors);
    if (hasErrors(nextErrors)) {
      setAlert(null);
      return;
    }

    setLoading(true);
    setAlert(null);
    try {
      const user = await registerUser({
        email: values.email.trim(),
        password: values.password,
        consent_training: values.consentTraining,
      });
      try {
        window.sessionStorage.setItem(REGISTERED_EMAIL_KEY, user.email);
      } catch {
        // Sem armazenamento, o login abre com o e-mail vazio.
      }
      // O cadastro não abre sessão: o usuário entra em seguida pelo login.
      router.push(withNext(authRoutes.login, next, { cadastro: "ok" }));
    } catch (error) {
      setAlert(authAlertFromError(error));
      setLoading(false);
    }
  }

  return (
    <AuthLayout>
      <RegisterForm
        values={values}
        onChange={(patch) => setValues((current) => ({ ...current, ...patch }))}
        onSubmit={handleSubmit}
        onSwitchToLogin={() => router.push(withNext(authRoutes.login, next))}
        errors={errors}
        alert={alert}
        loading={loading}
        showName={false}
      />
    </AuthLayout>
  );
}
