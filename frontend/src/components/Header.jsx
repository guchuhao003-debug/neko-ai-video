import { useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import MagneticButton from "./motion/MagneticButton";

const NAV_ITEMS = [
    { label: "解析下载", href: "#top" },
    { label: "核心引擎", href: "#features" },
    { label: "平台策略", href: "#strategy" },
    { label: "专业版", href: "#pricing" },
];

/**
 * Scroll-reactive frosted glass navigation bar with live backend engine indicator.
 */
export default function Header({ healthState = "checking", ffmpegAvailable, onOpenModal }) {
    const [scrolled, setScrolled] = useState(false);

    useEffect(() => {
        function onScroll() {
            setScrolled(window.scrollY > 18);
        }
        onScroll();
        window.addEventListener("scroll", onScroll, { passive: true });
        return () => window.removeEventListener("scroll", onScroll);
    }, []);

    const isOnline = healthState === "online";
    const isOffline = healthState === "offline";

    return (
        <header className="sticky top-0 z-40 bg-gradient-to-b from-white/95 via-white/75 to-transparent px-3 pt-3 pb-2 sm:px-6">
            <div
                className={`mx-auto flex h-16 max-w-6xl items-center justify-between rounded-2xl px-4 transition-[background-color,box-shadow,border-color,backdrop-filter] duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] sm:px-6 ${
                    scrolled
                        ? "border border-[#1D5BFF]/14 bg-white/90 shadow-[0_14px_38px_-14px_rgba(10,22,41,0.14)] backdrop-blur-xl"
                        : "border border-[#0A1629]/6 bg-white/75 backdrop-blur-md"
                }`}
            >
                <a
                    aria-label="SaveAny 首页"
                    className="group flex items-center gap-3 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#1D5BFF]"
                    href="#top"
                >
                    <span className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#1D5BFF] to-[#0E42D9] text-white shadow-[0_8px_20px_-6px_rgba(29,91,255,0.6)] transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] group-hover:scale-105">
                        <svg
                            aria-hidden="true"
                            className="h-5 w-5"
                            fill="none"
                            viewBox="0 0 24 24"
                        >
                            <path
                                d="M6.5 7.2C6.5 5.9 7.9 5.1 9 5.7L17.4 10.5C18.5 11.1 18.5 12.9 17.4 13.5L9 18.3C7.9 18.9 6.5 18.1 6.5 16.8V7.2Z"
                                fill="currentColor"
                            />
                            <path
                                d="M19.5 6.5V17.5"
                                stroke="#93C5FD"
                                strokeLinecap="round"
                                strokeWidth="2.2"
                            />
                        </svg>
                    </span>

                    <span className="flex items-center gap-2.5">
                        <span
                            className="text-xl font-extrabold tracking-tight text-[#0A1629]"
                            style={{ fontFamily: "var(--font-display)" }}
                        >
                            SaveAny
                        </span>
                        <span
                            className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-bold tracking-wide sm:inline-flex ${
                                isOnline
                                    ? "border-[#1D5BFF]/18 bg-[#EFF5FF] text-[#1D5BFF]"
                                    : isOffline
                                        ? "border-amber-200 bg-amber-50 text-amber-700"
                                        : "border-[#0A1629]/10 bg-[#F6F9FF] text-[#5A6C89]"
                            }`}
                        >
                            <span className="relative flex h-1.5 w-1.5">
                                <span
                                    className={`absolute inline-flex h-full w-full rounded-full opacity-75 ${
                                        isOnline
                                            ? "animate-ping bg-[#1D5BFF]"
                                            : isOffline
                                                ? "bg-amber-400"
                                                : "animate-ping bg-[#778AA8]"
                                    }`}
                                />
                                <span
                                    className={`relative inline-flex h-1.5 w-1.5 rounded-full ${
                                        isOnline
                                            ? "bg-[#1D5BFF]"
                                            : isOffline
                                                ? "bg-amber-500"
                                                : "bg-[#778AA8]"
                                    }`}
                                />
                            </span>
                            {isOnline
                                ? (ffmpegAvailable ? "引擎就绪 · 4K" : "引擎在线")
                                : isOffline
                                    ? "等待后端连接"
                                    : "连接检测中"}
                        </span>
                    </span>
                </a>

                <nav
                    aria-label="主导航"
                    className="hidden items-center gap-1 md:flex"
                >
                    {NAV_ITEMS.map((item) => (
                        <a
                            className="rounded-full px-4 py-2 text-sm font-semibold text-[#425575] transition-colors duration-200 hover:bg-[#EFF5FF] hover:text-[#1D5BFF] focus-visible:outline-2 focus-visible:outline-[#1D5BFF]"
                            href={item.href}
                            key={item.href}
                        >
                            {item.label}
                        </a>
                    ))}
                </nav>

                <div className="flex items-center gap-2">
                    <button
                        className="hidden h-10 cursor-pointer items-center rounded-full px-4 text-sm font-semibold text-[#425575] transition-colors duration-200 hover:bg-[#EFF5FF] hover:text-[#0A1629] sm:inline-flex"
                        onClick={() => onOpenModal("account")}
                        type="button"
                    >
                        登录
                    </button>
                    <MagneticButton
                        className="inline-flex h-10 items-center gap-1.5 rounded-full bg-[#0A1629] px-4 text-sm font-bold text-white shadow-[0_8px_20px_-8px_rgba(10,22,41,0.5)] hover:bg-[#1D5BFF]"
                        onClick={() => onOpenModal("pro")}
                        strength={3}
                    >
                        <span>专业版预览</span>
                        <ArrowUpRight className="h-4 w-4" />
                    </MagneticButton>
                </div>
            </div>
        </header>
    );
}
