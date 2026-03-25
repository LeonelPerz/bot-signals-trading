import DateRangeFilter from "../DateRangeFilter";
import ThemeToggle from "../ThemeToggle";
import BalanceDisplay from "../BalanceDisplay";
import { usePendingOps } from "../../hooks/useLive";
import { Loader2 } from "lucide-react";

interface HeaderProps {
  title: string;
}

export default function Header({ title }: HeaderProps) {
  const { data: pendingOps } = usePendingOps();
  const pendingCount = pendingOps?.length ?? 0;

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between border-b border-gray-800 bg-gray-950/80 px-6 py-4 backdrop-blur">
      <div className="flex items-center gap-4">
        <h1 className="text-lg font-semibold text-white">{title}</h1>
        {pendingCount > 0 && (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/15 px-2.5 py-1 text-xs font-medium text-amber-400">
            <Loader2 size={12} className="animate-spin" />
            {pendingCount} op{pendingCount > 1 ? "s" : ""} en curso
          </span>
        )}
      </div>
      <div className="flex items-center gap-3">
        <BalanceDisplay />
        <DateRangeFilter />
        <ThemeToggle />
      </div>
    </header>
  );
}
