"use client";

import Image from "next/image";

import {Link} from "@/i18n/navigation";

type RwandaFitnessLogoProps = {
  onClick?: () => void;
};

export default function RwandaFitnessLogo({
  onClick,
}: RwandaFitnessLogoProps) {
  return (
    <Link
      href="/"
      onClick={onClick}
      aria-label="RwandaFitness - Accueil"
      className="group flex min-w-0 shrink-0 items-center"
    >
      <Image
        src="/logo-rwandafitness-v8.png"
        alt="RwandaFitness — Stronger • Better • Life"
        width={320}
        height={100}
        priority
        className="h-auto w-[180px] object-contain transition-transform duration-300 group-hover:scale-[1.03] sm:w-[220px] lg:w-[260px]"
      />
    </Link>
  );
}