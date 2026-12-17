
"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

import {useLocale, useTranslations} from "next-intl";
import {Link, useRouter} from "@/i18n/navigation";
import {API_URL} from "@/lib/api";

// =========================================================
// TYPES
// =========================================================

type ContestNotificationType =
  | "contest_participation"
  | "contest_closed"
  | "contest_canceled"
  | "contest_winner"
  | "contest_winner_disqualified"
  | "contest_results"
  | "contest_prize_delivered";

type NotificationType =
  | "coaching_request"
  | "request_accepted"
  | "request_rejected"
  | "request_completed"
  | "review"
  | "system"
  | ContestNotificationType;

type Notification = {
  id: number;
  notification_type: NotificationType;
  title: string;
  message: string;
  link: string;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
};

type PaginatedNotifications = {
  results: Notification[];
};

type IconProps = {
  className?: string;
};

// =========================================================
// CONSTANTS
// =========================================================

const CONTEST_NOTIFICATION_TYPES: ReadonlySet<string> =
  new Set<ContestNotificationType>([
    "contest_participation",
    "contest_closed",
    "contest_canceled",
    "contest_winner",
    "contest_winner_disqualified",
    "contest_results",
    "contest_prize_delivered",
  ]);

// =========================================================
// HELPERS
// =========================================================

function isContestNotificationType(
  value: string
): value is ContestNotificationType {
  return CONTEST_NOTIFICATION_TYPES.has(value);
}

function isPaginatedNotifications(
  data: unknown
): data is PaginatedNotifications {
  return (
    !!data &&
    typeof data === "object" &&
    "results" in data &&
    Array.isArray(
      (data as PaginatedNotifications).results
    )
  );
}

function getSafeNotificationLink(
  value: string
): string | null {
  if (typeof value !== "string") {
    return null;
  }

  if (value === "") {
    return "/dashboard";
  }

  if (
    !value.startsWith("/") ||
    value.startsWith("//") ||
    /[\\\u0000-\u001F\u007F]/.test(value)
  ) {
    return null;
  }

  try {
    const base = "https://rwandafitness.invalid";
    const parsed = new URL(value, base);

    if (parsed.origin !== base) {
      return null;
    }

    const decodedPath = decodeURIComponent(
      parsed.pathname
    );

    if (
      decodedPath.startsWith("//") ||
      /[\\\u0000-\u001F\u007F]/.test(decodedPath)
    ) {
      return null;
    }

    return (
      parsed.pathname +
      parsed.search +
      parsed.hash
    );
  } catch {
    return null;
  }
}

// =========================================================
// ICONS
// =========================================================

function BellIcon({
  className = "h-6 w-6",
}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4" />
    </svg>
  );
}

function CheckCircleIcon({
  className = "h-6 w-6",
}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9" />
      <path d="m8 12 3 3 5-6" />
    </svg>
  );
}

function ClockIcon({
  className = "h-6 w-6",
}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}

function CancelIcon({
  className = "h-6 w-6",
}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9" />
      <path d="m9 9 6 6M15 9l-6 6" />
    </svg>
  );
}

function TrophyIcon({
  className = "h-6 w-6",
}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M8 3h8v7a4 4 0 0 1-8 0V3Z" />
      <path d="M8 5H4v2a4 4 0 0 0 4 4M16 5h4v2a4 4 0 0 1-4 4" />
      <path d="M12 14v5M8 21h8M10 19h4" />
    </svg>
  );
}

function WarningIcon({
  className = "h-6 w-6",
}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M12 3 3 7v5c0 5 9 9 9 9s9-4 9-9V7l-9-4Z" />
      <path d="M12 8v5M12 16h.01" />
    </svg>
  );
}

function ResultsIcon({
  className = "h-6 w-6",
}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <rect x="5" y="4" width="14" height="17" rx="2" />
      <path d="M9 4V2h6v2M9 10h6M9 14h6M9 18h4" />
    </svg>
  );
}

