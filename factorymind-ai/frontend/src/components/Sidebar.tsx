import { NavLink } from "react-router-dom";
import { LayoutDashboard, Cog, AlertTriangle, Search, Wrench, FileText, BarChart3, ShieldCheck, Settings } from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/machines", label: "Machines", icon: Cog },
  { to: "/incidents", label: "Incidents", icon: AlertTriangle },
  { to: "/investigations", label: "Investigations", icon: Search },
  { to: "/maintenance", label: "Maintenance", icon: Wrench },
  { to: "/documents", label: "Documents", icon: FileText },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/evaluations", label: "AI Evaluations", icon: ShieldCheck },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  return (
    <aside className="flex h-screen w-56 shrink-0 flex-col border-r border-hairline bg-graphite-900">
      <div className="flex items-center gap-2 border-b border-hairline px-4 py-4">
        <div className="h-2 w-2 rounded-full bg-signal-amber" />
        <span className="font-mono-data text-sm font-semibold tracking-widest text-text-primary">FACTORYMIND</span>
      </div>
      <nav className="flex-1 space-y-0.5 px-2 py-3">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              `flex items-center gap-2.5 rounded-sm px-3 py-2 text-sm transition-colors ${
                isActive ? "bg-panel-raised text-text-primary" : "text-text-secondary hover:bg-panel hover:text-text-primary"
              }`
            }
          >
            <Icon size={16} strokeWidth={1.75} />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-hairline px-4 py-3 font-mono-data text-[11px] text-text-muted">
        DEMO FACTORY DATA -- SYNTHETIC
      </div>
    </aside>
  );
}
