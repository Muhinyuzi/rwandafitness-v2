"use client";

import {
  useLocale,
  useTranslations,
} from "next-intl";
import {
  useEffect,
  useRef,
  useState,
} from "react";

import {
  Link,
  usePathname,
  useRouter,
} from "@/i18n/navigation";
import {API_URL} from "@/lib/api";
import RwandaFitnessLogo from "@/components/RwandaFitnessLogo";


type User = {
  id: number;
  email: string;
  username: string;
  full_name: string;
  phone: string;
  role: "client" | "coach" | "admin";
  is_active: boolean;
  created_at: string;
};


type SupportedLocale =
  | "en"
  | "rw";


type UnreadCountResponse = {
  count: number;
};


export default function Navbar() {
  const t = useTranslations(
    "Navbar",
  );

  const locale =
    useLocale() as SupportedLocale;

  const router =
    useRouter();

  const pathname =
    usePathname();

  const [
    token,
    setToken,
  ] = useState<string | null>(
    null,
  );

  const [
    user,
    setUser,
  ] = useState<User | null>(
    null,
  );

  const [
    loadingUser,
    setLoadingUser,
  ] = useState(true);

  const [
    loggingOut,
    setLoggingOut,
  ] = useState(false);

  const [
    mobileMenuOpen,
    setMobileMenuOpen,
  ] = useState(false);

  const [
    unreadNotifications,
    setUnreadNotifications,
  ] = useState(0);

  const [profileOpen, setProfileOpen] = useState(false);
  const profileRef = useRef<HTMLDivElement>(null);
  const profileButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!profileOpen) return;
    const outside = (event: PointerEvent) => {
      if (!profileRef.current?.contains(event.target as Node)) {
        setProfileOpen(false);
      }
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setProfileOpen(false);
        profileButtonRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [profileOpen]);

  // =========================================================
  // LOAD CURRENT USER
  // =========================================================

  useEffect(() => {
    let controller:
      | AbortController
      | null = null;

    const loadCurrentUser =
      async () => {
        controller?.abort();

        controller =
          new AbortController();

        const storedToken =
          localStorage.getItem(
            "token",
          );

        setToken(
          storedToken,
        );

        setLoadingUser(
          true,
        );

        setLoggingOut(
          false,
        );

        if (!storedToken) {
          setUser(null);

          setUnreadNotifications(
            0,
          );

          setLoadingUser(
            false,
          );

          return;
        }

        try {
          const response =
            await fetch(
              `${API_URL}/api/auth/me/`,
              {
                headers: {
                  Authorization:
                    `Token ${storedToken}`,
                },
                signal:
                  controller.signal,
                cache:
                  "no-store",
              },
            );

          if (
            response.status ===
              401 ||
            response.status ===
              403
          ) {
            localStorage.removeItem(
              "token",
            );

            sessionStorage.removeItem(
              "token",
            );

            setToken(null);
            setUser(null);

            setUnreadNotifications(
              0,
            );

            return;
          }

          if (!response.ok) {
            throw new Error(
              "Unable to load the current user.",
            );
          }

          const data: User =
            await response.json();

          if (
            !controller.signal
              .aborted
          ) {
            setToken(
              storedToken,
            );

            setUser(
              data,
            );
          }
        } catch (error) {
          if (
            error instanceof
              Error &&
            error.name ===
              "AbortError"
          ) {
            return;
          }

          localStorage.removeItem(
            "token",
          );

          sessionStorage.removeItem(
            "token",
          );

          setToken(null);
          setUser(null);

          setUnreadNotifications(
            0,
          );
        } finally {
          if (
            !controller.signal
              .aborted
          ) {
            setLoadingUser(
              false,
            );
          }
        }
      };

    const handleAuthChange =
      () => {
        void loadCurrentUser();
      };

    void loadCurrentUser();

    window.addEventListener(
      "auth-changed",
      handleAuthChange,
    );

    window.addEventListener(
      "storage",
      handleAuthChange,
    );

    return () => {
      controller?.abort();

      window.removeEventListener(
        "auth-changed",
        handleAuthChange,
      );

      window.removeEventListener(
        "storage",
        handleAuthChange,
      );
    };
  }, []);

  // =========================================================
  // LOAD UNREAD NOTIFICATIONS
  // =========================================================

  useEffect(() => {
    if (!token) {
      setUnreadNotifications(
        0,
      );

      return;
    }

    let controller:
      | AbortController
      | null = null;

    const loadUnreadNotifications =
      async () => {
        controller?.abort();

        controller =
          new AbortController();

        try {
          const response =
            await fetch(
              `${API_URL}/api/notifications/unread-count/`,
              {
                headers: {
                  Authorization:
                    `Token ${token}`,
                },
                signal:
                  controller.signal,
                cache:
                  "no-store",
              },
            );

          if (
            response.status ===
              401 ||
            response.status ===
              403
          ) {
            setUnreadNotifications(
              0,
            );

            return;
          }

          if (!response.ok) {
            return;
          }

          const data:
            UnreadCountResponse =
            await response.json();

          if (
            !controller.signal
              .aborted
          ) {
            setUnreadNotifications(
              Number.isFinite(
                data.count,
              )
                ? data.count
                : 0,
            );
          }
        } catch (error) {
          if (
            error instanceof
              Error &&
            error.name ===
              "AbortError"
          ) {
            return;
          }
        }
      };

    const handleFocus =
      () => {
        void loadUnreadNotifications();
      };

    const handleNotificationsChange =
      () => {
        void loadUnreadNotifications();
      };

    void loadUnreadNotifications();

    window.addEventListener(
      "focus",
      handleFocus,
    );

    window.addEventListener(
      "notifications-changed",
      handleNotificationsChange,
    );

    return () => {
      controller?.abort();

      window.removeEventListener(
        "focus",
        handleFocus,
      );

      window.removeEventListener(
        "notifications-changed",
        handleNotificationsChange,
      );
    };
  }, [token]);

  // =========================================================
  // ESCAPE CLOSES MOBILE MENU
  // =========================================================

  useEffect(() => {
    const handleEscape = (
      event: KeyboardEvent,
    ) => {
      if (
        event.key ===
        "Escape"
      ) {
        setMobileMenuOpen(
          false,
        );
      }
    };

    window.addEventListener(
      "keydown",
      handleEscape,
    );

    return () => {
      window.removeEventListener(
        "keydown",
        handleEscape,
      );
    };
  }, []);

  // =========================================================
  // HELPERS
  // =========================================================

  const closeMobileMenu =
    () => {
      setMobileMenuOpen(
        false,
      );
    };

  const handleLocaleChange = (
    nextLocale:
      SupportedLocale,
  ) => {
    if (
      nextLocale ===
      locale
    ) {
      return;
    }

    setMobileMenuOpen(
      false,
    );
    setProfileOpen(false);

    const isArticleDetailPage =
      pathname.startsWith(
        "/articles/",
      ) &&
      pathname !==
        "/articles";

    const isVideoDetailPage =
      pathname.startsWith(
        "/videos/",
      ) &&
      pathname !==
        "/videos";

    let destination =
      pathname;

    if (
      isArticleDetailPage
    ) {
      destination =
        "/articles";
    }

    if (
      isVideoDetailPage
    ) {
      destination =
        "/videos";
    }

    router.replace(
      destination,
      {
        locale:
          nextLocale,
      },
    );
  };

  const handleLogout =
    () => {
      if (loggingOut) {
        return;
      }

      setLoggingOut(
        true,
      );

      setMobileMenuOpen(
        false,
      );

      setProfileOpen(false);
      localStorage.removeItem(
        "token",
      );

      sessionStorage.removeItem(
        "token",
      );

      setToken(null);
      setUser(null);

      setUnreadNotifications(
        0,
      );

      setLoadingUser(
        false,
      );

      window.dispatchEvent(
        new Event(
          "auth-changed",
        ),
      );

      router.replace(
        "/login",
      );

      router.refresh();
    };

  const getInitials =
    () => {
      if (!user) {
        return "U";
      }

      const displayValue =
        user.full_name?.trim() ||
        user.username?.trim() ||
        user.email;

      const parts =
        displayValue
          .split(
            /[\s._-]+/,
          )
          .map(
            (part) =>
              part.trim(),
          )
          .filter(
            Boolean,
          );

      if (
        parts.length >= 2
      ) {
        return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
      }

      return displayValue
        .slice(
          0,
          2,
        )
        .toUpperCase();
    };

  const getDisplayName =
    () => {
      if (!user) {
        return "";
      }

      if (
        user.full_name?.trim()
      ) {
        return user.full_name.trim();
      }

      if (
        user.username?.trim()
      ) {
        return user.username.trim();
      }

      return (
        user.email.split(
          "@",
        )[0] ||
        user.email
      );
    };

  const formatRole = (
    role: User["role"],
  ) => {
    return t(
      `roles.${role}`,
    );
  };

  const mobileLinkClasses =
    "block rounded-lg px-4 py-3 text-sm font-semibold uppercase text-white transition hover:bg-white/10 hover:text-accent";

  const languageButtonClasses = (
    buttonLocale: SupportedLocale,
  ) =>
    `rounded-md px-2 py-1 font-serif text-sm font-bold italic transition ${
      locale === buttonLocale
        ? "bg-[#ffd21a] text-[#003d24]"
        : "text-white hover:bg-white/10 hover:text-[#ffd21a]"
    }`;

  const mobileLanguageButtonClasses =
    (
      buttonLocale:
        SupportedLocale,
    ) =>
      `rounded-lg px-4 py-3 text-sm font-semibold transition ${
        locale ===
        buttonLocale
          ? "bg-[#ffd21a] text-[#003d24]"
          : "border border-white/30 text-white hover:bg-white/10"
      }`;

  // =========================================================
  // RENDER
  // =========================================================

  return (
    <nav className="sticky top-0 z-50 border-b border-[#00cfff]/20 bg-[#075C38] text-white shadow-[0_4px_22px_rgba(0,35,18,0.25)]">
      <div className="mx-auto flex max-w-[1600px] items-center justify-between gap-3 px-4 py-1.5 sm:px-6">
        {/* =====================================================
            BRAND
        ===================================================== */}

        <div className="min-w-0 shrink-0">
          <RwandaFitnessLogo onClick={closeMobileMenu} />
        </div>

        {/* =====================================================
            DESKTOP NAVIGATION
        ===================================================== */}

        <div className="hidden min-w-0 flex-1 items-center justify-center gap-x-2 whitespace-nowrap font-sans text-[13px] font-extrabold italic uppercase tracking-tight min-[1440px]:flex 2xl:gap-x-3 2xl:text-[14px]">
          {([
            {href: "/articles", label: "articles"},
            {href: "/videos", label: "videos"},
            {href: "/coaches", label: "coaches"},
            {href: "/gyms", label: "gyms"},
            {href: "/about", label: "about"},
            {href: "/contact", label: "contact"},
          ] as const).map(({href, label}, index) => {
            const active = pathname === href || pathname.startsWith(`${href}/`);

            return (
              <div key={href} className="flex shrink-0 items-center gap-x-2 2xl:gap-x-3">
                {index > 0 && (
                  <span aria-hidden="true" className="h-3 w-[2px] skew-x-[-20deg] bg-[#FFD21A]/80" />
                )}
                <Link
                  href={href}
                  aria-current={pathname === href ? "page" : undefined}
                  className={`relative py-2 transition-colors duration-300 after:absolute after:bottom-0 after:left-0 after:h-[2px] after:w-full after:origin-left after:rounded-full after:bg-[#00CFFF] after:transition-transform after:duration-300 motion-reduce:after:transition-none hover:text-[#00CFFF] hover:after:scale-x-100 focus-visible:text-[#00CFFF] focus-visible:after:scale-x-100 ${
                    active ? "text-[#00CFFF] after:scale-x-100" : "text-white after:scale-x-0"
                  }`}
                >
                  {t(label)}
                </Link>
              </div>
            );
          })}
        </div>

        {/* =====================================================
            DESKTOP / MOBILE ACTIONS
        ===================================================== */}

        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          {/* LANGUAGE DESKTOP */}

          <div
            className="hidden items-center rounded-lg border border-white/20 p-1 min-[1440px]:flex"
            aria-label={t(
              "language",
            )}
          >
            <button
              type="button"
              onClick={() =>
                handleLocaleChange(
                  "en",
                )
              }
              aria-pressed={
                locale ===
                "en"
              }
              className={languageButtonClasses(
                "en",
              )}
            >
              EN
            </button>

            <button
              type="button"
              onClick={() =>
                handleLocaleChange(
                  "rw",
                )
              }
              aria-pressed={
                locale ===
                "rw"
              }
              className={languageButtonClasses(
                "rw",
              )}
            >
              RW
            </button>
          </div>

          {!token ? (
            <div className="hidden items-center gap-3 min-[1440px]:flex">
              <Link
                href="/login"
                className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-[#003d24] transition hover:opacity-90"
              >
                {t(
                  "login",
                )}
              </Link>

              <Link
                href="/register"
                className="rounded-lg border border-white/30 px-4 py-2 text-sm font-semibold text-white transition hover:bg-white/10"
              >
                {t(
                  "register",
                )}
              </Link>
            </div>
          ) : (
            <div className="hidden items-center gap-2 min-[1440px]:flex">
              {/* =============================================
                  NOTIFICATIONS
              ============================================= */}

              {!loadingUser &&
                user && (
                  <Link
                    href="/notifications"
                    aria-label={t(
                      "notifications",
                    )}
                    title={t(
                      "notifications",
                    )}
                    className="relative flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white/10 transition hover:bg-white/15"
                  >
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      className="h-5 w-5"
                      aria-hidden="true"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        d="M14.857 17.082a23.848 23.848 0 0 0 5.454-1.31A8.967 8.967 0 0 1 18 9.75V9a6 6 0 0 0-12 0v.75a8.967 8.967 0 0 1-2.312 6.022 23.848 23.848 0 0 0 5.455 1.31m5.714 0a24.255 24.255 0 0 1-5.714 0m5.714 0a3 3 0 1 1-5.714 0"
                      />
                    </svg>

                    {unreadNotifications >
                      0 && (
                      <span className="absolute -right-1 -top-1 flex min-h-5 min-w-5 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-bold leading-none text-[#003d24] shadow-sm">
                        {unreadNotifications >
                        99
                          ? "99+"
                          : unreadNotifications}
                      </span>
                    )}
                  </Link>
                )}

              {/* USER */}

              {!loadingUser &&
                user && (
                  <div ref={profileRef} className="relative">
                    <button
                      ref={profileButtonRef}
                      type="button"
                      aria-expanded={profileOpen}
                      aria-controls="desktop-profile-navigation"
                      onClick={() => setProfileOpen((open) => !open)}
                      title={getDisplayName()}
                      className="flex max-w-[220px] items-center gap-2 rounded-xl bg-white/10 px-3 py-2 text-left transition hover:bg-white/15"
                    >
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#e5f6ec] text-sm font-bold text-[#003d24]">
                        {getInitials()}
                      </div>
                      <div className="min-w-0 leading-tight">
                        <p className="truncate font-serif text-base font-bold italic text-white">{getDisplayName()}</p>
                        <span className="mt-1 inline-flex rounded-full border border-white/20 bg-white/15 px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider">{formatRole(user.role)}</span>
                      </div>
                      <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className={`h-4 w-4 shrink-0 transition-transform ${profileOpen ? "rotate-180" : ""}`}>
                        <path d="m6 9 6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                    </button>
                    {profileOpen && (
                      <div id="desktop-profile-navigation" className="absolute right-0 top-full z-50 mt-2 w-64 rounded-xl border border-[#DCEDE2] bg-white p-2 text-[#003D24] shadow-xl">
                        <div className="border-b border-[#DCEDE2] px-3 py-2">
                          <p className="break-words text-sm font-bold">{getDisplayName()}</p>
                          <p className="mt-1 break-all text-xs text-[#52665B]">{user.email}</p>
                        </div>
                        <Link href="/dashboard" onClick={() => setProfileOpen(false)} className="mt-1 block rounded-lg px-3 py-3 text-sm font-semibold hover:bg-[#E7F5ED] focus-visible:bg-[#E7F5ED]">{t("dashboard")}</Link>
                        {(user.role === "client" || user.role === "coach") && (
                          <Link href="/my-requests" onClick={() => setProfileOpen(false)} className="block rounded-lg px-3 py-3 text-sm font-semibold hover:bg-[#E7F5ED] focus-visible:bg-[#E7F5ED]">{t(user.role === "coach" ? "clientRequests" : "myRequests")}</Link>
                        )}
                      </div>
                    )}
                  </div>
                )}

              {/* LOGOUT */}

              <button
                type="button"
                onClick={
                  handleLogout
                }
                disabled={
                  loggingOut
                }
                className="rounded-lg bg-[#FFD21A] px-4 py-2.5 font-serif text-base font-bold italic normal-case tracking-tight text-[#003D24] shadow-sm transition-all duration-300 hover:-translate-y-0.5 hover:bg-[#FFE45C] hover:shadow-md disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loggingOut
                  ? t(
                      "loggingOut",
                    )
                  : t(
                      "logout",
                    )}
              </button>
            </div>
          )}

          {/* =================================================
              MOBILE MENU BUTTON
          ================================================= */}

          <button
            type="button"
            onClick={() =>
              setMobileMenuOpen(
                (
                  current,
                ) =>
                  !current,
              )
            }
            aria-label={
              mobileMenuOpen
                ? t(
                    "closeMenu",
                  )
                : t(
                    "openMenu",
                  )
            }
            aria-expanded={
              mobileMenuOpen
            }
            aria-controls="mobile-navigation"
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-white/20 transition hover:bg-white/10 min-[1440px]:hidden"
          >
            <span className="sr-only">
              {mobileMenuOpen
                ? t(
                    "closeMenu",
                  )
                : t(
                    "openMenu",
                  )}
            </span>

            <div className="flex w-5 flex-col gap-1.5">
              <span
                className={`h-0.5 w-full bg-white transition ${
                  mobileMenuOpen
                    ? "translate-y-2 rotate-45"
                    : ""
                }`}
              />

              <span
                className={`h-0.5 w-full bg-white transition ${
                  mobileMenuOpen
                    ? "opacity-0"
                    : ""
                }`}
              />

              <span
                className={`h-0.5 w-full bg-white transition ${
                  mobileMenuOpen
                    ? "-translate-y-2 -rotate-45"
                    : ""
                }`}
              />
            </div>
          </button>
        </div>
      </div>

      {/* =====================================================
          MOBILE NAVIGATION
      ===================================================== */}

      {mobileMenuOpen && (
        <div
          id="mobile-navigation"
          className="max-h-[calc(100dvh-100px)] overflow-y-auto border-t border-[#00cfff]/15 bg-[#075C38] px-4 pb-5 pt-3 shadow-lg min-[1440px]:hidden"
        >
          <div className="mx-auto max-w-6xl">
            {token &&
              loadingUser && (
                <div className="mb-3 rounded-xl bg-white/10 p-3 text-sm text-white/70">
                  {t(
                    "loadingAccount",
                  )}
                </div>
              )}

            {token &&
              !loadingUser &&
              user && (
                <Link
                  href="/dashboard"
                  onClick={
                    closeMobileMenu
                  }
                  className="mb-3 flex items-center gap-3 rounded-xl bg-white/10 p-3 transition hover:bg-white/15"
                >
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#e5f6ec] text-sm font-bold text-[#003d24]">
                    {getInitials()}
                  </div>

                  <div className="min-w-0">
                    <p
                      className="truncate text-sm font-semibold normal-case text-white"
                      title={
                        user.email
                      }
                    >
                      {getDisplayName()}
                    </p>

                    <div className="mt-1">
                      <span className="inline-flex items-center rounded-full border border-white/20 bg-white/15 px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.15em] text-white">
                        {formatRole(
                          user.role,
                        )}
                      </span>
                    </div>
                  </div>
                </Link>
              )}

            <div className="space-y-1">
              <Link
                href="/articles"
                onClick={
                  closeMobileMenu
                }
                className={
                  mobileLinkClasses
                }
              >
                {t(
                  "articles",
                )}
              </Link>

              <Link
                href="/videos"
                onClick={
                  closeMobileMenu
                }
                className={
                  mobileLinkClasses
                }
              >
                {t(
                  "videos",
                )}
              </Link>

              <Link
                href="/coaches"
                onClick={
                  closeMobileMenu
                }
                className={
                  mobileLinkClasses
                }
              >
                {t(
                  "coaches",
                )}
              </Link>

              <Link
                href="/gyms"
                onClick={
                  closeMobileMenu
                }
                className={
                  mobileLinkClasses
                }
              >
                {t(
                  "gyms",
                )}
              </Link>

              <Link
                href="/about"
                onClick={
                  closeMobileMenu
                }
                className={
                  mobileLinkClasses
                }
              >
                {t(
                  "about",
                )}
              </Link>

              <Link
                href="/contact"
                onClick={
                  closeMobileMenu
                }
                className={
                  mobileLinkClasses
                }
              >
                {t(
                  "contact",
                )}
              </Link>

              {user?.role ===
                "client" && (
                <Link
                  href="/my-requests"
                  onClick={
                    closeMobileMenu
                  }
                  className={
                    mobileLinkClasses
                  }
                >
                  {t(
                    "myRequests",
                  )}
                </Link>
              )}

              {user?.role ===
                "coach" && (
                <Link
                  href="/my-requests"
                  onClick={
                    closeMobileMenu
                  }
                  className={
                    mobileLinkClasses
                  }
                >
                  {t(
                    "clientRequests",
                  )}
                </Link>
              )}

              {token && (
                <Link
                  href="/dashboard"
                  onClick={
                    closeMobileMenu
                  }
                  className={
                    mobileLinkClasses
                  }
                >
                  {t(
                    "dashboard",
                  )}
                </Link>
              )}

              {/* =============================================
                  NOTIFICATIONS MOBILE
              ============================================= */}

              {token && (
                <Link
                  href="/notifications"
                  onClick={
                    closeMobileMenu
                  }
                  className={`${mobileLinkClasses} flex items-center justify-between`}
                >
                  <span>
                    {t(
                      "notifications",
                    )}
                  </span>

                  {unreadNotifications >
                    0 && (
                    <span className="flex min-h-6 min-w-6 items-center justify-center rounded-full bg-accent px-1.5 text-[10px] font-bold text-[#003d24]">
                      {unreadNotifications >
                      99
                        ? "99+"
                        : unreadNotifications}
                    </span>
                  )}
                </Link>
              )}
            </div>

            {/* =================================================
                MOBILE LANGUAGE
            ================================================= */}

            <div className="mt-4 border-t border-white/10 pt-4">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-white/60">
                {t(
                  "language",
                )}
              </p>

              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() =>
                    handleLocaleChange(
                      "en",
                    )
                  }
                  aria-pressed={
                    locale ===
                    "en"
                  }
                  className={mobileLanguageButtonClasses(
                    "en",
                  )}
                >
                  EN
                </button>

                <button
                  type="button"
                  onClick={() =>
                    handleLocaleChange(
                      "rw",
                    )
                  }
                  aria-pressed={
                    locale ===
                    "rw"
                  }
                  className={mobileLanguageButtonClasses(
                    "rw",
                  )}
                >
                  RW
                </button>
              </div>
            </div>

            {/* =================================================
                MOBILE AUTH
            ================================================= */}

            <div className="mt-4 border-t border-white/10 pt-4">
              {!token ? (
                <div className="grid grid-cols-2 gap-3">
                  <Link
                    href="/login"
                    onClick={
                      closeMobileMenu
                    }
                    className="rounded-lg bg-accent px-4 py-3 text-center text-sm font-semibold text-[#003d24] transition hover:opacity-90"
                  >
                    {t(
                      "login",
                    )}
                  </Link>

                  <Link
                    href="/register"
                    onClick={
                      closeMobileMenu
                    }
                    className="rounded-lg border border-white/30 px-4 py-3 text-center text-sm font-semibold text-white transition hover:bg-white/10"
                  >
                    {t(
                      "register",
                    )}
                  </Link>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={
                    handleLogout
                  }
                  disabled={
                    loggingOut
                  }
                  className="rounded-lg bg-[#FFD21A] px-4 py-2.5 font-serif text-[16px] font-bold italic normal-case tracking-tight text-[#003D24] shadow-sm transition-all duration-300 hover:-translate-y-0.5 hover:bg-[#FFE45C] hover:shadow-md disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {loggingOut
                    ? t(
                        "loggingOut",
                      )
                    : t(
                        "logout",
                      )}
                </button>
              )}
            </div>
          </div>
        </div>
      )}

    </nav>
  );
}