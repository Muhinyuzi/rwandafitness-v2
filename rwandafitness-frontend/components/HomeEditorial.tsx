"use client";

import {useEffect, useState} from "react";
import {useLocale, useTranslations} from "next-intl";
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Pause,
  ArrowUpRight,
  Newspaper,
  Play,
  Video as VideoIcon,
} from "lucide-react";

import {Link} from "@/i18n/navigation";
import {API_URL} from "@/lib/api";

// =========================================================
// TYPES
// =========================================================

type Article = {
  id: number;
  title: string;
  slug: string;
  excerpt: string;
  cover_image_url: string | null;
  category: string;
  author_name: string;
  published_at: string;
};

type Video = {
  id: number;
  title: string;
  slug: string;
  description: string;
  video_url: string;
  thumbnail: string | null;
  language: "en" | "rw" | "all";
  is_published: boolean;
  created_at: string;
};

type Publication = {
  key: string;
  type: "article" | "video";
  title: string;
  slug: string;
  description: string;
  image: string | null;
  date: string;
};

type ApiResponse<T> = T[] | {results?: T[]};

// =========================================================
// HELPERS
// =========================================================

function extractResults<T>(data: ApiResponse<T>): T[] {
  if (Array.isArray(data)) return data;

  return Array.isArray(data.results) ? data.results : [];
}

