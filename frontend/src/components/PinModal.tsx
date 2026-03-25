import { useState, useEffect, useCallback } from "react";
import { ShieldAlert, Loader2, CheckCircle2, XCircle } from "lucide-react";
import { useAuthStatus } from "../hooks/useAuthStatus";
import { submitPin } from "../lib/api";
import clsx from "clsx";

type SubmitState = "idle" | "loading" | "success" | "error";

function useCountdown(requestedAt: string | null) {
  const [remaining, setRemaining] = useState(300);

  useEffect(() => {
    if (!requestedAt) return;
    const start = new Date(requestedAt).getTime();
    const deadline = start + 300_000;

    const tick = () => {
      const left = Math.max(0, Math.floor((deadline - Date.now()) / 1000));
      setRemaining(left);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [requestedAt]);

  const mins = Math.floor(remaining / 60);
  const secs = remaining % 60;
  return { remaining, display: `${mins}:${secs.toString().padStart(2, "0")}` };
}

export default function PinModal() {
  const { data: auth } = useAuthStatus();
  const [code, setCode] = useState("");
  const [submitState, setSubmitState] = useState<SubmitState>("idle");
  const [errorMsg, setErrorMsg] = useState("");
  const { remaining, display } = useCountdown(auth?.requested_at ?? null);

  const visible =
    auth?.status === "waiting_for_pin" || auth?.status === "expired";

  useEffect(() => {
    if (auth?.status === "idle" || auth?.status === "submitted") {
      setCode("");
      setSubmitState("idle");
      setErrorMsg("");
    }
  }, [auth?.status]);

  const handleSubmit = useCallback(async () => {
    if (!code.trim() || submitState === "loading") return;
    setSubmitState("loading");
    setErrorMsg("");
    try {
      const res = await submitPin(code.trim());
      if (res.success) {
        setSubmitState("success");
      } else {
        setSubmitState("error");
        setErrorMsg(res.error ?? "Error desconocido");
      }
    } catch {
      setSubmitState("error");
      setErrorMsg("Error de conexión");
    }
  }, [code, submitState]);

  if (!visible) return null;

  const isExpired = auth?.status === "expired" || remaining <= 0;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <div className="w-full max-w-md mx-4 rounded-2xl border border-gray-700 bg-gray-900 p-8 shadow-2xl">
        <div className="flex flex-col items-center gap-4 text-center">
          <div
            className={clsx(
              "flex h-16 w-16 items-center justify-center rounded-full",
              isExpired
                ? "bg-red-500/20 text-red-400"
                : "bg-amber-500/20 text-amber-400",
            )}
          >
            <ShieldAlert size={32} />
          </div>

          <h2 className="text-xl font-bold text-white">
            {isExpired ? "PIN expirado" : "Verificación de Quotex"}
          </h2>

          <p className="text-sm text-gray-400">
            {isExpired
              ? "El tiempo para ingresar el PIN ha expirado. Reiniciá la conexión para solicitar uno nuevo."
              : auth?.message ??
                "Quotex envió un código PIN a tu email. Ingresalo aquí para continuar."}
          </p>

          {!isExpired && (
            <>
              <div
                className={clsx(
                  "text-sm font-mono font-semibold tabular-nums",
                  remaining <= 60 ? "text-red-400" : "text-gray-300",
                )}
              >
                Expira en {display}
              </div>

              <input
                type="text"
                inputMode="numeric"
                pattern="[0-9]*"
                maxLength={6}
                value={code}
                onChange={(e) => {
                  const v = e.target.value.replace(/\D/g, "");
                  setCode(v);
                }}
                onKeyDown={(e) => e.key === "Enter" && handleSubmit()}
                placeholder="Código PIN"
                autoFocus
                className="w-full rounded-xl border border-gray-700 bg-gray-800 px-4 py-3 text-center text-2xl font-bold tracking-[0.3em] text-white placeholder:text-gray-600 placeholder:text-base placeholder:tracking-normal focus:border-amber-500 focus:outline-none focus:ring-1 focus:ring-amber-500"
              />

              <button
                onClick={handleSubmit}
                disabled={
                  code.length < 4 ||
                  submitState === "loading" ||
                  submitState === "success"
                }
                className={clsx(
                  "flex w-full items-center justify-center gap-2 rounded-xl px-6 py-3 text-sm font-semibold transition-colors",
                  submitState === "success"
                    ? "bg-emerald-600 text-white"
                    : "bg-amber-500 text-gray-900 hover:bg-amber-400 disabled:opacity-40 disabled:cursor-not-allowed",
                )}
              >
                {submitState === "loading" && (
                  <Loader2 size={16} className="animate-spin" />
                )}
                {submitState === "success" && <CheckCircle2 size={16} />}
                {submitState === "success"
                  ? "PIN enviado"
                  : submitState === "loading"
                    ? "Enviando..."
                    : "Enviar PIN"}
              </button>

              {submitState === "error" && (
                <div className="flex items-center gap-2 text-sm text-red-400">
                  <XCircle size={14} />
                  {errorMsg}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
