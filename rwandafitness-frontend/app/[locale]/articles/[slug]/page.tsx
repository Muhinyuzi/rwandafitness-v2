
"use client";

import {useEffect, useMemo, useState} from "react";
import {useLocale, useTranslations} from "next-intl";
import {useParams} from "next/navigation";
import {Link} from "@/i18n/navigation";
import {API_URL} from "@/lib/api";

type Article = {
  id: number;
  title: string;
  slug: string;
  excerpt: string;
  content: string;
  cover_image_url: string | null;
  category: string;
  author_name: string;
  published_at: string | null;
};

type ArticleVideo = {
  id: number;
  title: string;
  slug: string;
  description: string;
  video_url: string;
  language: "en" | "rw" | "all";
  thumbnail: string | null;
};

type PaginatedVideos = {
  results: ArticleVideo[];
};

type CoverOrientation = "portrait" | "landscape" | "square";

type CoverDimensions = {
  url: string;
  width: number;
  height: number;
  orientation: CoverOrientation;
};

function isPaginatedVideos(value: unknown): value is PaginatedVideos {
  return Boolean(
    value &&
      typeof value === "object" &&
      Array.isArray((value as Record<string, unknown>).results),
  );
}

function getYouTubeId(url: string): string | null {
  try {
    const parsed = new URL(url);
    const host = parsed.hostname.toLowerCase();

    if (host === "youtu.be" || host === "www.youtu.be") {
      return parsed.pathname.replace(/^\/+/, "").split("/")[0] || null;
    }

    if (["youtube.com", "www.youtube.com", "m.youtube.com"].includes(host)) {
      if (parsed.pathname === "/watch") {
        return parsed.searchParams.get("v");
      }

      if (
        parsed.pathname.startsWith("/embed/") ||
        parsed.pathname.startsWith("/shorts/")
      ) {
        return parsed.pathname.split("/")[2] || null;
      }
    }

    return null;
  } catch {
    return null;
  }
}

function getYouTubeThumbnail(url: string): string | null {
  const id = getYouTubeId(url);

  return id
    ? `https://img.youtube.com/vi/${id}/hqdefault.jpg`
    : null;
}

// =========================================================
// NORMALIZE ARTICLE CONTENT
// =========================================================

// HTML must be sanitized on the backend before rendering.

