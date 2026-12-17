import type {ReactNode} from "react";

import FitnessToolsNavbar from "@/features/fitness-tools/components/FitnessToolsNavbar";


// =========================================================
// TYPES
// =========================================================

interface FitnessToolsLayoutProps {
  children: ReactNode;
}


// =========================================================
// FITNESS TOOLS LAYOUT
// =========================================================

export default function FitnessToolsLayout({
  children,
}: FitnessToolsLayoutProps) {

  return (
    <div className="flex min-w-0 flex-1 flex-col bg-slate-50">

      <FitnessToolsNavbar/>

      {children}

    </div>
  );
}