function GiftIcon({
  className = "h-6 w-6",
}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <rect x="3" y="8" width="18" height="4" rx="1" />
      <path d="M5 12v9h14v-9M12 8v13" />
      <path d="M12 8H8a3 3 0 1 1 3-3l1 3ZM12 8h4a3 3 0 1 0-3-3l-1 3Z" />
    </svg>
  );
}

// =========================================================
// NOTIFICATION PRESENTATION
// =========================================================

function NotificationIcon({
  notification,
}: {
  notification: Notification;
}) {
  const baseClass =
    "mt-0.5 flex h-10 w-10 shrink-0 items-center " +
    "justify-center rounded-2xl sm:h-12 sm:w-12";

  const defaultColors = notification.is_read
    ? "bg-[#F0F4F1] text-[#52675B]"
    : "bg-[#D5F2E2] text-[#007D36]";

  let colors = defaultColors;
  let icon = <BellIcon />;

  switch (notification.notification_type) {
    case "coaching_request":
      icon = (
        <span className="text-xl" aria-hidden="true">
          💪
        </span>
      );
      break;

    case "review":
      icon = (
        <span
          className="text-2xl text-[#D49C00]"
          aria-hidden="true"
        >
          ★
        </span>
      );
      break;

    case "contest_participation":
      colors = "bg-[#E5F6EC] text-[#007D36]";
      icon = <CheckCircleIcon />;
      break;

    case "contest_closed":
      colors = "bg-sky-100 text-sky-700";
      icon = <ClockIcon />;
      break;

    case "contest_canceled":
      colors = "bg-red-100 text-red-700";
      icon = <CancelIcon />;
      break;

    case "contest_winner":
      colors = "bg-amber-100 text-amber-700";
      icon = <TrophyIcon />;
      break;

    case "contest_winner_disqualified":
      colors = "bg-red-100 text-red-700";
      icon = <WarningIcon />;
      break;

    case "contest_results":
      colors = "bg-sky-100 text-sky-700";
      icon = <ResultsIcon />;
      break;

    case "contest_prize_delivered":
      colors = "bg-[#E5F6EC] text-[#007D36]";
      icon = <GiftIcon />;
      break;

    default:
      break;
  }

  return (
    <div className={`${baseClass} ${colors}`}>
      {icon}
    </div>
  );
}

function getContestLabelClass(
  type: ContestNotificationType
): string {
  switch (type) {
    case "contest_canceled":
    case "contest_winner_disqualified":
      return "bg-red-50 text-red-700";

    case "contest_winner":
      return "bg-amber-50 text-amber-800";

    case "contest_closed":
    case "contest_results":
      return "bg-sky-50 text-sky-700";

    default:
      return "bg-[#E5F6EC] text-[#007D36]";
  }
}

// =========================================================
// PAGE
// =========================================================

