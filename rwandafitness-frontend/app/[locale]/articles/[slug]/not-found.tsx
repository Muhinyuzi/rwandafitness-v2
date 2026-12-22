"use client";

import {useTranslations} from "next-intl";
import {Link} from "@/i18n/navigation";

export default function ArticleMessage() {
  const t = useTranslations("ArticleDetailPage");
    return (
      <main className="min-h-screen bg-[#F3FAF6] px-4 py-16 sm:px-6">

        <div className="mx-auto max-w-2xl rounded-[24px] border border-emerald-100 bg-white p-8 text-center shadow-sm sm:p-12">

          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-emerald-50 text-3xl text-[#075C38]">
            ✦
          </div>

          <p
            role="alert"
            className="mt-6 text-lg font-semibold text-[#17251E]"
          >
            {t("states.notFound")}
          </p>

          <Link
            href="/articles"
            className="mt-7 inline-flex rounded-full bg-[#075C38] px-6 py-3 text-sm font-bold text-white transition hover:bg-[#003D24]"
          >
            {t("navigation.back")}
          </Link>

        </div>
      </main>
    );
}
