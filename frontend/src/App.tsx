import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { AdminConsole } from "./pages/AdminConsole";
import { UserDashboard } from "./pages/UserDashboard";

const primaryNav = [
  { to: "/user/1", label: "My accounts", icon: "◉" },
  { to: "/user/2", label: "Manage accounts", icon: "☰" },
  { to: "/admin", label: "Transfer & pay", icon: "⇄" },
];

const secondaryNav = [
  { label: "Statements", icon: "▤" },
  { label: "Apply for products", icon: "▦" },
  { label: "Messages", icon: "✉" },
];

export default function App() {
  const location = useLocation();

  return (
    <div className="min-h-screen bg-[#f5f5f7] text-slate-800">
      <header className="public-header">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between gap-6 px-6 py-5">
          <div className="flex items-center gap-3">
            <div className="text-4xl font-bold tracking-tight text-[#18216d]">ING</div>
            <div className="rounded-full bg-[#ff6200] px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-white">banking demo</div>
          </div>
          <nav className="hidden items-center gap-8 text-sm text-slate-600 lg:flex">
            <a href="#" className="hover:text-slate-900">About us</a>
            <a href="#" className="hover:text-slate-900">Contact us</a>
            <a href="#" className="hover:text-slate-900">Help and support</a>
            <a href="#" className="hover:text-slate-900">Security info</a>
            <span>BSB: 923-100</span>
          </nav>
          <div className="flex items-center gap-3">
            <span className="hidden text-xs uppercase tracking-[0.2em] text-slate-400 md:block">ETL Copilot</span>
            <button className="login-chip">{location.pathname.startsWith("/admin") ? "Operations" : "Login"}</button>
          </div>
        </div>
      </header>
      <div className="bank-shell">
        <aside className="sidebar">
          <div className="sidebar-brand">
            <div className="sidebar-logo">♞</div>
            <div className="text-center">
              <p className="text-xs font-semibold uppercase tracking-[0.35em] text-white/70">do your thing</p>
            </div>
          </div>
          <nav className="sidebar-nav">
            <a className="sidebar-item" href="/">
              <span className="sidebar-icon">⌂</span>
              <span>Home</span>
            </a>
            {primaryNav.map((item) => {
              const active = location.pathname.startsWith(item.to);
              return (
                <NavLink key={item.to} to={item.to} className={`sidebar-item ${active ? "sidebar-item-active" : ""}`}>
                  <span className="sidebar-icon">{item.icon}</span>
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
            {secondaryNav.map((item) => (
              <div key={item.label} className="sidebar-item sidebar-muted">
                <span className="sidebar-icon">{item.icon}</span>
                <span>{item.label}</span>
              </div>
            ))}
          </nav>
          <div className="sidebar-footer">
            <div className="sidebar-item sidebar-muted"><span className="sidebar-icon">●</span><span>My profile</span></div>
            <div className="sidebar-item sidebar-muted"><span className="sidebar-icon">◌</span><span>Notifications</span></div>
          </div>
        </aside>
        <main className="content-main">
          <ErrorBoundary>
            <Routes>
              <Route path="/" element={<AdminConsole />} />
              <Route path="/admin" element={<AdminConsole />} />
              <Route path="/user/:id" element={<UserDashboard />} />
            </Routes>
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
