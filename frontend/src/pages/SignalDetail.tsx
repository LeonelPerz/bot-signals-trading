import { useParams, useNavigate } from "react-router-dom";
import Header from "../components/layout/Header";
import StatusBadge from "../components/StatusBadge";
import TradesTable from "../components/TradesTable";
import { useSignalDetail } from "../hooks/useSignals";
import { ArrowLeft } from "lucide-react";

export default function SignalDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { data: signal, isLoading, isError } = useSignalDetail(Number(id));

  if (isLoading) {
    return (
      <div>
        <Header title="Detalle de Señal" />
        <div className="p-6 text-gray-500">Cargando...</div>
      </div>
    );
  }

  if (isError || !signal) {
    return (
      <div>
        <Header title="Señal no encontrada" />
        <div className="p-6">
          <p className="text-gray-400 mb-4">
            La señal #{id} no existe.
          </p>
          <button
            onClick={() => navigate("/signals")}
            className="flex items-center gap-2 text-indigo-400 hover:text-indigo-300"
          >
            <ArrowLeft className="w-4 h-4" /> Volver a señales
          </button>
        </div>
      </div>
    );
  }

  const totalProfit =
    signal.trades?.reduce((sum, t) => sum + (t.profit ?? 0), 0) ?? 0;
  const lastTrade = signal.trades?.length
    ? signal.trades[signal.trades.length - 1]
    : null;

  return (
    <div>
      <Header title={`Señal #${signal.id}`} />
      <div className="p-6 space-y-6">
        <button
          onClick={() => navigate("/signals")}
          className="flex items-center gap-2 text-indigo-400 hover:text-indigo-300 text-sm"
        >
          <ArrowLeft className="w-4 h-4" /> Volver
        </button>

        <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
          <div className="flex items-center gap-3 mb-4">
            <h2 className="text-xl font-bold">{signal.asset}</h2>
            <span
              className={
                signal.direction === "call"
                  ? "text-emerald-400 font-semibold"
                  : "text-red-400 font-semibold"
              }
            >
              {signal.direction.toUpperCase()}
            </span>
            <StatusBadge status={signal.status} />
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            <div>
              <span className="text-gray-500">Confianza</span>
              <p className="font-medium">
                {(signal.confidence * 100).toFixed(0)}%
              </p>
            </div>
            <div>
              <span className="text-gray-500">Expiración</span>
              <p className="font-medium">{signal.expiry_seconds}s</p>
            </div>
            <div>
              <span className="text-gray-500">Hora entrada</span>
              <p className="font-medium">{signal.entry_time ?? "—"}</p>
            </div>
            <div>
              <span className="text-gray-500">Martingala</span>
              <p className="font-medium">{signal.max_martingale} niveles</p>
            </div>
            <div>
              <span className="text-gray-500">Fecha</span>
              <p className="font-medium">
                {new Date(signal.created_at).toLocaleString("es", {
                  day: "2-digit",
                  month: "2-digit",
                  year: "2-digit",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </p>
            </div>
            <div>
              <span className="text-gray-500">Chat origen</span>
              <p className="font-medium">{signal.source_chat_id}</p>
            </div>
            {signal.status === "executed" && (
              <>
                <div>
                  <span className="text-gray-500">Resultado</span>
                  <p
                    className={`font-bold ${lastTrade?.win ? "text-emerald-400" : "text-red-400"}`}
                  >
                    {lastTrade?.win ? "WIN" : "LOSS"}
                  </p>
                </div>
                <div>
                  <span className="text-gray-500">Profit total</span>
                  <p
                    className={`font-bold ${totalProfit >= 0 ? "text-emerald-400" : "text-red-400"}`}
                  >
                    ${totalProfit.toFixed(2)}
                  </p>
                </div>
              </>
            )}
          </div>
        </div>

        {signal.raw_text && (
          <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
            <h3 className="text-sm font-medium text-gray-400 mb-3">
              Mensaje original
            </h3>
            <pre className="bg-gray-950 rounded-lg p-4 text-sm text-gray-300 whitespace-pre-wrap overflow-auto max-h-48">
              {signal.raw_text}
            </pre>
          </div>
        )}

        {signal.trades && signal.trades.length > 0 ? (
          <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
            <h3 className="text-sm font-medium text-gray-400 mb-4">
              Trades ({signal.trades.length})
            </h3>
            <TradesTable trades={signal.trades} />
          </div>
        ) : (
          <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 text-gray-500">
            No se ejecutaron operaciones para esta señal.
          </div>
        )}
      </div>
    </div>
  );
}
