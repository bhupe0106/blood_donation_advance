import { Droplets } from "lucide-react";
import Link from "next/link";

import { cn } from "@/lib/utils";

export function Brand({ compact = false, className }: { compact?: boolean; className?: string }) {
  return (
    <Link href="/" className={cn("group inline-flex items-center gap-2.5", className)}>
      <span className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#DC2626] to-[#7F1D1D] text-white shadow-glow">
        <Droplets className="h-5 w-5" strokeWidth={2.4} />
        <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full border-2 border-background bg-[#16A34A]" />
      </span>
      {!compact ? (
        <span className="leading-tight">
          <span className="block text-[15px] font-bold tracking-tight">
            LifeLink <span className="text-[#DC2626]">AI</span>
          </span>
          <span className="block text-[10px] font-medium uppercase tracking-[0.18em] text-muted-foreground">
            Every drop connects
          </span>
        </span>
      ) : null}
    </Link>
  );
}
