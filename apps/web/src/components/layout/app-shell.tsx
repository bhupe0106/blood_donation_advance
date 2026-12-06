"use client";

import {
  BarChart3,
  Bell,
  Boxes,
  Building2,
  CalendarDays,
  HeartPulse,
  LayoutDashboard,
  LifeBuoy,
  LogOut,
  Menu,
  MessageSquare,
  Moon,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Tent,
  UserRoundCheck,
  UsersRound,
  X,
  Siren,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Brand } from "@/components/brand";
import { Avatar, Badge, Button } from "@/components/ui/primitives";
import { Dropdown, DropdownItem, DropdownSeparator } from "@/components/ui/dropdown";
import { useLogout, useUnreadCount } from "@/lib/hooks";
import { hasRole, useAuthStore, useCurrentUser } from "@/lib/store";
import { cn, titleCase } from "@/lib/utils";
import { useTheme } from "@/providers/theme-provider";

const STAFF = ["hospital_staff", "blood_bank_staff", "regional_admin", "super_admin"];
const ADMIN = ["regional_admin", "super_admin"];

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  roles?: string[];
}

const SECTIONS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "Overview",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/requests", label: "Blood requests", icon: HeartPulse },
      { href: "/appointments", label: "Appointments", icon: CalendarDays },
    ],
  },
  {
    title: "Network",
    items: [
      { href: "/facilities", label: "Facilities", icon: Building2 },
      { href: "/camps", label: "Donation camps", icon: Tent },
      { href: "/donors/me", label: "Donor profile", icon: UserRoundCheck, roles: ["donor"] },
      { href: "/donors", label: "Donor directory", icon: UsersRound, roles: STAFF },
      { href: "/inventory", label: "Blood inventory", icon: Boxes, roles: STAFF },
    ],
  },
  {
    title: "Coordination",
    items: [
      { href: "/assistant", label: "AI assistant", icon: Sparkles },
      { href: "/analytics", label: "Analytics", icon: BarChart3 },
      { href: "/messages", label: "Messages", icon: MessageSquare },
    ],
  },
  {
    title: "Account",
    items: [
      { href: "/notifications", label: "Notifications", icon: Bell },
      { href: "/support", label: "Support", icon: LifeBuoy },
      { href: "/admin", label: "Administration", icon: ShieldCheck, roles: ADMIN },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

function visible(item: NavItem, user: ReturnType<typeof useCurrentUser>) {
  return !item.roles || hasRole(user, ...item.roles);
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const user = useCurrentUser();
  const status = useAuthStore((state) => state.status);
  const { theme, toggleTheme } = useTheme();
  const logout = useLogout();
  const unread = useUnreadCount(status === "authenticated");
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (status === "guest") {
      const next = encodeURIComponent(pathname || "/dashboard");
      router.replace(`/login?next=${next}`);
    }
  }, [pathname, router, status]);

  if (status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="h-10 w-10 animate-spin rounded-full border-2 border-muted border-t-[#DC2626]" />
          <p className="text-sm text-muted-foreground">Connecting to LifeLink AI…</p>
        </div>
      </div>
    );
  }

  if (!user) return null;

  const canRequest = hasRole(user, "patient", "volunteer", ...STAFF);
  const unreadCount = unread.data?.unread ?? 0;

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between px-5 py-5">
        <Brand />
        <button className="lg:hidden" onClick={() => setMobileOpen(false)} aria-label="Close navigation">
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-6 overflow-y-auto px-3 pb-4 scrollbar-thin">
        {SECTIONS.map((section) => {
          const items = section.items.filter((item) => visible(item, user));
          if (!items.length) return null;
          return (
            <div key={section.title}>
              <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-muted-foreground">
                {section.title}
              </p>
              <div className="space-y-0.5">
                {items.map((item) => {
                  const active = pathname === item.href || (item.href !== "/dashboard" && pathname.startsWith(`${item.href}/`));
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={cn(
                        "group flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition",
                        active
                          ? "bg-[#DC2626]/10 text-[#B91C1C] dark:bg-[#DC2626]/15 dark:text-red-300"
                          : "text-muted-foreground hover:bg-muted hover:text-foreground",
                      )}
                    >
                      <Icon className={cn("h-4 w-4", active ? "text-[#DC2626]" : "text-muted-foreground group-hover:text-foreground")} />
                      {item.label}
                      {item.href === "/notifications" && unreadCount > 0 ? (
                        <span className="ml-auto rounded-full bg-[#DC2626] px-1.5 py-0.5 text-[10px] font-bold text-white">
                          {unreadCount > 99 ? "99+" : unreadCount}
                        </span>
                      ) : null}
                    </Link>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      <div className="border-t p-3">
        {canRequest ? (
          <Button
            className="mb-2 w-full bg-gradient-to-r from-[#DC2626] to-[#991B1B]"
            onClick={() => router.push("/requests/new?emergency=1")}
          >
            <Siren className="h-4 w-4" /> Emergency SOS
          </Button>
        ) : null}
        <p className="px-2 text-[10px] leading-relaxed text-muted-foreground">
          LifeLink AI coordinates donations. It is not a medical service or emergency dispatch.
        </p>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[268px] border-r bg-card/80 backdrop-blur lg:block">
        {sidebar}
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            className="absolute inset-0 bg-navy/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation overlay"
          />
          <div className="absolute inset-y-0 left-0 w-[290px] border-r bg-card shadow-premium">{sidebar}</div>
        </div>
      ) : null}

      <div className="lg:pl-[268px]">
        <header className="sticky top-0 z-30 border-b bg-background/80 backdrop-blur">
          <div className="flex h-16 items-center gap-3 px-4 md:px-8">
            <button
              className="rounded-lg p-2 hover:bg-muted lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="hidden items-center gap-2 text-sm text-muted-foreground md:flex">
              <span className="inline-flex h-2 w-2 rounded-full bg-[#16A34A]" />
              Live coordination workspace
            </div>

            <div className="ml-auto flex items-center gap-1.5">
              <Badge tone="slate" className="hidden capitalize sm:inline-flex">
                {titleCase(user.primary_role)}
              </Badge>
              <button
                onClick={toggleTheme}
                className="rounded-xl p-2.5 text-muted-foreground transition hover:bg-muted hover:text-foreground"
                aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              >
                {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </button>
              <Link
                href="/notifications"
                className="relative rounded-xl p-2.5 text-muted-foreground transition hover:bg-muted hover:text-foreground"
                aria-label={`Notifications${unreadCount ? `, ${unreadCount} unread` : ""}`}
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 ? (
                  <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#DC2626] px-1 text-[9px] font-bold text-white">
                    {unreadCount > 9 ? "9+" : unreadCount}
                  </span>
                ) : null}
              </Link>
              <Dropdown
                trigger={
                  <button className="ml-1 flex items-center gap-2 rounded-xl border bg-card py-1.5 pl-1.5 pr-3 text-left transition hover:bg-muted">
                    <Avatar name={user.full_name} className="h-7 w-7" />
                    <span className="hidden leading-tight sm:block">
                      <span className="block max-w-[130px] truncate text-xs font-semibold">{user.full_name}</span>
                      <span className="block text-[10px] text-muted-foreground">{user.email}</span>
                    </span>
                  </button>
                }
              >
                <div className="px-3 py-2">
                  <p className="text-sm font-semibold">{user.full_name}</p>
                  <p className="truncate text-xs text-muted-foreground">{user.email}</p>
                </div>
                <DropdownSeparator />
                <DropdownItem onClick={() => router.push("/settings")}>
                  <Settings className="h-4 w-4" /> Account settings
                </DropdownItem>
                <DropdownItem onClick={() => router.push("/donors/me")}>
                  <UserRoundCheck className="h-4 w-4" /> Donor profile
                </DropdownItem>
                <DropdownSeparator />
                <DropdownItem tone="danger" onClick={() => logout.mutate()}>
                  <LogOut className="h-4 w-4" /> Sign out
                </DropdownItem>
              </Dropdown>
            </div>
          </div>

          {!user.is_email_verified ? (
            <div className="border-t border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100 md:px-8">
              Verify your email to create requests and receive contact invitations.{" "}
              <Link href="/settings" className="font-semibold underline">
                Verify now
              </Link>
            </div>
          ) : null}
        </header>

        <main className="mx-auto w-full max-w-[1420px] px-4 py-6 md:px-8 md:py-8">{children}</main>

        <footer className="mx-auto w-full max-w-[1420px] px-4 pb-8 text-xs text-muted-foreground md:px-8">
          <div className="flex flex-col gap-2 border-t pt-5 sm:flex-row sm:items-center sm:justify-between">
            <p>
              © {new Date().getFullYear()} LifeLink AI · Coordination only, not medical advice. In an emergency call your
              local emergency number.
            </p>
            <div className="flex gap-4">
              <Link href="/support" className="hover:text-foreground">
                Support
              </Link>
              <a href="http://localhost:8000/api/docs/" target="_blank" rel="noreferrer" className="hover:text-foreground">
                API docs
              </a>
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
}
