import type { Metadata, Viewport } from "next";

import "./globals.css";
import { ServiceWorkerRegistration } from "@/components/service-worker";
import { AuthProvider } from "@/providers/auth-provider";
import { QueryProvider } from "@/providers/query-provider";
import { ThemeProvider } from "@/providers/theme-provider";
import { ToastProvider } from "@/providers/toast-provider";

export const metadata: Metadata = {
  title: {
    default: "LifeLink AI — Every Drop Connects a Life",
    template: "%s · LifeLink AI",
  },
  description:
    "LifeLink AI coordinates blood donation, verified emergency requests, donor matching, appointments, camps and inventory. It does not provide medical advice or emergency services.",
  applicationName: "LifeLink AI",
  manifest: "/manifest.webmanifest",
  icons: {
    icon: [{ url: "/icon.svg", type: "image/svg+xml" }],
    apple: [{ url: "/icon.svg", type: "image/svg+xml" }],
  },
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    {
      media: "(prefers-color-scheme: light)",
      color: "#F8FAFC",
    },
    {
      media: "(prefers-color-scheme: dark)",
      color: "#0F172A",
    },
  ],
};

const themeScript = `
(function () {
  try {
    var stored = localStorage.getItem('lifelink-theme');
    var dark = stored
      ? stored === 'dark'
      : window.matchMedia('(prefers-color-scheme: dark)').matches;

    if (dark) document.documentElement.classList.add('dark');
  } catch (e) {}
})();
`;

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      data-scroll-behavior="smooth"
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>

      <body className="min-h-screen font-sans antialiased">
        <ThemeProvider>
          <QueryProvider>
            <AuthProvider>
              <ToastProvider>
                {children}
                <ServiceWorkerRegistration />
              </ToastProvider>
            </AuthProvider>
          </QueryProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
