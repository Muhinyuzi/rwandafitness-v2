"use client";

import type {ReactNode} from "react";
import {usePathname} from "@/i18n/navigation";

type PageContainerProps = {
  children: ReactNode;
};

export default function PageContainer({
  children,
}: PageContainerProps) {
  const pathname = usePathname();
  const isHomePage = pathname === "/";

  return (
    <main className="flex-1">
      <div
        className={
          isHomePage
            ? "mx-auto w-full max-w-[1440px] px-4 py-4 sm:px-6 lg:px-8"
            : "mx-auto w-full max-w-6xl px-6 py-6"
        }
      >
        {children}
      </div>
    </main>
  );
}