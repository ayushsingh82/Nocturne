import type { Metadata } from "next";
import { NocProvider } from "@/components/app/NocContext";
import { Shell } from "@/components/app/Shell";

export const metadata: Metadata = { title: "Dashboard · Nocturne" };

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <NocProvider><Shell>{children}</Shell></NocProvider>;
}
