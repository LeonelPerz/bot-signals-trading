import { useState } from "react";
import { NavLink } from "react-router-dom";
import { LayoutDashboard, List, BarChart3, Users, Menu, X } from "lucide-react";
import clsx from "clsx";

const links = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/signals", label: "Signals", icon: List },
  { to: "/assets", label: "Assets", icon: BarChart3 },
  { to: "/groups", label: "Groups", icon: Users },
] as const;

export default function Sidebar() {
  const [expanded, setExpanded] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <>
      <button
        onClick={() => setMobileOpen(true)}
        className="fixed top-4 left-4 z-50 rounded-lg bg-gray-900 p-2 text-gray-400 hover:text-white md:hidden"
      >
        <Menu size={20} />
      </button>

      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 md:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className={clsx(
          "fixed inset-y-0 left-0 z-50 flex flex-col border-r border-gray-800 bg-gray-900 transition-all duration-200",
          mobileOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0",
          expanded ? "w-60" : "w-16",
        )}
        onMouseEnter={() => setExpanded(true)}
        onMouseLeave={() => setExpanded(false)}
      >
        <div className="flex h-14 items-center justify-between px-4">
          {expanded && (
            <span className="text-sm font-semibold tracking-wide text-white">
              Bot Signals
            </span>
          )}
          <button
            onClick={() => setMobileOpen(false)}
            className="text-gray-400 hover:text-white md:hidden"
          >
            <X size={18} />
          </button>
        </div>

        <nav className="mt-2 flex flex-1 flex-col gap-1 px-2">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                clsx(
                  "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-indigo-600/20 text-indigo-400"
                    : "text-gray-400 hover:bg-gray-800 hover:text-white",
                )
              }
            >
              <Icon size={20} className="shrink-0" />
              {expanded && <span>{label}</span>}
            </NavLink>
          ))}
        </nav>
      </aside>
    </>
  );
}