export default function NotificationsPage() {
  const locale = useLocale();
  const t = useTranslations("NotificationsPage");
  const router = useRouter();

  const [notifications, setNotifications] =
    useState<Notification[]>([]);

  const [loading, setLoading] = useState(true);

  const [errorMessage, setErrorMessage] =
    useState("");

  const [actionError, setActionError] =
    useState("");

  const [markingAll, setMarkingAll] =
    useState(false);

  const [openingId, setOpeningId] =
    useState<number | null>(null);

  const operationInProgress = useRef(false);

  const busy = markingAll || openingId !== null;

  // =======================================================
  // AUTHENTICATION
  // =======================================================

  const handleAuthError = useCallback(
    (expectedToken?: string) => {
      if (
        expectedToken &&
        localStorage.getItem("token") !== expectedToken
      ) {
        return;
      }

      setNotifications([]);

      localStorage.removeItem("token");
      sessionStorage.removeItem("token");

      window.dispatchEvent(
        new Event("auth-changed")
      );

      router.replace("/login");
    },
    [router]
  );

  // =======================================================
  // LOAD NOTIFICATIONS
  // =======================================================

  useEffect(() => {
    const token = localStorage.getItem("token");

    if (!token) {
      handleAuthError();
      return;
    }

    const controller = new AbortController();

    const isCurrentRequest = () =>
      !controller.signal.aborted &&
      localStorage.getItem("token") === token;

    const loadNotifications = async () => {
      try {
        setLoading(true);
        setErrorMessage("");
        setActionError("");
        setNotifications([]);

        const response = await fetch(
          `${API_URL}/api/notifications/`,
          {
            headers: {
              Authorization: `Token ${token}`,
            },
            signal: controller.signal,
            cache: "no-store",
          }
        );

        if (!isCurrentRequest()) {
          return;
        }

        if (response.status === 401) {
          handleAuthError(token);
          return;
        }

        if (response.status === 403) {
          setErrorMessage(t("messages.forbidden"));
          return;
        }

        if (!response.ok) {
          throw new Error(
            "Unable to load notifications."
          );
        }

        const data: unknown = await response.json();

        if (!isCurrentRequest()) {
          return;
        }

        if (Array.isArray(data)) {
          setNotifications(data as Notification[]);
        } else if (isPaginatedNotifications(data)) {
          setNotifications(data.results);
        } else {
          throw new Error(
            "Invalid notifications response."
          );
        }
      } catch (error) {
        if (
          !isCurrentRequest() ||
          (
            error instanceof Error &&
            error.name === "AbortError"
          )
        ) {
          return;
        }

        setNotifications([]);
        setErrorMessage(t("messages.loadFailed"));
      } finally {
        if (isCurrentRequest()) {
          setLoading(false);
        }
      }
    };

    void loadNotifications();

    return () => controller.abort();
  }, [handleAuthError, t]);

  // =======================================================
  // DATE FORMATTING
  // =======================================================

  const formatDate = (value: string) => {
    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
      return "";
    }

    return new Intl.DateTimeFormat(locale, {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(date);
  };

  // =======================================================
  // MARK ONE NOTIFICATION AS READ
  // =======================================================

  const markAsRead = async (
    notification: Notification
  ): Promise<boolean> => {
    const token = localStorage.getItem("token");

    if (!token) {
      handleAuthError();
      return false;
    }

    if (notification.is_read) {
      return true;
    }

    try {
      const response = await fetch(
        `${API_URL}/api/notifications/${notification.id}/read/`,
        {
          method: "POST",
          headers: {
            Authorization: `Token ${token}`,
          },
        }
      );

      if (localStorage.getItem("token") !== token) {
        return false;
      }

      if (response.status === 401) {
        handleAuthError(token);
        return false;
      }

      if (response.status === 403) {
        setActionError(t("messages.forbidden"));
        return false;
      }

      if (!response.ok) {
        setActionError(
          t("messages.markReadFailed")
        );

        return false;
      }

      const now = new Date().toISOString();

      setNotifications(current =>
        current.map(item =>
          item.id === notification.id
            ? {
                ...item,
                is_read: true,
                read_at: item.read_at ?? now,
              }
            : item
        )
      );

      window.dispatchEvent(
        new Event("notifications-changed")
      );

      return true;
    } catch {
      if (localStorage.getItem("token") === token) {
        setActionError(
          t("messages.markReadFailed")
        );
      }

      return false;
    }
  };

  // =======================================================
  // OPEN NOTIFICATION
  // =======================================================

  const handleNotificationClick = async (
    notification: Notification
  ) => {
    if (operationInProgress.current) {
      return;
    }

    setActionError("");

    const safeLink = getSafeNotificationLink(
      notification.link
    );

    if (!safeLink) {
      setActionError(t("messages.invalidLink"));
      return;
    }

    operationInProgress.current = true;
    setOpeningId(notification.id);

    try {
      const success = await markAsRead(notification);

      if (!success) {
        return;
      }

      router.push(safeLink);
    } finally {
      operationInProgress.current = false;
      setOpeningId(null);
    }
  };

  // =======================================================
  // MARK ALL NOTIFICATIONS AS READ
  // =======================================================

  const handleMarkAllRead = async () => {
    if (operationInProgress.current) {
      return;
    }

    const token = localStorage.getItem("token");

    if (!token) {
      handleAuthError();
      return;
    }

    operationInProgress.current = true;

    setMarkingAll(true);
    setActionError("");

    try {
      const response = await fetch(
        `${API_URL}/api/notifications/read-all/`,
        {
          method: "POST",
          headers: {
            Authorization: `Token ${token}`,
          },
        }
      );

      if (localStorage.getItem("token") !== token) {
        return;
      }

      if (response.status === 401) {
        handleAuthError(token);
        return;
      }

      if (response.status === 403) {
        setActionError(t("messages.forbidden"));
        return;
      }

      if (!response.ok) {
        setActionError(
          t("messages.markAllReadFailed")
        );

        return;
      }

      const now = new Date().toISOString();

      setNotifications(current =>
        current.map(item => ({
          ...item,
          is_read: true,
          read_at: item.read_at ?? now,
        }))
      );

      window.dispatchEvent(
        new Event("notifications-changed")
      );
    } catch {
      if (localStorage.getItem("token") === token) {
        setActionError(
          t("messages.markAllReadFailed")
        );
      }
    } finally {
      operationInProgress.current = false;
      setMarkingAll(false);
    }
  };

  const unreadCount = notifications.filter(
    item => !item.is_read
  ).length;

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <div className="min-h-screen bg-[#F3FAF6] text-[#17251E]">

      {/* HEADER */}

      <div className="relative overflow-hidden bg-[#003D24] text-white">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-20 -top-28 h-80 w-80 rounded-full border border-[#00CFFF]/25"
        />

        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-4 -top-12 h-64 w-64 rounded-full border border-[#FFD21A]/20"
        />

        <div className="relative mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-10 sm:flex-row sm:items-end sm:justify-between sm:px-6 sm:py-16">

          <div className="min-w-0">
            <div className="mb-5 inline-flex max-w-full items-center gap-2 rounded-full border border-white/20 bg-white/10 px-4 py-2 text-xs font-bold uppercase tracking-[0.16em] text-[#00CFFF]">
              <BellIcon className="h-4 w-4 shrink-0" />
              RwandaFitness
            </div>

            <h1 className="break-words text-3xl font-black tracking-tight sm:text-5xl">
              {t("title")}
            </h1>

            {!loading && !errorMessage && (
              <p
                aria-live="polite"
                className="mt-4 text-sm leading-7 text-white/75 sm:text-base"
              >
                {unreadCount > 0
                  ? t("unreadCount", {
                      count: unreadCount,
                    })
                  : t("allRead")}
              </p>
            )}
          </div>

          {!loading &&
            !errorMessage &&
            unreadCount > 0 && (
              <button
                type="button"
                onClick={() =>
                  void handleMarkAllRead()
                }
                disabled={busy}
                className="inline-flex w-full shrink-0 items-center justify-center rounded-2xl bg-[#FFD21A] px-5 py-3 text-sm font-bold text-[#003D24] shadow-lg shadow-black/10 transition hover:bg-[#ffe15e] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#00CFFF] disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto"
              >
                {markingAll
                  ? t("markingAll")
                  : t("markAllRead")}
              </button>
            )}
        </div>
      </div>

      <main className="mx-auto w-full max-w-5xl px-3 py-8 sm:px-6 sm:py-12">

        {/* ERRORS */}

        {(errorMessage || actionError) && (
          <div
            role="alert"
            className="mb-6 rounded-2xl border border-red-200 bg-red-50 px-5 py-4 text-sm text-red-700"
          >
            {errorMessage || actionError}
          </div>
        )}

        {/* LOADING */}

        {loading && (
          <div
            role="status"
            className="rounded-3xl border border-[#DCEDE2] bg-white p-7 text-sm text-[#52675B] shadow-sm"
          >
            <div className="mb-4 h-2 w-16 rounded-full bg-[#00CFFF]" />

            {t("loading")}
          </div>
        )}

        {/* EMPTY STATE */}

        {!loading &&
          !errorMessage &&
          notifications.length === 0 && (
            <div className="rounded-[32px] border border-[#DCEDE2] bg-white px-6 py-14 text-center shadow-[0_16px_50px_rgba(0,61,36,0.05)]">

              <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-[#E5F6EC] text-[#007D36]">
                <BellIcon className="h-8 w-8" />
              </div>

              <h2 className="mt-6 text-xl font-bold sm:text-2xl">
                {t("empty.title")}
              </h2>

              <p className="mx-auto mt-3 max-w-lg text-sm leading-7 text-[#52675B]">
                {t("empty.description")}
              </p>

              <Link
                href="/dashboard"
                className="mt-7 inline-flex rounded-xl bg-[#007D36] px-6 py-3 text-sm font-bold text-white transition hover:bg-[#075C38]"
              >
                {t("empty.dashboard")}
              </Link>
            </div>
          )}

        {/* NOTIFICATIONS LIST */}

        {!loading &&
          notifications.length > 0 && (
            <div
              aria-busy={busy}
              className="overflow-hidden rounded-[24px] border border-[#DCEDE2] bg-white shadow-[0_16px_50px_rgba(0,61,36,0.06)] sm:rounded-[32px]"
            >
              {notifications.map(
                (notification, index) => {
                  const contestType =
                    isContestNotificationType(
                      notification.notification_type
                    )
                      ? notification.notification_type
                      : null;

                  const isOpening =
                    openingId === notification.id;

                  return (
                    <button
                      key={notification.id}
                      type="button"
                      onClick={() =>
                        void handleNotificationClick(
                          notification
                        )
                      }
                      disabled={busy}
                      className={`group relative flex w-full gap-3 px-3 py-5 text-left transition hover:bg-[#F3FAF6] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[#00CFFF] disabled:cursor-wait sm:gap-4 sm:px-7 sm:py-6 ${
                        index !== notifications.length - 1
                          ? "border-b border-[#E2EFE7]"
                          : ""
                      } ${
                        notification.is_read
                          ? "bg-white"
                          : "bg-[#EAF8F0]"
                      }`}
                    >
                      <NotificationIcon
                        notification={notification}
                      />

                      <div className="min-w-0 flex-1">

                        {/* CONTEST CATEGORY */}

                        {contestType && (
                          <div className="mb-2 pr-3">
                            <span
                              className={`inline-flex max-w-full rounded-full px-2.5 py-1 text-xs font-semibold ${getContestLabelClass(
                                contestType
                              )}`}
                            >
                              {t(`types.${contestType}`)}
                            </span>
                          </div>
                        )}

                        {/* TITLE AND DATE */}

                        <div className="flex flex-col items-start gap-1 pr-3 sm:flex-row sm:flex-wrap sm:justify-between sm:gap-x-5">

                          <h2
                            className={`min-w-0 break-words text-sm leading-6 sm:text-base ${
                              notification.is_read
                                ? "font-semibold text-[#304A3B]"
                                : "font-extrabold text-[#003D24]"
                            }`}
                          >
                            {notification.title}
                          </h2>

                          <time
                            dateTime={
                              notification.created_at
                            }
                            className="text-xs text-[#66796D]"
                          >
                            {formatDate(
                              notification.created_at
                            )}
                          </time>
                        </div>

                        {/* MESSAGE */}

                        {notification.message && (
                          <p className="mt-2 whitespace-pre-line break-words text-sm leading-7 text-[#52675B]">
                            {notification.message}
                          </p>
                        )}

                        {/* STATUS AND ACTION */}

                        <div className="mt-3 flex flex-wrap items-center gap-4">

                          {!notification.is_read && (
                            <span className="inline-flex items-center gap-2 text-xs font-bold text-[#007D36]">
                              <span className="h-2 w-2 shrink-0 rounded-full bg-[#007D36]" />

                              {t("unread")}
                            </span>
                          )}

                          <span className="text-xs font-bold text-[#075C38] transition group-hover:underline">
                            {isOpening
                              ? t("opening")
                              : t("open")}

                            {!isOpening && (
                              <>
                                {" "}
                                <span aria-hidden="true">
                                  →
                                </span>
                              </>
                            )}
                          </span>
                        </div>
                      </div>

                      {!notification.is_read && (
                        <span
                          className="absolute right-3 top-3 h-2.5 w-2.5 rounded-full bg-[#FFD21A]"
                          aria-hidden="true"
                        />
                      )}
                    </button>
                  );
                }
              )}
            </div>
          )}
      </main>
    </div>
  );
}
