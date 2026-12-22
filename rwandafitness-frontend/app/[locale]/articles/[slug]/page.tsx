import {cache} from "react";
import type {Metadata} from "next";
import {notFound} from "next/navigation";
import {API_URL} from "@/lib/api";
import {
  SITE_NAME, SITE_URL, cleanSeoText, generateSeoMetadata,
  getLocalizedUrl, getOgImageUrl, truncateSeoText, type SeoLocale,
} from "@/lib/seo";
import ArticleDetailClient, {type Article} from "./ArticleDetailClient";

type Props = {params: Promise<{locale: string; slug: string}>};

type ArticleResponse = Article & {
  // Optional mapping of published translations only. Never guess a translated slug.
  localized_slugs?: Partial<Record<SeoLocale, string>>;
};

const api = API_URL || SITE_URL;

function validSlug(value: unknown): value is string {
  return typeof value === "string" && !!value.trim() && value !== "." &&
    value !== ".." && !/[\\/?#]/.test(value);
}

function articlePath(slug: string) {
  return "/articles/" + encodeURIComponent(slug);
}

// React shares this fetch between metadata and the page for this request only.
const readArticle = cache(async (locale: string, slug: string) => {
  if (!["en", "rw"].includes(locale) || !validSlug(slug)) {
    notFound();
  }
  const url = new URL("/api/articles/" + encodeURIComponent(slug) + "/", api);
  url.searchParams.set("lang", locale);
  const response = await fetch(url, {cache: "no-store", signal: AbortSignal.timeout(12000)});
  if (response.status === 404) notFound();
  if (!response.ok) throw new Error("Article API status " + response.status);
  const data: ArticleResponse = await response.json();
  if (!data?.title || !validSlug(data.slug) || typeof data.content !== "string") {
    throw new Error("Invalid article response");
  }
  return data;
});

function describe(article: Article) {
  const text = cleanSeoText(article.excerpt || "") || article.content;
  return truncateSeoText(text.replace(/&nbsp;/gi, " ").replace(/&amp;/gi, "&")) ||
    cleanSeoText(article.title);
}

export async function generateMetadata({params}: Props): Promise<Metadata> {
  const {locale, slug} = await params;
  const a = await readArticle(locale, slug);
  const path = articlePath(a.slug);
  const otherSlug = a.localized_slugs?.[locale === "rw" ? "en" : "rw"];
  const localizedPaths = validSlug(otherSlug)
    ? locale === "rw"
      ? {rw: path, en: articlePath(otherSlug)}
      : {en: path, rw: articlePath(otherSlug)}
    : undefined;

  const metadata = generateSeoMetadata({
    locale, path, localizedPaths, title: a.title, description: describe(a),
    image: a.cover_image_url, type: "article",
  });

  // The shared helper otherwise reuses the same slug in both languages.
  if (!localizedPaths) {
    metadata.alternates = {canonical: getLocalizedUrl(locale, path)};
    if (metadata.openGraph) delete metadata.openGraph.alternateLocale;
  }
  const og = metadata.openGraph;
  if (og && "type" in og && og.type === "article" && a.published_at) {
    metadata.openGraph = {...og, publishedTime: a.published_at};
  }
  return metadata;
}

export default async function ArticleDetailPage({params}: Props) {
  const {locale, slug} = await params;
  const article = await readArticle(locale, slug);
  const url = getLocalizedUrl(locale, articlePath(article.slug));
  const author = article.author_name?.trim() || SITE_NAME;
  const schema = {
    "@context": "https://schema.org",
    "@type": "Article",
    mainEntityOfPage: url,
    headline: article.title,
    description: describe(article),
    inLanguage: locale,
    datePublished: article.published_at || undefined,
    image: article.cover_image_url ? getOgImageUrl(article.cover_image_url) : undefined,
    author: {"@type": author === SITE_NAME ? "Organization" : "Person", name: author},
    publisher: {"@type": "Organization", name: SITE_NAME, url: SITE_URL},
  };
  return (
    <>
      <script type="application/ld+json"
        dangerouslySetInnerHTML={{__html: JSON.stringify(schema).replace(/</g, "\\u003c")}}
      />
      <ArticleDetailClient key={url} article={article} />
    </>
  );
}
