import { useRef, useState } from "react";
import {
    AlertTriangle,
    ClipboardPaste,
    Link2,
    Loader2,
    Radio,
    Search,
    Sparkles,
    X,
} from "lucide-react";
import { detectPlatformFromUrl, extractVideoUrl } from "../lib/platformDetector";
import MagneticButton from "./motion/MagneticButton";

const QUICK_PLATFORMS = [
    {
        name: "YouTube",
        placeholder: "https://www.youtube.com/watch?v=... 粘贴 YouTube 链接",
        tag: "4K / 字幕",
    },
    {
        name: "Bilibili",
        placeholder: "https://www.bilibili.com/video/BV... 粘贴 B 站链接",
        tag: "1080P+ DASH",
    },
    {
        name: "抖音",
        placeholder: "https://www.douyin.com/video/... 粘贴抖音视频链接",
        tag: "无水印多档",
    },
    {
        name: "TikTok",
        placeholder: "https://www.tiktok.com/@.../video/... 粘贴 TikTok 链接",
        tag: "高清直链",
    },
    {
        name: "Twitter / X",
        placeholder: "https://x.com/.../status/... 粘贴 X 视频链接",
        tag: "极速解析",
    },
];

/**
 * Optical Command Capsule for URL input with conic light beam,
 * live platform auto-detection, smart clipboard paste, and tactile feedback.
 */
