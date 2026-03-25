import { useState } from "react";
import Header from "../components/layout/Header";
import SignalsTable from "../components/SignalsTable";
import { useSignals } from "../hooks/useSignals";

export default function Signals() {
  const [page, setPage] = useState(1);
  const [asset, setAsset] = useState("");
  const [direction, setDirection] = useState("");
  const [status, setStatus] = useState("");
  const perPage = 25;

  const { data, isLoading } = useSignals({
    page,
    per_page: perPage,
    asset: asset || undefined,
    direction: direction || undefined,
    status: status || undefined,
  });

  return (
    <div>
      <Header title="Señales" />
      <div className="p-6 space-y-4">
        <div className="flex flex-wrap gap-3">
          <input
            type="text"
            placeholder="Asset (ej: EUR/USD)"
            value={asset}
            onChange={(e) => {
              setAsset(e.target.value);
              setPage(1);
            }}
            className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
          <select
            value={direction}
            onChange={(e) => {
              setDirection(e.target.value);
              setPage(1);
            }}
            className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          >
            <option value="">Dirección</option>
            <option value="call">CALL</option>
            <option value="put">PUT</option>
          </select>
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          >
            <option value="">Estado</option>
            <option value="executed">Ejecutada</option>
            <option value="discarded_confidence">Descartada</option>
            <option value="expired">Expirada</option>
            <option value="invalid">Inválida</option>
            <option value="balance_insufficient">Sin balance</option>
          </select>
        </div>

        <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
          <SignalsTable
            signals={data?.data ?? []}
            total={data?.total ?? 0}
            page={page}
            perPage={perPage}
            onPageChange={setPage}
            loading={isLoading}
          />
        </div>
      </div>
    </div>
  );
}
