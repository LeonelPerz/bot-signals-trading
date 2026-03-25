import Header from "../components/layout/Header";
import { useGroupStats } from "../hooks/useStats";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

export default function Groups() {
  const { data: groups, isLoading } = useGroupStats();

  if (isLoading) {
    return (
      <div>
        <Header title="Rendimiento por Grupo" />
        <div className="p-6 text-gray-500">Cargando...</div>
      </div>
    );
  }

  const sorted = [...(groups ?? [])].sort(
    (a, b) => b.total_profit - a.total_profit,
  );

  return (
    <div>
      <Header title="Rendimiento por Grupo" />
      <div className="p-6 space-y-6">
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
          <h3 className="text-sm font-medium text-gray-400 mb-4">
            Win Rate por Grupo
          </h3>
          {sorted.length === 0 ? (
            <div className="h-[300px] flex items-center justify-center text-gray-500">
              Sin datos
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={sorted} layout="vertical">
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="#1f2937"
                  horizontal={false}
                />
                <XAxis type="number" domain={[0, 100]} unit="%" stroke="#6b7280" fontSize={12} />
                <YAxis
                  type="category"
                  dataKey="group_name"
                  width={140}
                  stroke="#6b7280"
                  fontSize={12}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#111827",
                    border: "1px solid #374151",
                    borderRadius: "8px",
                  }}
                  formatter={(value: number) => [`${value.toFixed(1)}%`, "Win Rate"]}
                />
                <Bar dataKey="win_rate" fill="#818cf8" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>

        <div className="bg-gray-900 rounded-xl border border-gray-800 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-800 text-gray-400">
                <th className="text-left p-4 font-medium">Grupo</th>
                <th className="text-right p-4 font-medium">Trades</th>
                <th className="text-right p-4 font-medium">Wins</th>
                <th className="text-right p-4 font-medium">Losses</th>
                <th className="text-right p-4 font-medium">Win Rate</th>
                <th className="text-right p-4 font-medium">Profit</th>
                <th className="text-right p-4 font-medium">ROI</th>
              </tr>
            </thead>
            <tbody>
              {sorted.map((g) => (
                <tr
                  key={g.source_chat_id}
                  className="border-b border-gray-800/50 hover:bg-gray-800/30"
                >
                  <td className="p-4 font-medium">{g.group_name}</td>
                  <td className="p-4 text-right">{g.total_trades}</td>
                  <td className="p-4 text-right text-emerald-400">
                    {g.wins}
                  </td>
                  <td className="p-4 text-right text-red-400">{g.losses}</td>
                  <td className="p-4 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <div className="w-16 h-2 bg-gray-800 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-indigo-500 rounded-full"
                          style={{ width: `${Math.min(g.win_rate, 100)}%` }}
                        />
                      </div>
                      <span>{g.win_rate.toFixed(1)}%</span>
                    </div>
                  </td>
                  <td
                    className={`p-4 text-right font-medium ${g.total_profit >= 0 ? "text-emerald-400" : "text-red-400"}`}
                  >
                    ${g.total_profit.toFixed(2)}
                  </td>
                  <td
                    className={`p-4 text-right ${g.roi >= 0 ? "text-emerald-400" : "text-red-400"}`}
                  >
                    {g.roi.toFixed(1)}%
                  </td>
                </tr>
              ))}
              {sorted.length === 0 && (
                <tr>
                  <td colSpan={7} className="p-8 text-center text-gray-500">
                    Sin datos de grupos
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
