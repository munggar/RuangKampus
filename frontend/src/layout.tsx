import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { AnimatePresence, motion, useIsPresent, useReducedMotion } from "motion/react";
import { GlassSurface } from "glassy-liquid/react";
import {
  IconBell as Bell, IconBuilding as Building2, IconCalendar as CalendarDays,
  IconCalendarCheck as CalendarCheck, IconClock as Clock3, IconChevronDown as ChevronDown,
  IconClipboardList as ClipboardList, IconFileSpreadsheet as FileSpreadsheet,
  IconLayoutDashboard as LayoutDashboard, IconLogout as LogOut, IconMoon as Moon, IconDots as Dots,
  IconSparkles as Sparkles, IconSun as Sun, IconUserCircle as UserRound,
} from "@tabler/icons-react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";
import { useAuth } from "./auth";
import { notificationApi } from "./api";
import type { AppNotification, AppRole } from "./types";
import { BrandLogo, initialsFromName, useToast } from "./ui";
import { LanguageSwitch, useLanguage } from "./i18n";

interface NavigationItem {
  label: string; shortLabel: string; path: string; icon: typeof LayoutDashboard; ai?: boolean;
}
function navigationFor(role: AppRole): NavigationItem[] {
  const base = role === "Student" ? "/student" : "/admin";
  return role === "Student" ? [
    { label: "Dashboard", shortLabel: "Home", path: base + "/dashboard", icon: LayoutDashboard },
    { label: "Rooms", shortLabel: "Rooms", path: base + "/rooms", icon: Building2 },
    { label: "AI Assistant", shortLabel: "AI", path: base + "/assistant", icon: Sparkles, ai: true },
    { label: "My bookings", shortLabel: "Bookings", path: base + "/reservations", icon: CalendarCheck },
    { label: "Profile", shortLabel: "Profile", path: base + "/profile", icon: UserRound },
  ] : [
    { label: "Dashboard", shortLabel: "Home", path: base + "/dashboard", icon: LayoutDashboard },
    { label: "Reservation requests", shortLabel: "Requests", path: base + "/reservations", icon: ClipboardList },
    { label: "Manage rooms", shortLabel: "Rooms", path: base + "/rooms", icon: Building2 },
    { label: "Profile", shortLabel: "Profile", path: base + "/profile", icon: UserRound },
  ];
}
function Brand() {
  return <BrandLogo variant="navigation" />;
}
function useTheme() {
  const [theme, setThemeState] = useState<"light" | "dark">(() => {
    const saved = typeof localStorage === "undefined" ? null : localStorage.getItem("rk-theme");
    return saved === "dark" ? "dark" : "light";
  });
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    if (typeof localStorage !== "undefined") localStorage.setItem("rk-theme", theme);
    window.dispatchEvent(new Event("rk-theme-change"));
  }, [theme]);
  useEffect(() => {
    const syncTheme = () => setThemeState(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
    const syncStorage = (event: StorageEvent) => {
      if (event.key === "rk-theme") setThemeState(event.newValue === "dark" ? "dark" : "light");
    };
    window.addEventListener("rk-theme-change", syncTheme);
    window.addEventListener("storage", syncStorage);
    return () => {
      window.removeEventListener("rk-theme-change", syncTheme);
      window.removeEventListener("storage", syncStorage);
    };
  }, []);
  return { theme, setTheme: setThemeState };
}
function CampusClock() {
  const { language } = useLanguage();
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const timeParts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Jakarta", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23",
  }).formatToParts(now);
  const timePart = (type: string) => timeParts.find((part) => part.type === type)?.value || "00";
  const time = timePart("hour") + ":" + timePart("minute") + ":" + timePart("second");
  const dateLocale = language === "en" ? "en-US" : "id-ID";
  const date = new Intl.DateTimeFormat(dateLocale, {
    timeZone: "Asia/Jakarta", weekday: "short", day: "2-digit", month: "short",
  }).format(now);
  return <div className="campus-clock" aria-label={"Waktu kampus WIB " + time}>
    <Clock3 size={17} aria-hidden="true" />
    <span><small>Waktu kampus · WIB · {date}</small><strong>{time}</strong></span>
  </div>;
}