async function fetchResults<T>(
  url: string,
  signal: AbortSignal,
): Promise<T[]> {
  const response = await fetch(url, {
    signal,
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }

  return extractResults<T>(await response.json());
}

function getYouTubeThumbnail(url: string): string | null {
  try {
    const parsed = new URL(url);
    const host = parsed.hostname.toLowerCase();

    let id: string | null = null;

    if (host === "youtu.be" || host === "www.youtu.be") {
      id = parsed.pathname.split("/").filter(Boolean)[0] || null;
    } else if (
      ["youtube.com", "www.youtube.com", "m.youtube.com"].includes(host)
    ) {
      if (parsed.pathname === "/watch") {
        id = parsed.searchParams.get("v");
      } else {
        const segments = parsed.pathname.split("/").filter(Boolean);

        if (["embed", "shorts", "live"].includes(segments[0])) {
          id = segments[1] || null;
        }
      }
    }

    return id
      ? `https://img.youtube.com/vi/${encodeURIComponent(id)}/hqdefault.jpg`
      : null;
  } catch {
    return null;
  }
}

function getImageUrl(image: string | null): string | null {
  if (!image) return null;

  if (/^https?:\/\//i.test(image)) return image;

  return `${API_URL.replace(/\/$/, "")}/${image.replace(/^\/+/, "")}`;
}

function truncateWords(text: string, maxWords: number): string {
  const words = text.trim().split(/\s+/);

  return words.length > maxWords
    ? `${words.slice(0, maxWords).join(" ")}…`
    : text.trim();
}

function getTimestamp(date: string): number {
  const timestamp = Date.parse(date);

  return Number.isFinite(timestamp) ? timestamp : 0;
}

function getPublicationHref(publication: Publication) {
  return publication.type === "video"
    ? `/videos/${publication.slug}`
    : `/articles/${publication.slug}`;
}

// =========================================================
// PUBLICATION IMAGE
// =========================================================

function PublicationImage({
  publication,
  className = "",
  eager = false,
}: {
  publication: Publication;
  className?: string;
  eager?: boolean;
}) {
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      key={`${publication.key}-${publication.image}`}
      src={publication.image || "/hero.png"}
      alt={publication.title}
      loading={eager ? "eager" : "lazy"}
      fetchPriority={eager ? "high" : "auto"}
      onError={(event) => {
        const image = event.currentTarget;

        if (image.dataset.fallback !== "true") {
          image.dataset.fallback = "true";
          image.src = "/hero.png";
        }
      }}
      className={`h-full w-full object-cover ${className}`}
    />
  );
}

// =========================================================
// ORIGINALS VIDEO CARD
// =========================================================

function OriginalVideoCard({
  video,
  single = false,
  watchLabel,
}: {
  video: Publication;
  single?: boolean;
  watchLabel: string;
}) {
  return (
    <Link
      href={getPublicationHref(video)}
      className={`group overflow-hidden rounded-xl border border-white/15 bg-white/5 transition-colors duration-300 hover:border-[#00CFFF]/60 ${
        single
          ? "grid items-center lg:grid-cols-2"
          : "flex h-full flex-col"
      }`}
    >
      {/* VIDEO THUMBNAIL */}

      <div className="relative aspect-video overflow-hidden bg-[#15553D]">
        <PublicationImage
          publication={video}
          className="transition-transform duration-700 group-hover:scale-105"
        />

        <div className="absolute inset-0 bg-black/20 transition-colors group-hover:bg-black/10" />

        <span
          aria-hidden="true"
          className={`absolute left-1/2 top-1/2 flex -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-white bg-[#FFD21A] text-[#003D24] shadow-lg transition-transform duration-300 group-hover:scale-110 ${
            single ? "h-16 w-16" : "h-12 w-12"
          }`}
        >
          <Play
            className={`ml-0.5 fill-current ${
              single ? "h-7 w-7" : "h-5 w-5"
            }`}
          />
        </span>
      </div>

      {/* VIDEO INFORMATION */}

      <div
        className={
          single
            ? "flex flex-col justify-center p-6 sm:p-8 lg:p-10"
            : "flex flex-1 flex-col p-5"
        }
      >
        <span className="text-[10px] font-extrabold uppercase tracking-widest text-[#00CFFF]">
          RwandaFitness Originals
        </span>

        <h3
          className={`mt-3 font-extrabold leading-snug tracking-tight text-white transition-colors group-hover:text-[#FFD21A] ${
            single
              ? "text-2xl sm:text-3xl lg:text-4xl"
              : "line-clamp-3 text-lg"
          }`}
        >
          {video.title}
        </h3>

        {video.description && (
          <p
            className={`mt-4 text-sm leading-7 text-white/75 ${
              single
                ? "line-clamp-5 sm:text-base"
                : "line-clamp-2"
            }`}
          >
            {video.description}
          </p>
        )}

        <div className={single ? "mt-7" : "mt-auto pt-5"}>
          <span
            className={`inline-flex items-center gap-3 text-sm font-extrabold ${
              single
                ? "rounded-lg bg-[#FFD21A] px-5 py-3 text-[#003D24] transition-colors group-hover:bg-white"
                : "text-[#FFD21A]"
            }`}
          >
            {watchLabel}

            <ArrowRight
              aria-hidden="true"
              className="h-4 w-4 transition-transform group-hover:translate-x-1"
            />
          </span>
        </div>
      </div>
    </Link>
  );
}

// =========================================================
// HOME EDITORIAL
// =========================================================

export default function HomeEditorial() {
  const locale = useLocale();
  const t = useTranslations("HomeEditorial");
  const home = useTranslations("HomePage");

  const [publications, setPublications] = useState<Publication[]>([]);
  const [videos, setVideos] = useState<Publication[]>([]);
  const [loading, setLoading] = useState(true);

  // =======================================================
  // LOAD CONTENT
  // =======================================================

  useEffect(() => {
    const controller = new AbortController();

    async function loadContent() {
      setLoading(true);
      setPublications([]);
      setVideos([]);

      try {
        const lang = encodeURIComponent(locale);

        const [articleResult, videoResult] =
          await Promise.allSettled([
            fetchResults<Article>(
              `${API_URL}/api/articles/?lang=${lang}`,
              controller.signal,
            ),
            fetchResults<Video>(
              `${API_URL}/api/videos/?lang=${lang}`,
              controller.signal,
            ),
          ]);

        if (controller.signal.aborted) return;

        const articleItems: Publication[] =
          articleResult.status === "fulfilled"
            ? articleResult.value.map((article) => ({
                key: `article-${article.id}`,
                type: "article",
                title: article.title,
                slug: article.slug,
                description: article.excerpt,
                image: getImageUrl(article.cover_image_url),
                date: article.published_at,
              }))
            : [];

        const videoItems: Publication[] =
          videoResult.status === "fulfilled"
            ? videoResult.value
                .filter((video) => video.is_published)
                .map((video) => ({
                  key: `video-${video.id}`,
                  type: "video",
                  title: video.title,
                  slug: video.slug,
                  description: video.description,
                  image:
                    getImageUrl(video.thumbnail) ||
                    getYouTubeThumbnail(video.video_url),
                  date: video.created_at,
                }))
            : [];

        videoItems.sort(
          (a, b) => getTimestamp(b.date) - getTimestamp(a.date),
        );

        const combined = [...articleItems, ...videoItems].sort(
          (a, b) => getTimestamp(b.date) - getTimestamp(a.date),
        );

        setPublications(combined);
        setVideos(videoItems);
      } catch (error) {
        if (!controller.signal.aborted) {
          console.error("Unable to load editorial content", error);
          setPublications([]);
          setVideos([]);
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    void loadContent();

    return () => controller.abort();
  }, [locale]);

  // =======================================================
  // DERIVED CONTENT
  // =======================================================

  const [storyIndex, setStoryIndex] = useState(0);
  const [updateIndex, setUpdateIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const [storyHover, setStoryHover] = useState(false);
  const [updateHover, setUpdateHover] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(true);
  const [visible, setVisible] = useState(true);
  const stories = publications.slice(0, 5);
  const updates = publications.slice(0, 7);
  const featured = stories[storyIndex % (stories.length || 1)];
  const latest = publications.slice(1, 5);
  const currentUpdate = updates[updateIndex % (updates.length || 1)];
  const rw = locale === "rw";
  const labels = {
    pause: rw ? "Hagarika" : "Pause animations",
    play: rw ? "Komeza" : "Resume animations",
    previous: rw ? "Ibanza" : "Previous story",
    next: rw ? "Ikurikira" : "Next story",
  };

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setReducedMotion(media.matches);
    const syncVisibility = () => setVisible(!document.hidden);
    sync();
    syncVisibility();
    media.addEventListener("change", sync);
    document.addEventListener("visibilitychange", syncVisibility);
    return () => {
      media.removeEventListener("change", sync);
      document.removeEventListener("visibilitychange", syncVisibility);
    };
  }, []);

  useEffect(() => {
    if (paused || storyHover || reducedMotion || !visible || stories.length < 2) return;
    const timer = window.setTimeout(() => setStoryIndex((i) => (i + 1) % stories.length), 7000);
    return () => window.clearTimeout(timer);
  }, [paused, storyHover, reducedMotion, visible, stories.length, storyIndex]);

  useEffect(() => {
    if (paused || updateHover || reducedMotion || !visible || updates.length < 2) return;
    const timer = window.setTimeout(() => setUpdateIndex((i) => (i + 1) % updates.length), 4000);
    return () => window.clearTimeout(timer);
  }, [paused, updateHover, reducedMotion, visible, updates.length, updateIndex]);

  function moveStory(step: number) {
    setStoryIndex((i) => (i + step + stories.length) % stories.length);
  }
  const originalVideos = videos.slice(0, 3);

    function formatDate(date: string) {
    const timestamp = getTimestamp(date);

    if (!timestamp) return "";

    const value = new Date(timestamp);

    if (locale === "rw") {
        const months = [
        "Mutarama",
        "Gashyantare",
        "Werurwe",
        "Mata",
        "Gicurasi",
        "Kamena",
        "Nyakanga",
        "Kanama",
        "Nzeri",
        "Ukwakira",
        "Ugushyingo",
        "Ukuboza",
        ];

        const parts = new Intl.DateTimeFormat("en-GB", {
        day: "numeric",
        month: "numeric",
        year: "numeric",
        timeZone: "Africa/Kigali",
        }).formatToParts(value);

        const day = parts.find((part) => part.type === "day")?.value;
        const month = parts.find((part) => part.type === "month")?.value;
        const year = parts.find((part) => part.type === "year")?.value;

        return `${Number(day)} ${months[Number(month) - 1]} ${year}`;
    }

    return new Intl.DateTimeFormat("en-US", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "Africa/Kigali",
    }).format(value);
    }

  return (
    <div className="space-y-6">

      {/* ==========================================
          LATEST UPDATES BAR
      ========================================== */}

      <div className="flex min-w-0 items-stretch overflow-hidden rounded-lg border border-[#00CFFF] bg-white">

        <span aria-label={t("latestUpdates")} className="flex shrink-0 items-center bg-[#00CFFF] px-3 py-3 text-[10px] font-extrabold uppercase italic tracking-wider text-white sm:px-5 sm:text-xs">
          <span className="sm:hidden">{rw ? "AMAKURU" : "NEWS"}</span>
          <span className="hidden sm:inline">{t("latestUpdates")}</span>
        </span>

        {currentUpdate ? (
          <div className="flex min-w-0 flex-1 items-center gap-1 px-2 sm:gap-2 sm:px-4"
            onMouseEnter={() => setUpdateHover(true)}
            onMouseLeave={() => setUpdateHover(false)}
            onFocus={() => setUpdateHover(true)}
            onBlur={() => setUpdateHover(false)}>
            <Link key={currentUpdate.key} href={getPublicationHref(currentUpdate)}
              className="rf-update-enter flex min-w-0 flex-1 items-center gap-1.5 py-3 text-xs font-semibold sm:gap-2 sm:text-sm text-[#003D24] hover:underline">
              {currentUpdate.type === "video" ? <Play className="h-4 w-4 shrink-0" /> : <Newspaper className="h-4 w-4 shrink-0" />}
              <span className="truncate">{truncateWords(currentUpdate.title, 12)}</span>
            </Link>
            {updates.length > 1 && <button type="button" onClick={() => setUpdateIndex((i) => (i + 1) % updates.length)} aria-label={labels.next} className="shrink-0 p-1.5 text-[#003D24] sm:p-2"><ChevronRight className="h-4 w-4" /></button>}
            {(updates.length > 1 || stories.length > 1) && !reducedMotion && <button type="button" onClick={() => setPaused((v) => !v)} aria-label={paused ? labels.play : labels.pause} className="shrink-0 p-1.5 text-[#003D24] sm:p-2">{paused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}</button>}
          </div>
        ) : (
          <span className="flex min-w-0 flex-1 items-center px-4 py-2 text-sm font-semibold text-[#003D24]">
            {loading ? t("loading") : home("hero.eyebrow")}
          </span>
        )}
      </div>

      {/* ==========================================
          EDITORIAL GRID
      ========================================== */}

      {loading ? (
        <div
          role="status"
          aria-label={t("loading")}
          className="grid gap-5 lg:grid-cols-[minmax(0,1.8fr)_minmax(0,1fr)]"
        >
          <div className="min-h-[360px] animate-pulse rounded-2xl bg-[#DCEDE2] lg:min-h-[480px]" />

          <div className="space-y-4 rounded-2xl border border-[#DCEDE2] bg-white p-5">
            {[1, 2, 3, 4].map((item) => (
              <div key={item} className="flex gap-3">
                <div className="h-20 w-28 shrink-0 animate-pulse rounded-lg bg-[#DCEDE2]" />

                <div className="flex-1 space-y-3 py-2">
                  <div className="h-3 w-1/3 animate-pulse rounded bg-[#DCEDE2]" />
                  <div className="h-4 w-full animate-pulse rounded bg-[#DCEDE2]" />
                  <div className="h-4 w-3/4 animate-pulse rounded bg-[#DCEDE2]" />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : featured ? (
        <section
          className={`grid items-stretch gap-5 ${
            latest.length > 0
              ? "lg:grid-cols-[minmax(0,1.8fr)_minmax(0,1fr)]"
              : "grid-cols-1"
          }`}
        >

          {/* ======================================
              MAIN STORY
          ====================================== */}

          <div className="relative min-w-0 overflow-hidden rounded-2xl"
            onMouseEnter={() => setStoryHover(true)} onMouseLeave={() => setStoryHover(false)}
            onFocusCapture={() => setStoryHover(true)} onBlurCapture={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget)) setStoryHover(false);
            }}>
          <Link
            href={getPublicationHref(featured)}
            className="group relative isolate flex h-full min-h-[380px] min-w-0 flex-col justify-end overflow-hidden rounded-2xl bg-[#003D24] text-white sm:min-h-[460px] lg:min-h-[500px]"
          >
            <div key={featured.key} className="rf-story-enter absolute inset-0 -z-20">
              <PublicationImage
                publication={featured}
                eager
                className={`rf-story-image ${paused || storyHover || !visible ? "rf-motion-paused" : ""}`}
              />
            </div>

            <div className="absolute inset-0 -z-10 bg-gradient-to-t from-black via-black/55 to-black/10" />

            <div className="absolute left-4 top-4 flex items-center gap-2 rounded-md bg-[#FFD21A] px-3 py-2 text-[10px] font-extrabold uppercase tracking-wider text-[#003D24] sm:left-5 sm:top-5 sm:text-xs">
              {featured.type === "video" ? (
                <VideoIcon className="h-4 w-4" />
              ) : (
                <Newspaper className="h-4 w-4" />
              )}

              {t("topStory")}
            </div>

            {featured.type === "video" && (
              <span
                aria-hidden="true"
                className="absolute left-1/2 top-1/2 flex h-12 w-12 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-white/90 bg-[#00CFFF] text-[#003D24] shadow-[0_0_30px_rgba(0,207,255,0.45)] transition-transform duration-300 motion-safe:group-hover:scale-110 sm:h-16 sm:w-16"
              >
                <Play className="ml-1 h-6 w-6 fill-current sm:h-7 sm:w-7" />
              </span>
            )}

            <div key={`text-${featured.key}`} className="rf-story-enter px-4 pb-14 pt-16 sm:p-8 sm:pb-16 sm:pt-20 lg:p-10 lg:pb-16 lg:pt-20">

              <div className="mb-3 flex flex-wrap items-center gap-3 text-xs font-bold uppercase tracking-wider">
                <span className="text-[#FFD21A]">
                  {t(featured.type)}
                </span>

                <span className="text-white/75">
                  {formatDate(featured.date)}
                </span>
              </div>

              <h1 title={featured.title} className="line-clamp-3 max-w-3xl break-words text-[25px] font-extrabold leading-tight tracking-tight sm:text-4xl lg:text-[42px]">
                {truncateWords(featured.title, 15)}
              </h1>

              {featured.description && (
                <p className="mt-3 line-clamp-2 max-w-2xl text-sm leading-5 text-white/85 sm:mt-4 sm:line-clamp-3 sm:text-base sm:leading-6">
                  {truncateWords(featured.description, 25)}
                </p>
              )}

              <span className="mt-4 inline-flex items-center gap-2 rounded-lg bg-[#FFD21A] px-4 py-2.5 text-sm font-extrabold sm:mt-6 sm:gap-3 sm:px-5 sm:py-3 text-[#003D24] transition-colors group-hover:bg-white">
                {featured.type === "video"
                  ? t("watchVideo")
                  : t("readArticle")}

                <ArrowRight className="h-4 w-4" />
              </span>
            </div>
          </Link>
            {stories.length > 1 && (
              <div className="absolute inset-x-0 bottom-2 z-10 flex items-center justify-center gap-2 sm:bottom-3 sm:gap-3">
                <button type="button" aria-label={labels.previous} onClick={() => moveStory(-1)} className="rounded-full bg-black/70 p-2 text-white hover:bg-[#003D24]"><ChevronLeft className="h-4 w-4" /></button>
                {stories.map((story, index) => (
                  <button key={story.key} type="button" aria-label={story.title} aria-current={story.key === featured.key ? "true" : undefined} onClick={() => setStoryIndex(index)} className="flex h-8 w-6 items-center justify-center">
                    <span className={`h-2 rounded-full transition-all ${story.key === featured.key ? "w-6 bg-[#00CFFF]" : "w-2 bg-white/80"}`} />
                  </button>
                ))}
                <button type="button" aria-label={labels.next} onClick={() => moveStory(1)} className="rounded-full bg-black/70 p-2 text-white hover:bg-[#003D24]"><ChevronRight className="h-4 w-4" /></button>
              </div>
            )}
          </div>

          {/* ======================================
              LATEST PUBLICATIONS
          ====================================== */}

          {latest.length > 0 && (
            <aside className="flex min-w-0 flex-col rounded-2xl border border-[#DCEDE2] bg-white p-4 shadow-sm sm:p-5">

              <div className="mb-2 flex items-center gap-3 border-b border-[#DCEDE2] pb-4">
                <span className="h-6 w-1.5 rounded-full bg-[#FFD21A]" />

                <h2 className="text-xl font-extrabold text-[#003D24]">
                  {t("latestPublications")}
                </h2>
              </div>

              <div className="flex flex-1 flex-col divide-y divide-[#DCEDE2]">

                {latest.map((publication) => (
                  <Link
                    key={publication.key}
                    href={getPublicationHref(publication)}
                    className="group flex flex-1 items-center gap-3 py-4 sm:gap-4"
                  >
                    <div className="relative h-[76px] w-[96px] shrink-0 overflow-hidden rounded-lg bg-[#E7F5ED] sm:h-[84px] sm:w-[112px] xl:w-[132px]">

                      <PublicationImage
                        publication={publication}
                        className="transition-transform duration-500 group-hover:scale-105"
                      />

                      {publication.type === "video" && (
                        <span className="absolute inset-0 flex items-center justify-center bg-black/20">
                          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#FFD21A] text-[#003D24]">
                            <Play className="ml-0.5 h-3.5 w-3.5 fill-current" />
                          </span>
                        </span>
                      )}
                    </div>

                    <div className="min-w-0 flex-1">
                      <span className="text-[10px] font-extrabold uppercase tracking-wider text-[#007D36]">
                        {t(publication.type)}
                      </span>

                      <h3 className="mt-1 line-clamp-3 break-words text-sm font-bold leading-5 text-[#003D24] transition-colors group-hover:text-[#007D36] sm:text-base">
                        {truncateWords(publication.title, 12)}
                      </h3>

                      <p className="mt-1.5 text-xs text-[#52665B]">
                        {formatDate(publication.date)}
                      </p>
                    </div>
                  </Link>
                ))}

              </div>

              <div className="flex flex-wrap gap-5 border-t border-[#DCEDE2] pt-4">
                <Link
                  href="/articles"
                  className="inline-flex items-center gap-1 text-sm font-bold text-[#007D36] hover:underline"
                >
                  {t("allArticles")}
                  <ArrowUpRight className="h-4 w-4" />
                </Link>

                <Link
                  href="/videos"
                  className="inline-flex items-center gap-1 text-sm font-bold text-[#007D36] hover:underline"
                >
                  {t("allVideos")}
                  <ArrowUpRight className="h-4 w-4" />
                </Link>
              </div>
            </aside>
          )}
        </section>
      ) : (

        /* ========================================
            FALLBACK HERO
        ======================================== */

        <section className="relative isolate flex min-h-[380px] items-end overflow-hidden rounded-2xl bg-[#003D24] text-white">

          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/hero.png"
            alt={home("hero.imageAlt")}
            className="absolute inset-0 -z-20 h-full w-full object-cover"
          />

          <div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#003D24]/95 to-black/25" />

          <div className="max-w-2xl p-6 sm:p-12">
            <span className="text-xs font-bold uppercase tracking-widest text-[#FFD21A]">
              {home("hero.eyebrow")}
            </span>

            <h1 className="mt-4 text-3xl font-extrabold sm:text-5xl">
              {home("hero.title")}
            </h1>

            <p className="mt-4 leading-7 text-white/85">
              {home("hero.description")}
            </p>

            <Link
              href="/coaches"
              className="mt-6 inline-flex rounded-lg bg-[#FFD21A] px-5 py-3 text-sm font-bold text-[#003D24]"
            >
              {home("hero.browseCoaches")}
            </Link>
          </div>
        </section>
      )}

      {/* ==========================================
          RWANDAFITNESS ORIGINALS
      ========================================== */}

      {originalVideos.length > 0 && (
        <section className="overflow-hidden rounded-2xl bg-[#003D24] p-5 text-white sm:p-7 lg:p-8">

          {/* SECTION HEADER */}

          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <span className="text-[11px] font-extrabold uppercase tracking-[0.2em] text-[#00CFFF]">
                RwandaFitness
              </span>

              <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-[#FFD21A]">
                ORIGINALS
              </h2>

              <p className="mt-2 text-sm leading-6 text-white/75">
                {t("originalsDescription")}
              </p>
            </div>

            <Link
              href="/videos"
              className="inline-flex items-center gap-2 text-sm font-bold text-[#FFD21A] hover:underline"
            >
              {t("allVideos")}
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          {/* ADAPTIVE VIDEO GRID */}

          <div
            className={`mt-6 grid items-stretch gap-5 ${
              originalVideos.length === 1
                ? "grid-cols-1"
                : originalVideos.length === 2
                  ? "grid-cols-1 sm:grid-cols-2"
                  : "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3"
            }`}
          >
            {originalVideos.map((video) => (
              <OriginalVideoCard
                key={video.key}
                video={video}
                single={originalVideos.length === 1}
                watchLabel={t("watchVideo")}
              />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
