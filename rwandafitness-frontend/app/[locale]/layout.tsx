import type {Metadata} from "next";
import type {ReactNode} from "react";
import Image from "next/image";
import {Geist, Geist_Mono} from "next/font/google";
import {NextIntlClientProvider, hasLocale} from "next-intl";
import {
  getMessages,
  getTranslations,
  setRequestLocale,
} from "next-intl/server";
import {notFound} from "next/navigation";

import "../globals.css";

import Navbar from "@/components/Navbar";
import Newsletter from "@/components/Newsletter";
import PageContainer from "@/components/PageContainer";

import {Link} from "@/i18n/navigation";
import {routing} from "@/i18n/routing";


const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});


type LocaleParams = {
  locale: string;
};

type LocaleLayoutProps = {
  children: ReactNode;
  params: Promise<LocaleParams>;
};

type MetadataProps = {
  params: Promise<LocaleParams>;
};


// =========================================================
// STATIC PARAMS
// =========================================================

export function generateStaticParams() {
  return routing.locales.map((locale) => ({
    locale,
  }));
}


// =========================================================
// METADATA
// =========================================================

export async function generateMetadata({
  params,
}: MetadataProps): Promise<Metadata> {
  const {locale} = await params;

  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }

  const t = await getTranslations({
    locale,
    namespace: "Metadata",
  });

  const siteUrl =
    process.env.NEXT_PUBLIC_SITE_URL ??
    "http://localhost:3000";

  const defaultImage = "/logo-rwandafitness-v8.png";

  return {
    metadataBase: new URL(siteUrl),

    title: {
      default: t("title"),
      template: `%s | ${t("title")}`,
    },

    description: t("description"),

    openGraph: {
      type: "website",
      siteName: "RwandaFitness",
      title: t("title"),
      description: t("description"),
      locale: locale === "rw" ? "rw_RW" : "en_RW",
      alternateLocale: [
        locale === "rw" ? "en_RW" : "rw_RW",
      ],
      images: [
        {
          url: defaultImage,
          alt: "RwandaFitness",
        },
      ],
    },

    twitter: {
      card: "summary_large_image",
      title: t("title"),
      description: t("description"),
      images: [defaultImage],
    },

    icons: {
      icon: [
        {
          url: "/favicon.ico",
        },
        {
          url: "/favicon-16x16.png",
          sizes: "16x16",
          type: "image/png",
        },
        {
          url: "/favicon-32x32.png",
          sizes: "32x32",
          type: "image/png",
        },
      ],

      apple: [
        {
          url: "/apple-touch-icon.png",
          sizes: "180x180",
          type: "image/png",
        },
      ],
    },

    manifest: "/site.webmanifest",
  };
}


// =========================================================
// LOCALE LAYOUT
// =========================================================