function pageLabel(path: string, role: AppRole) {
  const root = role === "Student" ? "/student" : "/admin";
  if (/^\/student\/rooms\/[^/]+\/book$/.test(path)) return "Ajukan reservasi";
  if (path === "/admin/rooms/new") return "Tambah ruangan";
  if (/^\/admin\/rooms\/[^/]+\/edit$/.test(path)) return "Edit ruangan";
  if (/^\/(student|admin)\/rooms\/[^/]+$/.test(path)) return "Detail ruangan";
  if (path.includes("/reservations/") && path !== root + "/reservations") return "Detail reservasi";
  const items: Array<[string, string]> = [
    [root + "/dashboard", "Dashboard"], [root + "/rooms", "Ruang kampus"],
    [root + "/reservations", role === "Student" ? "Reservasi saya" : "Permohonan reservasi"],
    [root + "/notifications", "Notifikasi"], [root + "/profile", "Profil"],
    [root + "/availability", "Ketersediaan ruangan"],
    [root + "/alternatives", "Slot alternatif"], [root + "/schedules", "Jadwal ruang"], ["/admin/data-imports", "Impor data kampus"],
  ];
  return items.find(([route]) => path === route)?.[1] || "RuangKampus";
}
function Navigation({ items, mobile = false, theme = "light" }: { items: NavigationItem[]; mobile?: boolean; theme?: "light" | "dark" }) {
  const isStaff = items.some((item) => item.path === "/admin/dashboard");
  const [moreOpen, setMoreOpen] = useState(false);
  const location = useLocation();
  const prefersReducedMotion = useReducedMotion() ?? false;
  const indicatorTransition = prefersReducedMotion
    ? { duration: 0 }
    : { type: "spring" as const, stiffness: 450, damping: 36, mass: 0.9 };
  useEffect(() => { setMoreOpen(false); }, [location.pathname]);
  useEffect(() => {
    if (!moreOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === "Escape") setMoreOpen(false); };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [moreOpen]);
  const secondaryItems: NavigationItem[] = [
    { label: "Jadwal & pemeliharaan", shortLabel: "Jadwal", path: "/admin/schedules", icon: CalendarDays },
    { label: "Impor data kampus", shortLabel: "Impor", path: "/admin/data-imports", icon: FileSpreadsheet },
  ];
  const isSecondaryActive = secondaryItems.some((item) => location.pathname === item.path);
  const visibleItems = items;
  const links = <nav className={mobile ? "mobile-nav__items" : "sidebar-nav"} aria-label={mobile ? "Navigasi mobile" : "Navigasi utama"} data-item-count={visibleItems.length + (mobile && isStaff ? 1 : 0)}>
    {visibleItems.map((item) => {
      const Icon = item.icon;
      return <NavLink key={item.path} to={item.path} end={item.path.endsWith("/dashboard")}
        className={({ isActive }) => "nav-link" + (isActive ? " is-active" : "") + (item.ai ? " nav-link--ai" : "")} title={item.label}>
        {({ isActive }) => <>
          {isActive ? <motion.span
            className={mobile ? "nav-link__active-glass" : "nav-link__desktop-active-indicator"}
            layoutId={mobile
              ? `rk-${isStaff ? "staff" : "student"}-mobile-active`
              : `rk-${isStaff ? "staff" : "student"}-desktop-active`}
            transition={indicatorTransition}
            aria-hidden="true"
          /> : null}
          <motion.span
            className="nav-link__icon"
            animate={prefersReducedMotion ? { scale: 1 } : { scale: isActive && mobile && !item.ai ? 1.1 : 1 }}
            transition={indicatorTransition}
          ><Icon size={mobile ? 21 : 18} strokeWidth={1.8} /></motion.span>
          <span className="nav-link__label">{mobile ? item.shortLabel : item.label}</span>
        </>}
      </NavLink>;
    })}
    {mobile && isStaff ? <div className="mobile-nav__more">
      <motion.button type="button" className={"nav-link" + ((moreOpen || isSecondaryActive) ? " is-active" : "")} aria-expanded={moreOpen} aria-controls="staff-mobile-more-menu" onClick={() => setMoreOpen((open) => !open)} whileTap={prefersReducedMotion ? undefined : { scale: 0.96 }} transition={indicatorTransition}>
        {(moreOpen || isSecondaryActive) ? <motion.span className="nav-link__active-glass" layoutId="rk-staff-mobile-active" transition={indicatorTransition} aria-hidden="true" /> : null}
        <span className="nav-link__icon"><Dots size={21} strokeWidth={1.8} /></span><span className="nav-link__label">Lainnya</span>
      </motion.button>
      <AnimatePresence initial={false}>{moreOpen ? <motion.div className="mobile-nav__more-menu" id="staff-mobile-more-menu"
        initial={prefersReducedMotion ? false : { opacity: 0, y: 8, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, y: 4, scale: 0.99 }}
        transition={{ duration: prefersReducedMotion ? 0 : 0.18, ease: [0.16, 1, 0.3, 1] }}
      >
        {secondaryItems.map((item) => { const Icon = item.icon; return <NavLink key={item.path} to={item.path} className="mobile-nav__more-link"><Icon size={17} /><span>{item.label}</span></NavLink>; })}
      </motion.div> : null}</AnimatePresence>
    </div> : null}
  </nav>;
  return mobile ? <GlassSurface className="mobile-nav__surface" radius="capsule" material="regular" appearance={theme} blur={10} refraction={22} bezel={14} specular={0.9} dispersion={0.08} interactive>{links}</GlassSurface> : links;
}