export default function AnalyzeForm({ error, isAnalyzing, isBusy, onSubmit, setUrl, url }) {
    const inputRef = useRef(null);
    const [activeHint, setActiveHint] = useState("");
    const [pasteStatus, setPasteStatus] = useState("");
    const detectedPlatform = detectPlatformFromUrl(url);

    const activePlaceholder = activeHint || "粘贴视频链接，即刻解析...";

    async function handleSmartPaste() {
        try {
            const text = await navigator.clipboard.readText();
            if (text && text.trim()) {
                setUrl(extractVideoUrl(text) || text.trim());
                setPasteStatus("已粘贴");
                window.setTimeout(() => setPasteStatus(""), 1600);
                inputRef.current?.focus();
                return;
            }
        } catch {
            // Fall back to focusing input when clipboard permission is unavailable.
        }
        inputRef.current?.focus();
        setPasteStatus("请按 Ctrl+V");
        window.setTimeout(() => setPasteStatus(""), 1800);
    }

    function handleSelectPlatformChip(platform) {
        setActiveHint(platform.placeholder);
        inputRef.current?.focus();
    }

    function handleClear() {
        setUrl("");
        inputRef.current?.focus();
    }

    return (
        <form className="mx-auto mt-9 max-w-3xl" onSubmit={onSubmit}>
            <label className="sr-only" htmlFor="video-url">
                视频链接
            </label>

            <div
                className="optical-beam-ring rounded-[28px] bg-white/95 p-2 shadow-[0_24px_70px_-24px_rgba(29,91,255,0.22),0_4px_16px_-4px_rgba(10,22,41,0.06)] backdrop-blur-xl transition-shadow duration-300 focus-within:shadow-[0_28px_80px_-20px_rgba(29,91,255,0.32),0_6px_20px_-6px_rgba(10,22,41,0.08)]"
                data-active={isAnalyzing ? "true" : "false"}
            >
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                    <div className="flex min-h-[58px] flex-1 items-center gap-3 pl-4 pr-2">
                        <span
                            className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition-colors duration-300 ${
                                isAnalyzing
                                    ? "bg-[#1D5BFF] text-white"
                                    : detectedPlatform
                                        ? "bg-[#EFF5FF] text-[#1D5BFF]"
                                        : "bg-[#F4F7FC] text-[#6B7E9C]"
                            }`}
                        >
                            {isAnalyzing ? (
                                <Loader2 className="h-4 w-4 animate-spin" />
                            ) : detectedPlatform ? (
                                <Radio className="h-4 w-4 animate-pulse" />
                            ) : (
                                <Link2 className="h-4 w-4" />
                            )}
                        </span>

                        <input
                            autoComplete="off"
                            className="h-full min-w-0 flex-1 bg-transparent text-base font-medium text-[#0A1629] outline-none placeholder:text-[#8A9BB8]"
                            id="video-url"
                            inputMode="url"
                            onChange={(event) => setUrl(event.target.value)}
                            onPaste={(event) => {
                                const text = event.clipboardData.getData("text");
                                const link = extractVideoUrl(text);
                                if (link && link !== text) {
                                    event.preventDefault();
                                    setUrl(link);
                                }
                            }}
                            placeholder={activePlaceholder}
                            readOnly={isBusy}
                            ref={inputRef}
                            spellCheck={false}
                            type="text"
                            value={url}
                        />

                        {detectedPlatform ? (
                            <span className="panel-enter hidden shrink-0 items-center gap-1.5 rounded-full border border-[#1D5BFF]/20 bg-[#EFF5FF] px-3 py-1 text-xs font-bold text-[#1D5BFF] md:inline-flex">
                                <Sparkles className="h-3 w-3" />
                                {detectedPlatform.name}
                            </span>
                        ) : null}

                        {url ? (
                            <button
                                aria-label="清空链接"
                                disabled={isBusy}
                                className="flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full text-[#778AA8] transition-colors hover:bg-[#EFF5FF] hover:text-[#0A1629]"
                                onClick={handleClear}
                                type="button"
                            >
                                <X className="h-4 w-4" />
                            </button>
                        ) : (
                            <button
                                className="inline-flex h-9 shrink-0 cursor-pointer items-center gap-1.5 rounded-full border border-[#0A1629]/8 bg-[#F6F9FF] px-3 text-xs font-bold text-[#425575] transition-colors hover:border-[#1D5BFF]/25 hover:bg-[#EFF5FF] hover:text-[#1D5BFF]"
                                disabled={isBusy}
                                onClick={handleSmartPaste}
                                type="button"
                            >
                                <ClipboardPaste className="h-3.5 w-3.5" />
                                <span>{pasteStatus || "粘贴"}</span>
                            </button>
                        )}
                    </div>

                    <MagneticButton
                        className={`inline-flex min-h-[56px] items-center justify-center gap-2 rounded-[20px] px-7 text-[15px] font-bold sm:min-w-[152px] ${
                            isAnalyzing
                                ? "bg-gradient-to-r from-[#1D5BFF] via-[#2466FF] to-[#1344D8] text-white shadow-[0_12px_28px_-8px_rgba(29,91,255,0.65)]"
                                : !url.trim()
                                    ? "border border-[#1D5BFF]/16 bg-[#EBF2FF] text-[#2F59B8]"
                                    : "bg-gradient-to-r from-[#1D5BFF] via-[#2466FF] to-[#1344D8] text-white shadow-[0_12px_28px_-8px_rgba(29,91,255,0.65)] hover:shadow-[0_16px_34px_-8px_rgba(29,91,255,0.78)]"
                        }`}
                        disabled={isBusy || isAnalyzing || !url.trim()}
                        strength={3.5}
                        type="submit"
                    >
                        {isAnalyzing ? (
                            <>
                                <Loader2 className="h-4 w-4 animate-spin" />
                                <span>解析中...</span>
                            </>
                        ) : (
                            <>
                                <Search className="h-4 w-4" />
                                <span>解析视频</span>
                            </>
                        )}
                    </MagneticButton>
                </div>
            </div>

            {detectedPlatform ? (
                <div className="panel-enter mt-3 flex items-center justify-center gap-2 text-xs font-semibold text-[#1D5BFF]">
                    <span className="h-1.5 w-1.5 rounded-full bg-[#1D5BFF]" />
                    <span>
                        已识别 {detectedPlatform.name} · {detectedPlatform.hint}
                    </span>
                </div>
            ) : (
                <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
                    <span className="mr-1 text-xs font-semibold text-[#778AA8]">
                        热门支持
                    </span>
                    {QUICK_PLATFORMS.map((platform) => {
                        const isSelected = activeHint === platform.placeholder;
                        return (
                            <button
                                className={`group inline-flex cursor-pointer items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-all duration-200 active:scale-[0.97] ${
                                    isSelected
                                        ? "border-[#1D5BFF]/35 bg-[#EFF5FF] text-[#1D5BFF] shadow-xs"
                                        : "border-[#0A1629]/8 bg-white/85 text-[#425575] hover:border-[#1D5BFF]/25 hover:bg-[#EFF5FF]/70 hover:text-[#1D5BFF]"
                                }`}
                                key={platform.name}
                                onClick={() => handleSelectPlatformChip(platform)}
                                type="button"
                            >
                                <span>{platform.name}</span>
                                <span
                                    className={`text-[10px] font-medium transition-colors ${
                                        isSelected
                                            ? "text-[#1D5BFF]/80"
                                            : "text-[#8A9BB8] group-hover:text-[#1D5BFF]/70"
                                    }`}
                                >
                                    {platform.tag}
                                </span>
                            </button>
                        );
                    })}
                </div>
            )}

            {error ? (
                <div
                    className="panel-enter mt-5 flex items-start justify-between gap-3 rounded-2xl border border-rose-200/80 bg-rose-50/90 px-4 py-3.5 text-left text-sm font-semibold text-rose-700 shadow-xs backdrop-blur"
                    role="alert"
                >
                    <div className="flex items-start gap-2.5">
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                        <span className="leading-6">{error}</span>
                    </div>
                    <button
                        className="shrink-0 cursor-pointer rounded-full bg-white px-3 py-1 text-xs font-bold text-rose-600 shadow-xs transition hover:bg-rose-100"
                        onClick={handleClear}
                        type="button"
                    >
                        重新输入
                    </button>
                </div>
            ) : null}
        </form>
    );
}