export default async function LocaleLayout({
  children,
  params,
}: LocaleLayoutProps) {
  const {locale} = await params;

  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }

  setRequestLocale(locale);

  const messages = await getMessages();
  const t = await getTranslations("Layout");

  const currentYear = new Date().getFullYear();

  return (
    <html
      lang={locale}
      className={`${geistSans.variable} ${geistMono.variable} antialiased`}
    >
      <body className="min-h-screen bg-[#F3FAF6] text-[#17251E]">
        <NextIntlClientProvider messages={messages}>
          <div className="flex min-h-screen flex-col">

            {/* ==========================================
                NAVBAR
            ========================================== */}

            <Navbar />


            {/* ==========================================
                MAIN CONTENT
            ========================================== */}

            <PageContainer>
              {children}
            </PageContainer>


            {/* ==========================================
                NEWSLETTER
            ========================================== */}

            <Newsletter />


            {/* ==========================================
                FOOTER
            ========================================== */}

            <footer className="border-t-2 border-[#00CFFF] bg-[#075C38] text-white">
              <div className="mx-auto grid w-full max-w-[1600px] gap-10 px-6 py-12 sm:grid-cols-2 sm:px-10 lg:grid-cols-[1.5fr_1fr_1fr] lg:px-12">

                {/* BRAND */}

                <div>
                  <Link
                    href="/"
                    aria-label="RwandaFitness"
                    className="inline-flex transition-opacity duration-300 hover:opacity-80"
                  >
                    <Image
                      src="/logo-rwandafitness-v8.png"
                      alt="RwandaFitness"
                      width={320}
                      height={100}
                      sizes="(max-width: 640px) 220px, 280px"
                      className="h-auto w-[220px] object-contain sm:w-[280px]"
                    />
                  </Link>

                  <p className="mt-5 text-lg font-extrabold italic text-[#FFD21A]">
                    Q.E.D. — {t("footer.qed")}
                  </p>

                  <p className="mt-3 max-w-sm text-sm leading-7 text-white/80">
                    {t("footer.description")}
                  </p>

                  <div className="mt-6 flex gap-1.5">
                    <span className="h-1 w-10 -skew-x-12 rounded-sm bg-[#00CFFF]" />
                    <span className="h-1 w-6 -skew-x-12 rounded-sm bg-[#FFD21A]" />
                    <span className="h-1 w-3 -skew-x-12 rounded-sm bg-white/70" />
                  </div>
                </div>

                {/* EXPLORE */}

                <nav aria-label={locale === "rw" ? "Shakisha" : "Explore"}>
                  <h2 className="mb-5 text-sm font-extrabold uppercase italic tracking-widest text-[#00CFFF]">
                    {locale === "rw" ? "Shakisha" : "Explore"}
                  </h2>

                  <div className="flex flex-col items-start gap-3">
                    {[
                      {
                        href: "/articles" as const,
                        label: t("footer.links.articles"),
                      },
                      {
                        href: "/videos" as const,
                        label: locale === "rw" ? "Amashusho" : "Videos",
                      },
                      {
                        href: "/coaches" as const,
                        label: t("footer.links.coaches"),
                      },
                      {
                        href: "/gyms" as const,
                        label: t("footer.links.gyms"),
                      },
                    ].map((item) => (
                      <Link
                        key={item.href}
                        href={item.href}
                        className="group inline-flex items-center gap-3 text-sm font-semibold text-white/90 transition-colors duration-300 hover:text-[#00CFFF]"
                      >
                        <span
                          aria-hidden="true"
                          className="h-1.5 w-1.5 -skew-x-12 bg-[#FFD21A] transition-transform duration-300 motion-safe:group-hover:translate-x-1"
                        />

                        {item.label}
                      </Link>
                    ))}
                  </div>
                </nav>

                {/* RWANDAFITNESS */}

                <nav aria-label="RwandaFitness">
                  <h2 className="mb-5 text-sm font-extrabold uppercase italic tracking-widest text-[#00CFFF]">
                    RwandaFitness
                  </h2>

                  <div className="flex flex-col items-start gap-3">
                    {[
                      {
                        href: "/about" as const,
                        label: t("footer.links.about"),
                      },
                      {
                        href: "/contact" as const,
                        label: locale === "rw" ? "Twandikire" : "Contact us",
                      },
                    ].map((item) => (
                      <Link
                        key={item.href}
                        href={item.href}
                        className="group inline-flex items-center gap-3 text-sm font-semibold text-white/90 transition-colors duration-300 hover:text-[#00CFFF]"
                      >
                        <span
                          aria-hidden="true"
                          className="h-1.5 w-1.5 -skew-x-12 bg-[#FFD21A] transition-transform duration-300 motion-safe:group-hover:translate-x-1"
                        />

                        {item.label}
                      </Link>
                    ))}
                  </div>
                </nav>
              </div>

              {/* COPYRIGHT */}

              <div className="border-t border-white/10 bg-[#003D24] px-6 py-5 text-center">
                <p className="text-xs tracking-wide text-white/75">
                  {t("footer.copyright", {
                    startYear: 2019,
                    currentYear,
                  })}
                </p>
              </div>
            </footer>

          </div>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}