function useUnreadNotificationCount(onNewNotification: (item: AppNotification) => void) {
  const [unreadCount, setUnreadCount] = useState(0);
  const knownIds = useRef<Set<string> | null>(null);
  const onNewRef = useRef(onNewNotification);
  useEffect(() => { onNewRef.current = onNewNotification; }, [onNewNotification]);

  useEffect(() => {
    let active = true;
    const refresh = () => {
      void notificationApi.list(new URLSearchParams({
        unreadOnly: "true",
        page: "1",
        limit: "10",
      })).then((result) => {
        if (!active) return;
        const unread = result.items.filter((item) => !item.read_at);
        const ids = unread.map((item) => item.id);
        if (knownIds.current) {
          const newItems = unread.filter((item) => !knownIds.current?.has(item.id));
          newItems.slice(-3).reverse().forEach((item) => onNewRef.current(item));
          knownIds.current = new Set([...knownIds.current, ...ids].slice(-500));
        } else {
          knownIds.current = new Set(ids);
        }
        setUnreadCount(result.meta?.total ?? unread.length);
      }).catch(() => {
        // Preserve the last known count when the API is temporarily unavailable.
      });
    };
    const refreshWhenVisible = () => {
      if (document.visibilityState === "visible") refresh();
    };

    refresh();
    const interval = window.setInterval(refresh, 30_000);
    window.addEventListener("focus", refresh);
    window.addEventListener("rk-notifications-updated", refresh);
    document.addEventListener("visibilitychange", refreshWhenVisible);

    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("rk-notifications-updated", refresh);
      document.removeEventListener("visibilitychange", refreshWhenVisible);
    };
  }, []);

  return unreadCount;
}

function AccountDropdown({ id, root, onClose, onLogout, theme, onToggleTheme }: {
  id: string;
  root: string;
  onClose: () => void;
  onLogout: () => void;
  theme: "light" | "dark";
  onToggleTheme: () => void;
}) {
  const isPresent = useIsPresent();
  const prefersReducedMotion = useReducedMotion() ?? false;
  return <motion.div
    id={id}
    className="account-dropdown"
    role="dialog"
    aria-label="Pengaturan akun"
    aria-hidden={!isPresent}
    inert={!isPresent}
    initial={prefersReducedMotion ? false : { opacity: 0, y: -5, scale: 0.985 }}
    animate={{ opacity: 1, y: 0, scale: 1 }}
    exit={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, y: -3, scale: 0.99 }}
    transition={{ duration: prefersReducedMotion ? 0 : 0.16, ease: [0.16, 1, 0.3, 1] }}
  >
    <Link className="account-dropdown__profile" to={root + "/profile"} onClick={onClose}><UserRound size={16} aria-hidden="true" />Profil akun</Link>
    <div className="account-dropdown__section">
      <span className="account-dropdown__label">Bahasa / Language</span>
      <LanguageSwitch className="language-switch--account" />
    </div>
    <div className="account-dropdown__section">
      <span className="account-dropdown__label">Tema tampilan</span>
      <button className="account-dropdown__theme" type="button" onClick={onToggleTheme} aria-pressed={theme === "dark"}>
        {theme === "dark" ? <Sun size={17} aria-hidden="true" /> : <Moon size={17} aria-hidden="true" />}
        <span>{theme === "dark" ? "Mode terang" : "Mode gelap"}</span>
        <span className={"theme-switch" + (theme === "dark" ? " is-on" : "")} aria-hidden="true"><i /></span>
      </button>
    </div>
    <button className="account-dropdown__logout" type="button" onClick={() => { onClose(); onLogout(); }}><LogOut size={15} aria-hidden="true" />Keluar</button>
  </motion.div>;
}

