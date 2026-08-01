import type { ReactNode } from "react";
import { AppShell } from "@/components/app/AppShell";

export default function TeacherLayout({ children }: { children: ReactNode }) {
  return <AppShell requireAuth teacherOnly>{children}</AppShell>;
}