function normalizeArticleContent(html: string): string {
  const backendUrl = API_URL.replace(/\/+$/, "");

  return html
    .replace(
      /(<img\b[^>]*\bsrc=["'])\/?media\//gi,
      `$1${backendUrl}/media/`,
    )
    .replace(
      /(<img\b[^>]*\bsrc=["'])(?!https?:\/\/|\/\/|\/|data:|blob:|#)/gi,
      `$1${backendUrl}/`,
    );
}

// =========================================================
// IMAGE ORIENTATION
// =========================================================

function getCoverOrientation(
  width: number,
  height: number,
): CoverOrientation {
  const ratio = width / height;

  if (ratio > 1.15) {
    return "landscape";
  }

  if (ratio < 0.85) {
    return "portrait";
  }

  return "square";
}

export default function ArticleDetailPage() {
  const params = useParams<{slug: string}>();
  const slug = params.slug;

  const t = useTranslations("ArticleDetailPage");
  const locale = useLocale();

  const [article, setArticle] = useState<Article | null>(null);
  const [videos, setVideos] = useState<ArticleVideo[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [videosLoading, setVideosLoading] = useState(false);

  const [coverDimensions, setCoverDimensions] =
    useState<CoverDimensions | null>(null);

  const [failedCoverUrl, setFailedCoverUrl] =
    useState<string | null>(null);

  // =========================================================
  // LOAD ARTICLE
  // =========================================================

  useEffect(() => {
    const controller = new AbortController();

    async function loadArticle() {
      try {
        setLoading(true);
        setError("");
        setArticle(null);
        setCoverDimensions(null);
        setFailedCoverUrl(null);

        const response = await fetch(
          `${API_URL}/api/articles/${encodeURIComponent(slug)}/?lang=${locale}`,
          {
            signal: controller.signal,
            cache: "no-store",
          },
        );

        if (!response.ok) {
          throw new Error(
            response.status === 404
              ? "ARTICLE_NOT_FOUND"
              : "ARTICLE_LOAD_FAILED",
          );
        }

        const data: Article = await response.json();

        if (!controller.signal.aborted) {
          setArticle(data);
        }
      } catch (caught) {
        if (
          caught instanceof Error &&
          caught.name === "AbortError"
        ) {
          return;
        }

        if (!controller.signal.aborted) {
          setError(
            t(
              caught instanceof Error &&
                caught.message === "ARTICLE_NOT_FOUND"
                ? "states.notFound"
                : "states.error",
            ),
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    void loadArticle();

    return () => controller.abort();
  }, [slug, locale, t]);

  // =========================================================
  // LOAD RELATED VIDEOS
  // =========================================================

  useEffect(() => {
    const articleId = article?.id;

    if (!articleId) {
      setVideos([]);
      setVideosLoading(false);
      return;
    }

    const controller = new AbortController();

    async function loadVideos() {
      try {
        setVideosLoading(true);
        setVideos([]);

        const response = await fetch(
          `${API_URL}/api/videos/?lang=${locale}&article=${articleId}`,
          {
            signal: controller.signal,
            cache: "no-store",
          },
        );

        if (!response.ok) {
          throw new Error("Unable to load article videos");
        }

        const data: unknown = await response.json();

        if (!controller.signal.aborted) {
          setVideos(
            Array.isArray(data)
              ? (data as ArticleVideo[])
              : isPaginatedVideos(data)
                ? data.results
                : [],
          );
        }
      } catch (caught) {
        if (
          caught instanceof Error &&
          caught.name === "AbortError"
        ) {
          return;
        }

        if (!controller.signal.aborted) {
          setVideos([]);
        }
      } finally {
        if (!controller.signal.aborted) {
          setVideosLoading(false);
        }
      }
    }

    void loadVideos();

    return () => controller.abort();
  }, [article?.id, locale]);

  // =========================================================
  // ARTICLE DATA
  // =========================================================

  const publishedDate = useMemo(() => {
    if (!article?.published_at) {
      return "";
    }

    const date = new Date(article.published_at);

    return Number.isNaN(date.getTime())
      ? ""
      : new Intl.DateTimeFormat(locale, {
          year: "numeric",
          month: "long",
          day: "numeric",
        }).format(date);
  }, [article?.published_at, locale]);

  const normalizedContent = useMemo(
    () => normalizeArticleContent(article?.content || ""),
    [article?.content],
  );

  // =========================================================
  // COVER LAYOUT
  // =========================================================

  const coverUrl = article?.cover_image_url || null;

  const currentCoverDimensions =
    coverDimensions?.url === coverUrl
      ? coverDimensions
      : null;

  const coverOrientation =
    currentCoverDimensions?.orientation || null;

  const isSideCover =
    coverOrientation === "portrait" ||
    coverOrientation === "square";

  const hasCover = Boolean(
    coverUrl && failedCoverUrl !== coverUrl,
  );

  // =========================================================
  // LOADING STATE
  // =========================================================

  if (loading) {
    return (
      <main
        className="min-h-screen bg-[#F3FAF6] px-4 py-8 sm:px-6"
        aria-busy="true"
      >
        <div className="mx-auto max-w-4xl animate-pulse">

          <div className="mb-6 h-4 w-32 rounded bg-emerald-100" />

          <div className="space-y-4 pb-6">
            <div className="h-7 w-28 rounded-full bg-emerald-100" />

            <div className="h-10 w-full rounded bg-emerald-100" />

            <div className="h-5 w-52 rounded bg-emerald-100" />
          </div>

          <div className="rounded-2xl border border-emerald-100 bg-white p-5 sm:p-8">
            <div className="grid gap-6 md:grid-cols-[280px_1fr]">

              <div className="mx-auto h-[300px] w-full max-w-[280px] rounded-xl bg-emerald-100" />

              <div className="space-y-5">
                <div className="h-7 w-full rounded bg-emerald-100" />
                <div className="h-7 w-3/4 rounded bg-emerald-50" />
                <div className="h-4 w-full rounded bg-emerald-50" />
                <div className="h-4 w-full rounded bg-emerald-50" />
                <div className="h-4 w-4/5 rounded bg-emerald-50" />
                <div className="h-24 rounded bg-emerald-50" />
              </div>

            </div>
          </div>

        </div>
      </main>
    );
  }

  // =========================================================
  // ERROR STATE
  // =========================================================

  if (error || !article) {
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
            {error || t("states.notFound")}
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

  // =========================================================
  // ARTICLE PAGE
  // =========================================================

  return (
    <main className="min-h-screen bg-[#F3FAF6] pb-16 text-[#17251E]">

      <article className="mx-auto max-w-4xl px-4 sm:px-6">

        {/* BACK NAVIGATION */}

        <div className="pb-5 pt-6 sm:pb-6 sm:pt-8">

          <Link
            href="/articles"
            className="inline-flex items-center text-sm font-semibold text-[#075C38] transition hover:underline"
          >
            {t("navigation.back")}
          </Link>

        </div>

        {/* ARTICLE HEADER */}

        <header className="pb-6 sm:pb-8">

          {article.category && (
            <span className="inline-flex rounded-full border border-[#D6E9DC] bg-[#E6F2EB] px-3.5 py-1.5 text-[11px] font-extrabold uppercase tracking-[0.14em] text-[#075C38]">
              {article.category}
            </span>
          )}

          <h1
            className={`break-words font-serif text-[28px] font-bold leading-[1.18] tracking-tight text-[#003D24] sm:text-[34px] lg:text-[40px] ${
              article.category ? "mt-4" : ""
            }`}
          >
            {article.title}
          </h1>

          <div
            aria-hidden="true"
            className="mt-4 h-[3px] w-14 rounded-full bg-[#FFD21A]"
          />

          {(article.author_name || publishedDate) && (
            <div className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-2 text-sm font-medium text-[#5C6E62]">

              {article.author_name && (
                <span className="font-semibold text-[#075C38]">
                  {t("article.by", {
                    author: article.author_name,
                  })}
                </span>
              )}

              {article.author_name && publishedDate && (
                <span
                  aria-hidden="true"
                  className="text-[#075C38]"
                >
                  •
                </span>
              )}

              {publishedDate && (
                <time dateTime={article.published_at ?? undefined}>
                  {publishedDate}
                </time>
              )}

            </div>
          )}

        </header>

        {/* ARTICLE BODY */}

        <section className="rounded-[24px] border border-[#DDEBE1] bg-white px-5 py-6 shadow-[0_8px_30px_rgba(0,61,36,0.04)] sm:px-8 sm:py-8 lg:px-10">

          <div className="flow-root">

            {/* ADAPTIVE FEATURED IMAGE */}

            {hasCover && coverUrl && (
              <figure
                className={
                  isSideCover
                    ? "mx-auto mb-6 w-full max-w-[280px] md:float-left md:mb-5 md:mr-8 md:w-[36%] md:max-w-[300px]"
                    : "mx-auto mb-7 flex w-full justify-center"
                }
              >
                <img
                  key={coverUrl}
                  src={coverUrl}
                  alt={article.title}
                  fetchPriority="high"
                  decoding="async"
                  width={currentCoverDimensions?.width}
                  height={currentCoverDimensions?.height}
                  onLoad={(event) => {
                    const image = event.currentTarget;

                    if (
                      image.naturalWidth > 0 &&
                      image.naturalHeight > 0
                    ) {
                      setCoverDimensions({
                        url: coverUrl,
                        width: image.naturalWidth,
                        height: image.naturalHeight,
                        orientation: getCoverOrientation(
                          image.naturalWidth,
                          image.naturalHeight,
                        ),
                      });
                    }
                  }}
                  onError={() => {
                    setFailedCoverUrl(coverUrl);
                  }}
                  className={
                    isSideCover
                      ? "mx-auto block h-auto max-h-[340px] w-auto max-w-full rounded-xl object-contain md:max-h-[450px]"
                      : "mx-auto block h-auto max-h-[300px] w-auto max-w-full rounded-xl object-contain sm:max-h-[420px]"
                  }
                />
              </figure>
            )}

            {/* ARTICLE EXCERPT */}

            {article.excerpt && (
              <p className="mb-6 font-serif text-xl font-semibold leading-relaxed text-[#075C38] sm:text-[22px]">
                {article.excerpt}
              </p>
            )}

            {/* RICH TEXT CONTENT */}

            <div
              className="article-content break-words text-[#26382D]"
              dangerouslySetInnerHTML={{
                __html: normalizedContent,
              }}
            />

          </div>

          {/* BOTTOM NAVIGATION */}

          <div className="mt-10 border-t border-emerald-100 pt-6">

            <Link
              href="/articles"
              className="inline-flex items-center text-sm font-bold text-[#075C38] hover:underline"
            >
              {t("navigation.back")}
            </Link>

          </div>

        </section>

      </article>

      {/* =====================================================
          RELATED VIDEOS
      ====================================================== */}

      {(videosLoading || videos.length > 0) && (
        <section className="mx-auto mt-10 max-w-4xl px-4 sm:mt-12 sm:px-6">

          <div className="rounded-[24px] border border-emerald-100 bg-white p-6 shadow-sm sm:p-8">

            <div className="flex flex-wrap items-end justify-between gap-4">

              <div>
                <span className="text-xs font-black uppercase tracking-[0.18em] text-[#007D36]">
                  RwandaFitness / Video
                </span>

                <h2 className="mt-3 font-serif text-2xl font-bold text-[#003D24] sm:text-3xl">
                  {t("videos.title")}
                </h2>

                <p className="mt-3 max-w-xl text-sm leading-7 text-[#5C6E62]">
                  {t("videos.description")}
                </p>
              </div>

              {videos.length > 0 && (
                <span className="rounded-full bg-[#F3FAF6] px-4 py-2 text-xs font-bold text-[#075C38]">
                  {t("videos.count", {
                    count: videos.length,
                  })}
                </span>
              )}

            </div>

            {videosLoading ? (
              <div className="mt-6 animate-pulse rounded-xl bg-[#F3FAF6] p-6 text-sm text-[#5C6E62]">
                {t("videos.loading")}
              </div>
            ) : (
              <div className="mt-6 grid gap-6 sm:grid-cols-2">

                {videos.map((video) => {
                  const thumbnail =
                    video.thumbnail ||
                    getYouTubeThumbnail(video.video_url);

                  return (
                    <Link
                      key={video.id}
                      href={`/videos/${video.slug}`}
                      className="group overflow-hidden rounded-[20px] border border-emerald-100 bg-white transition duration-300 hover:-translate-y-1 hover:shadow-lg"
                    >

                      <div className="relative aspect-video overflow-hidden bg-[#E6F2EB]">

                        {thumbnail ? (
                          <img
                            src={thumbnail}
                            alt={video.title}
                            loading="lazy"
                            className="h-full w-full object-cover transition duration-700 group-hover:scale-105"
                          />
                        ) : (
                          <div className="flex h-full w-full items-center justify-center px-5 text-center text-sm text-[#5C6E62]">
                            {t("videos.noThumbnail")}
                          </div>
                        )}

                        <div className="absolute inset-0 bg-[#003D24]/20 transition group-hover:bg-[#003D24]/35" />

                        <div className="absolute inset-0 flex items-center justify-center">

                          <span
                            className="flex h-14 w-14 items-center justify-center rounded-full bg-[#FFD21A] text-xl text-[#003D24] shadow-xl transition group-hover:scale-110"
                            aria-hidden="true"
                          >
                            ▶
                          </span>

                        </div>

                      </div>

                      <div className="p-5">

                        <h3 className="text-lg font-extrabold text-[#003D24]">
                          {video.title}
                        </h3>

                        {video.description && (
                          <p className="mt-2 line-clamp-2 text-sm leading-6 text-[#5C6E62]">
                            {video.description}
                          </p>
                        )}

                        <p className="mt-4 text-sm font-bold text-[#007D36]">
                          {t("videos.watch")} →
                        </p>

                      </div>

                    </Link>
                  );
                })}

              </div>
            )}

          </div>

        </section>
      )}

      {/* =====================================================
          CALL TO ACTION
      ====================================================== */}

      <section className="mx-auto mt-10 max-w-4xl px-4 sm:mt-12 sm:px-6">

        <div className="relative overflow-hidden rounded-[24px] bg-gradient-to-br from-[#075C38] to-[#003D24] px-6 py-10 text-center text-white shadow-lg sm:px-10 sm:py-12">

          <div className="pointer-events-none absolute -right-16 -top-24 h-64 w-64 rounded-full border-[35px] border-[#00CFFF]/15" />

          <div className="pointer-events-none absolute -bottom-24 -left-16 h-56 w-56 rounded-full bg-[#00CFFF]/10 blur-3xl" />

          <div className="relative">

            <p className="text-xs font-black uppercase tracking-[0.24em] text-[#FFD21A]">
              RwandaFitness
            </p>

            <h2 className="mx-auto mt-4 max-w-2xl font-serif text-2xl font-bold leading-tight sm:text-3xl">
              {t("cta.title")}
            </h2>

            <p className="mx-auto mt-4 max-w-2xl text-sm leading-7 text-white/80 sm:text-base">
              {t("cta.description")}
            </p>

            <div className="mt-7 flex flex-col justify-center gap-3 sm:flex-row">

              <Link
                href="/coaches"
                className="inline-flex min-h-12 items-center justify-center rounded-full bg-[#FFD21A] px-7 py-3 text-sm font-extrabold text-[#003D24] transition hover:-translate-y-0.5 hover:bg-[#FFE26A]"
              >
                {t("cta.exploreCoaches")} →
              </Link>

              <Link
                href="/gyms"
                className="inline-flex min-h-12 items-center justify-center rounded-full border border-white/35 bg-white/10 px-7 py-3 text-sm font-extrabold text-white transition hover:-translate-y-0.5 hover:bg-white/20"
              >
                {t("cta.discoverGyms")}
              </Link>

            </div>

          </div>

        </div>

      </section>

    </main>
  );
}