export function AppShell({ role }: { role: AppRole }) {
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const prefersReducedMotion = useReducedMotion() ?? false;
  const items = useMemo(() => navigationFor(role), [role]);
  const [menuOpen, setMenuOpen] = useState(false);
  const accountMenuRef = useRef<HTMLDivElement>(null);
  const accountTriggerRef = useRef<HTMLButtonElement>(null);
  const name = user?.name || (role === "Student" ? "Mahasiswa" : "Administrator");
  const initials = initialsFromName(name);
  const root = role === "Student" ? "/student" : "/admin";
  const { notify } = useToast();
  const onNewNotification = useCallback((item: AppNotification) => {
    notify(item.message, {
      title: item.title,
      tone: "info",
      duration: 8000,
      action: { label: "Buka notifikasi", onClick: () => navigate(root + "/notifications") },
    });
  }, [navigate, notify, root]);
  const unreadCount = useUnreadNotificationCount(onNewNotification);

  useEffect(() => {
    if (!menuOpen) return;
    const closeOnOutside = (event: PointerEvent) => {
      if (event.target instanceof Node && !accountMenuRef.current?.contains(event.target)) setMenuOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMenuOpen(false);
        accountTriggerRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", closeOnOutside);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutside);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [menuOpen]);

  async function handleLogout() {
    try { await logout(); } finally { navigate("/login", { replace: true }); }
  }

  return <div className={"app-shell" + (role === "Staff Sekretariat" ? " app-shell--admin" : " app-shell--student")}>
    <a className="skip-link" href="#main-content">Lewati ke konten utama</a>
    <aside className="desktop-sidebar">
      <Link className="brand-link" to={root + "/dashboard"}><Brand /></Link>
      <p className="sidebar-caption">{role === "Student" ? "STUDENT WORKSPACE" : "STAFF SEKRETARIAT WORKSPACE"}</p>
      <Navigation items={items} theme={theme} />
      {role === "Staff Sekretariat" ? <><Link className="sidebar-secondary-link" to="/admin/schedules"><CalendarDays size={17} />Jadwal & pemeliharaan</Link><Link className="sidebar-secondary-link" to="/admin/data-imports"><FileSpreadsheet size={17} />Impor data kampus</Link></> : null}
      <div className="sidebar-footer"><span className="online-dot" />RuangKampus <span>Web</span></div>
    </aside>
    <div className="app-main">
      <header className="topbar">
        <Link className="mobile-brand" to={root + "/dashboard"}><Brand /></Link>
        <div className="topbar-page"><span>{role === "Student" ? "STUDENT PORTAL" : "ADMINISTRATION"}</span><strong>{pageLabel(location.pathname, role)}</strong></div>
        <div className="topbar-actions">
          <Link
            className="icon-button notification-link"
            to={root + "/notifications"}
            aria-label={unreadCount > 0 ? `Notifikasi, ${unreadCount} belum dibaca` : "Buka notifikasi"}
            title={unreadCount > 0 ? `${unreadCount} notifikasi belum dibaca` : "Notifikasi"}
          >
            <Bell size={18} />
            {unreadCount > 0 ? <span className="notification-badge" aria-hidden="true">{unreadCount > 99 ? "99+" : unreadCount}</span> : null}
          </Link>
          <div className="account-menu" ref={accountMenuRef}>
            <button ref={accountTriggerRef} className="account-trigger" type="button" onClick={() => setMenuOpen(!menuOpen)} aria-expanded={menuOpen} aria-controls="account-menu-dropdown">
              <span className="avatar">{initials}</span><span className="account-trigger__name"><b>{name}</b><small>{role === "Student" ? "Mahasiswa" : "Staff Sekretariat"}</small></span><ChevronDown size={15} />
            </button>
            <AnimatePresence initial={false}>
              {menuOpen ? <AccountDropdown id="account-menu-dropdown" root={root} theme={theme} onToggleTheme={() => setTheme(theme === "dark" ? "light" : "dark")} onClose={() => setMenuOpen(false)} onLogout={() => { void handleLogout(); }} /> : null}
            </AnimatePresence>
          </div>
        </div>
      </header>
      <main id="main-content" className="main-content" tabIndex={-1}>
        <AnimatePresence mode={prefersReducedMotion ? "sync" : "wait"} initial={false}>
          <motion.div
            key={location.pathname}
            className="route-transition"
            initial={prefersReducedMotion ? false : { opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, y: -3 }}
            transition={{ duration: prefersReducedMotion ? 0 : 0.16, ease: [0.16, 1, 0.3, 1] }}
          >
            <Outlet />
          </motion.div>
        </AnimatePresence>
      </main>
      <footer className="desktop-footer">© {new Date().getFullYear()} RuangKampus · Campus facilities</footer>
    </div>
    <div className="mobile-nav-shell"><Navigation items={items} mobile theme={theme} /></div>
  </div>;
}

export function PageTitle({ eyebrow, title, description, action }: { eyebrow?: string; title: string; description?: string; action?: ReactNode }) {
  return <header className="page-title"><div>{eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}<h1>{title}</h1>{description ? <p className="page-description">{description}</p> : null}</div>{action ? <div className="page-title__action">{action}</div> : null}</header>;
}
