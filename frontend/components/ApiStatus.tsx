"use client";

import { useEffect, useState } from "react";
import { getHealth } from "@/lib/api";

type ApiStatusType = "checking" | "online" | "offline";

export default function ApiStatus() {
  const [status, setStatus] = useState<ApiStatusType>("checking");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;

    setStatus("checking");

    getHealth()
      .then((data) => {
        if (!cancelled) {
          setStatus(data.status === "ok" ? "online" : "offline");
        }
      })
      .catch(() => {
        if (!cancelled) {
          setStatus("offline");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [attempt]);

  return (
    <section>
      <p role="status">
        {status === "checking" && "Verificando conexão com a API..."}
        {status === "online" && "Backend conectado"}
        {status === "offline" && "Backend indisponível"}
      </p>

      <button
        type="button"
        onClick={() => setAttempt((current) => current + 1)}
      >
        Verificar novamente
      </button>
    </section>
  );
}