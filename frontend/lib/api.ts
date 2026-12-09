// Endereço base da API
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// Tipos de autenticação

export interface RegisterRequest {
  email: string;
  password: string;
  consent_training: boolean;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface UserResponse {
  user_id: string;
  email: string;
  consent_training: boolean;
  created_at: string;
}

export interface HealthResponse {
  status: string;
}

// Tratamento padronizado das respostas HTTP

async function handleResponse<T>(response: Response): Promise<T> {
  if (response.status === 204) {
    return undefined as T;
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const detail = data?.detail;

    const message = Array.isArray(detail)
      ? detail.map((error) => error.msg).join(", ")
      : (detail ?? `Erro na API: ${response.status}`);

    throw new Error(message);
  }

  return data as T;
}

export interface ImportResponse {
  import_id: string;
  source: string;
  account_key: string;
  status: string;
  error_code: string | null;
  reference_year: number | null;
  rows_total: number | null;
  rows_inserted: number | null;
  rows_duplicate: number | null;
  dispatch: string;
}

export interface SilverTransaction {
  transaction_id: string;
  data: string;
  nome: string;
  method: string | null;
  description: string;
  valor: string;
  categoria: string | null;
  category_type: "INCOME" | "EXPENSE";
  person_counterparty_id: string | null;
  person_name: string | null;
  classified: boolean;
}

export interface PersonTransaction extends SilverTransaction {
  account_key: string;
  pessoa_id: string | null;
  pessoa_nome: string | null;
}

export async function listPersonTransactions(
  signal?: AbortSignal,
): Promise<PersonTransaction[]> {
  const rows = new Map<string, PersonTransaction>();
  let offset: number | null = 0;
  do {
    const page: { items: PersonTransaction[]; next_offset: number | null } =
      await handleResponse(
        await fetch(`${API_BASE_URL}/transactions?offset=${offset}`, {
          credentials: "include",
          cache: "no-store",
          signal,
        }),
      );
    for (const row of page.items) rows.set(row.transaction_id, row);
    offset = page.next_offset;
  } while (offset !== null);
  return [...rows.values()];
}

export async function assignTransactionPerson(id: string, nome: string) {
  return handleResponse<{ pessoa_id: string; pessoa_nome: string }>(
    await fetch(`${API_BASE_URL}/transactions/${id}/person`, {
      method: "PUT",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nome }),
    }),
  );
}

export async function unlinkTransactionPerson(id: string) {
  return handleResponse<void>(
    await fetch(`${API_BASE_URL}/transactions/${id}/person`, {
      method: "DELETE",
      credentials: "include",
    }),
  );
}

export interface QuestionnaireQuestion {
  id: number;
  pergunta: string;
  opcoes: string[];
}

export interface QuestionnaireResponse {
  versao: string;
  perguntas: QuestionnaireQuestion[];
}

export interface ProfileResult {
  status: "insuficiente" | "misto" | "classificado";
  principal?: string;
  secundario?: string;
  pontuacao: Record<string, number>;
  percentuais: Record<string, number>;
  respostas_validas: number;
  diferenca?: number;
}

export interface ProfileAssessment {
  assessment_id: string;
  questionnaire_version: string;
  answers: (number | null)[];
  result: ProfileResult;
  completed_at: string;
}

export interface CurrentProfile {
  user_id: string;
  data: ProfileResult;
  updated_at: string;
}

export async function uploadStatement(
  file: File,
  account: string,
  year: string,
) {
  const body = new FormData();
  body.append("arquivo", file);
  body.append("account_key", account);
  if (year) body.append("reference_year", year);
  return handleResponse<ImportResponse>(
    await fetch(`${API_BASE_URL}/imports`, {
      method: "POST",
      credentials: "include",
      body,
    }),
  );
}

export async function listImports() {
  return handleResponse<ImportResponse[]>(
    await fetch(`${API_BASE_URL}/imports`, {
      credentials: "include",
      cache: "no-store",
    }),
  );
}

export async function getImportTransactions(id: string) {
  return handleResponse<SilverTransaction[]>(
    await fetch(`${API_BASE_URL}/imports/${id}/transactions`, {
      credentials: "include",
      cache: "no-store",
    }),
  );
}

export async function getProfileQuestionnaire() {
  return handleResponse<QuestionnaireResponse>(
    await fetch(`${API_BASE_URL}/profiles/questionnaire`, {
      cache: "no-store",
    }),
  );
}

export async function submitProfileAssessment(answers: (number | null)[]) {
  return handleResponse<ProfileAssessment>(
    await fetch(`${API_BASE_URL}/profiles/assessments`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ respostas: answers }),
    }),
  );
}

export async function getCurrentProfile(): Promise<CurrentProfile | null> {
  const response = await fetch(`${API_BASE_URL}/profiles/me`, {
    credentials: "include",
    cache: "no-store",
  });
  if (response.status === 404) return null;
  return handleResponse<CurrentProfile>(response);
}

export async function listProfileAssessments(limit = 50) {
  return handleResponse<ProfileAssessment[]>(
    await fetch(`${API_BASE_URL}/profiles/assessments?limit=${limit}`, {
      credentials: "include",
      cache: "no-store",
    }),
  );
}

export async function retryImport(id: string, year?: string) {
  return handleResponse<ImportResponse>(
    await fetch(`${API_BASE_URL}/imports/${id}/retry`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(year ? { reference_year: Number(year) } : {}),
    }),
  );
}

// Verificar saúde do backend

export async function getHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`, {
    method: "GET",
    cache: "no-store",
  });

  return handleResponse<HealthResponse>(response);
}

// Cadastrar usuário

export async function registerUser(
  payload: RegisterRequest,
): Promise<UserResponse> {
  const response = await fetch(`${API_BASE_URL}/auth/register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  return handleResponse<UserResponse>(response);
}

// Realizar login

export async function loginUser(payload: LoginRequest): Promise<UserResponse> {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "include",
    body: JSON.stringify(payload),
  });

  return handleResponse<UserResponse>(response);
}

// Consultar usuário autenticado

export async function getCurrentUser(): Promise<UserResponse> {
  const response = await fetch(`${API_BASE_URL}/auth/me`, {
    method: "GET",
    credentials: "include",
    cache: "no-store",
  });

  return handleResponse<UserResponse>(response);
}

// Encerrar sessão

export async function logoutUser(): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/auth/logout`, {
    method: "POST",
    credentials: "include",
  });

  return handleResponse<void>(response);
}
