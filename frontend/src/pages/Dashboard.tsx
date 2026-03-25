import Header from "../components/layout/Header";
import KPICard from "../components/KPICard";
import ROIChart from "../components/ROIChart";
import PLChart from "../components/PLChart";
import SignalsTable from "../components/SignalsTable";
import LiveOps from "../components/LiveOps";
import { useSummaryStats, useDailyStats } from "../hooks/useStats";
import { useSignals } from "../hooks/useSignals";
import { useBalance } from "../hooks/useLive";
import {
  TrendingUp,
  Target,
  DollarSign,
  Activity,
  BarChart3,
  Zap,
  Wallet,
} from "lucide-react";

export default function Dashboard() {
  const { data: stats, isLoading: statsLoading } = useSummaryStats();
  const { data: daily, isLoading: dailyLoading } = useDailyStats();
  const { data: signals, isLoading: signalsLoading } = useSignals({
    per_page: 10,
  });
  const { data: balanceInfo } = useBalance();

  const roiData = (daily ?? []).reduce<{ date: string; roi: number }[]>(
    (acc, d) => {
      const prev = acc.length > 0 ? acc[acc.length - 1].roi : 0;
      acc.push({ date: d.date, roi: +(prev + d.roi).toFixed(2) });
      return acc;
    },
    []
  );

  const plData = (daily ?? []).map((d) => ({ date: d.date, profit: d.profit }));

  return (
    <div>
      <Header title="Dashboard" />
      <div className="p-6 space-y-6">
        <LiveOps />

        <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-7 gap-4">
          <KPICard
            label="Balance"
            value={
              balanceInfo
                ? `$${balanceInfo.balance.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
                : "—"
            }
            icon={<Wallet className="w-5 h-5" />}
            trend={balanceInfo ? (balanceInfo.demo ? "neutral" : "up") : undefined}
          />

          <KPICard
            label="Win Rate"
            value={statsLoading ? "—" : `${stats?.win_rate ?? 0}%`}
            icon={<Target className="w-5 h-5" />}
            trend={
              stats ? (stats.win_rate >= 55 ? "up" : stats.win_rate < 45 ? "down" : "neutral") : undefined
            }
          />
          <KPICard
            label="ROI"
            value={statsLoading ? "—" : `${stats?.roi ?? 0}%`}
            icon={<TrendingUp className="w-5 h-5" />}
            trend={
              stats ? (stats.roi > 0 ? "up" : stats.roi < 0 ? "down" : "neutral") : undefined
            }
          />
          <KPICard
            label="Profit"
            value={
              statsLoading
                ? "—"
                : `$${(stats?.total_profit ?? 0).toFixed(2)}`
            }
            icon={<DollarSign className="w-5 h-5" />}
            trend={
              stats
                ? stats.total_profit > 0
                  ? "up"
                  : stats.total_profit < 0
                    ? "down"
                    : "neutral"
                : undefined
            }
          />
          <KPICard
            label="Señales"
            value={statsLoading ? "—" : stats?.total_executed ?? 0}
            icon={<Activity className="w-5 h-5" />}
          />
          <KPICard
            label="Trades"
            value={statsLoading ? "—" : stats?.total_trades ?? 0}
            icon={<BarChart3 className="w-5 h-5" />}
          />
          <KPICard
            label="Mejor Racha"
            value={statsLoading ? "—" : stats?.best_streak ?? 0}
            icon={<Zap className="w-5 h-5" />}
          />
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
            <h3 className="text-sm font-medium text-gray-400 mb-4">
              ROI Acumulado
            </h3>
            {dailyLoading ? (
              <div className="h-[300px] flex items-center justify-center text-gray-500">
                Cargando...
              </div>
            ) : (
              <ROIChart data={roiData} />
            )}
          </div>
          <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
            <h3 className="text-sm font-medium text-gray-400 mb-4">
              Profit / Loss Diario
            </h3>
            {dailyLoading ? (
              <div className="h-[300px] flex items-center justify-center text-gray-500">
                Cargando...
              </div>
            ) : (
              <PLChart data={plData} />
            )}
          </div>
        </div>

        <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
          <h3 className="text-sm font-medium text-gray-400 mb-4">
            Señales Recientes
          </h3>
          <SignalsTable
            signals={signals?.data ?? []}
            total={signals?.total ?? 0}
            page={1}
            perPage={10}
            onPageChange={() => {}}
            loading={signalsLoading}
          />
        </div>
      </div>
    </div>
  );
}
