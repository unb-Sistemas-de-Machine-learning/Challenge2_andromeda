"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import {
  authAlertFromError,
  hasErrors,
  registerSuccessAlert,
  validateLogin,
  validateRegister,
  type AuthAlert,
  type LoginErrors,
  type LoginValues,
  type RegisterErrors,
  type RegisterValues,
} from "@/lib/auth";

import AuthLayout from "./AuthLayout";
import LoginForm from "./LoginForm";
import RegisterForm from "./RegisterForm";

// Prévia visual das telas de autenticação, sem chamadas à API: mostra cada aviso
// por ?estado=. As telas reais ficam em /login e /cadastro (AuthScreens.tsx).

export type LoginPreviewState = "padrao" | "erro" | "bloqueado" | "cadastrado";
export type RegisterPreviewState = "padrao" | "validacao" | "email-existente";

const previewRoutes = {
  login: "/preview/login",
  cadastro: "/preview/cadastro",
};

const demoEmail = "marina.costa@exemplo.com";

const previewSubmitAlert: AuthAlert = {
  tone: "success",
  title: "Dados válidos.",
  description: "Esta é uma prévia visual: nenhuma chamada à API foi feita.",
};

const loginStates: Record<
  LoginPreviewState,
  { values: LoginValues; alert: AuthAlert | null }
> = {
  padrao: { values: { email: "", password: "" }, alert: null },
  erro: {
    values: { email: demoEmail, password: "senha-errada" },
    alert: authAlertFromError(new Error("Invalid email or password.")),
  },
  bloqueado: {
    values: { email: demoEmail, password: "" },
    alert: authAlertFromError(
      new Error("Account temporarily locked. Try again later."),
    ),
  },
  cadastrado: {
    values: { email: demoEmail, password: "" },
    alert: registerSuccessAlert,
  },
};

const emptyRegister: RegisterValues = {
  name: "",
  email: "",
  password: "",
  confirmPassword: "",
  consentTraining: false,
};

const registerStates: Record<
  RegisterPreviewState,
  { values: RegisterValues; alert: AuthAlert | null; validate: boolean }
> = {
  padrao: { values: emptyRegister, alert: null, validate: false },
  validacao: {
    values: {
      name: "Marina Costa",
      email: demoEmail,
      password: "senha-segura",
      confirmPassword: "senha-segur",
      consentTraining: false,
    },
    alert: null,
    validate: true,
  },
  "email-existente": {
    values: {
      name: "Marina Costa",
      email: demoEmail,
      password: "senha-segura",
      confirmPassword: "senha-segura",
      consentTraining: false,
    },
    alert: authAlertFromError(new Error("Email already registered.")),
    validate: false,
  },
};

export function LoginPreview({ state }: { state: LoginPreviewState }) {
  const router = useRouter();
  const initial = loginStates[state];
  const [values, setValues] = useState(initial.values);
  const [errors, setErrors] = useState<LoginErrors>({});
  const [alert, setAlert] = useState(initial.alert);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validateLogin(values);
    setErrors(nextErrors);
    setAlert(hasErrors(nextErrors) ? null : previewSubmitAlert);
  }

  return (
    <AuthLayout>
      <LoginForm
        values={values}
        onChange={(patch) => setValues((current) => ({ ...current, ...patch }))}
        onSubmit={handleSubmit}
        onSwitchToRegister={() => router.push(previewRoutes.cadastro)}
        errors={errors}
        alert={alert}
      />
    </AuthLayout>
  );
}

export function RegisterPreview({ state }: { state: RegisterPreviewState }) {
  const router = useRouter();
  const initial = registerStates[state];
  const [values, setValues] = useState(initial.values);
  const [errors, setErrors] = useState<RegisterErrors>(() =>
    initial.validate ? validateRegister(initial.values) : {},
  );
  const [alert, setAlert] = useState(initial.alert);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validateRegister(values);
    setErrors(nextErrors);
    setAlert(hasErrors(nextErrors) ? null : previewSubmitAlert);
  }

  return (
    <AuthLayout>
      <RegisterForm
        values={values}
        onChange={(patch) => setValues((current) => ({ ...current, ...patch }))}
        onSubmit={handleSubmit}
        onSwitchToLogin={() => router.push(previewRoutes.login)}
        errors={errors}
        alert={alert}
      />
    </AuthLayout>
  );
}
