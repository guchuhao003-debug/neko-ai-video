import { useEffect, useMemo, useRef, useState } from "react";
import {
    AlertTriangle,
    BadgeCheck,
    Clock3,
    Download,
    ExternalLink,
    Eye,
    FileVideo,
    Gauge,
    Globe2,
    Info,
    Languages,
    Loader2,
    Lock,
    Subtitles,
    UserRound,
} from "lucide-react";
import { buildQualityOptions, getMaxVideoHeight } from "../lib/formatOptions";
import QualityCard, { formatBytes } from "./QualityCard";
import TaskProgressPanel from "./TaskProgressPanel";
import MagneticButton from "./motion/MagneticButton";

/**
 * Builds a same-origin image URL so the backend can add required platform headers.
 */
function buildThumbnailSrc(url) {
    if (!url) {
        return "";
    }
    return `/api/thumbnail?url=${encodeURIComponent(url)}&v=2`;
}

/**
 * Builds the small technical summary shown beside the primary download button.
 */
function formatFormatSummary(format) {
    if (!format) {
        return "尚未选择格式";
    }
    return [
        format.resolution,
        format.ext ? format.ext.toUpperCase() : null,
        format.fps ? `${Math.round(Number(format.fps))}FPS` : null,
        format.filesize ? formatBytes(format.filesize) : null,
    ]
        .filter(Boolean)
        .join(" · ") || format.label;
}

function getPublisherText(video) {
    return video?.uploader || "发布者待识别";
}

function getViewCountText(video) {
    if (video?.view_count_text) {
        return video.view_count_text;
    }
    if (Number.isFinite(video?.view_count)) {
        return `${Number(video.view_count).toLocaleString()}次观看`;
    }
    return "观看次数待识别";
}

function getDescriptionText(video) {
    const description = String(video?.description || "").trim();
    return description || "该平台暂未返回视频说明，下载前可先核对标题、封面与清晰度档位。";
}

/**
 * Interactive 3D tilt preview card for the parsed video thumbnail.
 */
function OpticalPreviewFrame({ durationText, platform, thumbnailSrc, title }) {
    const frameRef = useRef(null);
    const [failed, setFailed] = useState(false);

    useEffect(() => {
        setFailed(false);
    }, [thumbnailSrc]);

    function handleMove(event) {
        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
            return;
        }
        const node = frameRef.current;
        if (!node) {
            return;
        }
        const rect = node.getBoundingClientRect();
        const x = (event.clientX - rect.left) / rect.width - 0.5;
        const y = (event.clientY - rect.top) / rect.height - 0.5;
        node.style.transform = `perspective(900px) rotateX(${(-y * 5).toFixed(2)}deg) rotateY(${(x * 5).toFixed(2)}deg) scale3d(1.01,1.01,1)`;
    }

    function handleLeave() {
        const node = frameRef.current;
        if (!node) {
            return;
        }
        node.style.transform = "perspective(900px) rotateX(0deg) rotateY(0deg) scale3d(1,1,1)";
    }

    const showImage = Boolean(thumbnailSrc && !failed);

    return (
        <div
            className="group relative aspect-video overflow-hidden rounded-2xl border border-[#0A1629]/10 bg-[#0A1629] shadow-[0_18px_40px_-20px_rgba(10,22,41,0.45)] transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] will-change-transform"
            onPointerLeave={handleLeave}
            onPointerMove={handleMove}
            ref={frameRef}
        >
            {showImage ? (
                <img
                    alt={title || "视频封面"}
                    className="h-full w-full object-cover transition-transform duration-500 ease-[cubic-bezier(0.16,1,0.3,1)] group-hover:scale-[1.03]"
                    onError={() => setFailed(true)}
                    src={thumbnailSrc}
                />
            ) : (
                <div className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-br from-[#0A1E4F] to-[#1344D8] text-white">
                    <FileVideo className="h-11 w-11 text-sky-200" />
                    <p className="mt-2.5 text-xs font-bold tracking-wide text-sky-100">封面暂不可用</p>
                </div>
            )}

            {/* Subtle top/bottom vignette for badge legibility */}
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-[#0A1629]/75 via-[#0A1629]/25 to-transparent" />

            <div className="absolute right-3 bottom-3 left-3 flex items-center justify-between gap-2">
                <span className="rounded-lg bg-white/90 px-2.5 py-1 text-[11px] font-extrabold text-[#0A1629] shadow-xs backdrop-blur-md">
                    {platform || "已识别"}
                </span>
                {durationText ? (
                    <span
                        className="rounded-lg bg-[#0A1629]/80 px-2.5 py-1 text-[11px] font-bold text-white tabular-nums backdrop-blur-md"
                        style={{ fontFamily: "var(--font-mono)" }}
                    >
                        {durationText}
                    </span>
                ) : null}
            </div>
        </div>
    );
}

/**
 * Cinema-grade result workbench combining preview, metadata, 4-tier quality selector,
 * subtitle switches, download CTA, and live progress feedback.
 */
export default function ResultWorkbench({
    autoSubtitles,
    canDownload,
    completedFileUrl,
    ffmpegAvailable,
    formatId,
    formats,
    isStarting,
    onDownload,
    platformLimitConfig = {},
    setAutoSubtitles,
    setFormatId,
    setWriteSubtitles,
    task,
    video,
    writeSubtitles,
}) {
    const progress = task?.progress ?? 0;
    const qualityOptions = useMemo(
        () => buildQualityOptions(formats).filter((option) => option.available),
        [formats],
    );
    const firstAvailable = qualityOptions.at(-1);
    const selectedFormat =
        formats.find((format) => format.format_id === formatId)
        || firstAvailable?.format
        || null;
    const selectedQuality = qualityOptions.find(
        (option) => option.format?.format_id === selectedFormat?.format_id,
    );
    const downloading = task && !["completed", "failed"].includes(task.status);
    const maxHeight = getMaxVideoHeight(formats);
    const qualityLimited = Boolean(video?.platform?.includes("Bili") && maxHeight && maxHeight < 720);
    const platformLimitEnabled = Boolean(
        platformLimitConfig.cookies_file
            || platformLimitConfig.cookies_from_browser
            || platformLimitConfig.proxy
            || platformLimitConfig.youtube_po_token
            || platformLimitConfig.youtube_pot_provider
            || platformLimitConfig.bilibili_cookie_file
            || platformLimitConfig.bilibili_cookie_header,
    );

    // Metadata alone does not mean that the user can save a video.
    if (!formats.length) {
        return (
            <section
                className="panel-enter mx-auto mt-6 max-w-3xl rounded-2xl border
                    border-amber-200 bg-amber-50 p-5 text-left text-amber-900"
                role="status"
            >
                <h2 className="flex items-center gap-2 font-bold">
                    <AlertTriangle className="h-5 w-5" />
                    未找到可下载的视频
                </h2>
                <p className="mt-2 text-sm">
                    {video?.platform === "XiaoHongShu"
                        ? "请从小红书重新复制完整分享链接，并确认笔记包含公开视频。"
                        : "请确认链接指向可公开播放的单个视频。"}
                </p>
            </section>
        );
    }

    return (
        <section
            aria-live="polite"
            className="panel-enter mx-auto mt-10 max-w-5xl scroll-mt-24 text-left"
        >
            <div className="overflow-hidden rounded-[28px] border border-[#1D5BFF]/16 bg-white/95 shadow-[0_32px_90px_-32px_rgba(29,91,255,0.24),0_4px_18px_-6px_rgba(10,22,41,0.06)] backdrop-blur-xl">
                {/* Workbench top bar */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#0A1629]/6 bg-gradient-to-r from-[#EFF5FF] via-white to-[#F4F9FF] px-6 py-4">
                    <div className="flex items-center gap-3">
                        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#1D5BFF] to-[#1344D8] text-white shadow-[0_8px_20px_-6px_rgba(29,91,255,0.6)]">
                            <BadgeCheck className="h-5 w-5" />
                        </span>
                        <div>
                            <h2 className="text-base font-extrabold text-[#0A1629] sm:text-lg">
                                解析成功 · 准备下载
                            </h2>
                        </div>
                    </div>

                    <div className="flex items-center gap-2">
                        {selectedQuality ? (
                            <span className="rounded-full bg-[#1D5BFF]/10 px-3 py-1 text-xs font-extrabold text-[#1D5BFF]">
                                已选 {selectedQuality.label}
                            </span>
                        ) : null}
                        {video?.webpage_url ? (
                            <a
                                className="inline-flex h-8 items-center gap-1 rounded-full border border-[#0A1629]/10 bg-white px-3 text-xs font-bold text-[#425575] transition hover:border-[#1D5BFF]/30 hover:text-[#1D5BFF]"
                                href={video.webpage_url}
                                rel="noreferrer"
                                target="_blank"
                            >
                                <span>原页面</span>
                                <ExternalLink className="h-3 w-3" />
                            </a>
                        ) : null}
                    </div>
                </div>

                <div className="p-6">
                    {/* Video metadata & preview row */}
                    <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
                        <OpticalPreviewFrame
                            durationText={video?.duration_text}
                            platform={video?.platform}
                            thumbnailSrc={buildThumbnailSrc(video?.thumbnail)}
                            title={video?.title}
                        />

                        <div className="flex min-w-0 flex-col justify-between">
                            <div>
                                <div className="flex flex-wrap items-center gap-2">
                                    <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700 ring-1 ring-emerald-200/80">
                                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                                        源流可用
                                    </span>
                                    {maxHeight ? (
                                        <span
                                            className="rounded-full bg-[#EFF5FF] px-3 py-1 text-xs font-bold text-[#1D5BFF] tabular-nums"
                                            style={{ fontFamily: "var(--font-mono)" }}
                                        >
                                            最高 {maxHeight}P
                                        </span>
                                    ) : null}
                                </div>

                                <h3 className="mt-3 text-xl font-black leading-snug text-[#0A1629] sm:text-2xl">
                                    {video?.title || "未命名视频"}
                                </h3>

                                <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
                                    <MetaChip icon={<UserRound className="h-4 w-4" />} text={getPublisherText(video)} />
                                    <MetaChip icon={<Eye className="h-4 w-4" />} text={getViewCountText(video)} />
                                    <MetaChip icon={<Clock3 className="h-4 w-4" />} text={video?.duration_text || "时长待识别"} />
                                    <MetaChip icon={<Globe2 className="h-4 w-4" />} text={video?.platform || "平台待识别"} />
                                </div>
                            </div>

                            <div className="mt-4 rounded-2xl border border-[#1D5BFF]/10 bg-[#F7FAFF] px-4 py-3">
                                <div className="flex items-center gap-1.5 text-xs font-extrabold text-[#1D5BFF]">
                                    <Info className="h-3.5 w-3.5" />
                                    <span>视频简介</span>
                                </div>
                                <p className="mt-1.5 max-h-20 overflow-y-auto text-xs font-medium leading-6 text-[#425575]">
                                    {getDescriptionText(video)}
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Quality selector section */}
                    <div className="mt-7 border-t border-[#0A1629]/6 pt-6">
                        <div className="flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
                            <div>
                                <p
                                    className="text-xs font-extrabold tracking-wider text-[#1D5BFF] uppercase"
                                    style={{ fontFamily: "var(--font-display)" }}
                                >
                                    QUALITY TIERS
                                </p>
                                <h3 className="mt-0.5 text-lg font-black text-[#0A1629]">
                                    选择下载清晰度
                                </h3>
                            </div>
                        </div>

                        <fieldset
                            aria-label="下载清晰度"
                            className="mt-4 grid min-w-0 gap-3
                                grid-cols-[repeat(auto-fit,minmax(min(100%,190px),1fr))]"
                            disabled={isStarting || downloading}
                        >
                            {qualityOptions.map((option) => (
                                <QualityCard
                                    key={option.label}
                                    onSelect={() => setFormatId(option.format?.format_id || "")}
                                    option={option}
                                    selected={option.format?.format_id === selectedFormat?.format_id}
                                />
                            ))}
                        </fieldset>

                        {qualityLimited ? (
                            <div className="mt-4 flex items-start gap-2.5 rounded-2xl border border-amber-200/80 bg-amber-50/90 px-4 py-3 text-xs font-semibold leading-6 text-amber-800">
                                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                                <span>
                                    当前 B 站仅返回至 {maxHeight}P，请确认该视频源本身或服务端账号权限是否开放更高清晰度。
                                </span>
                            </div>
                        ) : null}

                    </div>

                    {/* Subtitle options */}
                    <fieldset
                        aria-label="字幕选项"
                        className="mt-5 grid min-w-0 gap-3 sm:grid-cols-2"
                        disabled={isStarting || downloading}
                    >
                        <SpringToggle
                            checked={writeSubtitles}
                            description="优先附带平台原版中英文字幕"
                            icon={<Subtitles className="h-4 w-4" />}
                            label="下载官方字幕"
                            onChange={setWriteSubtitles}
                        />
                        <SpringToggle
                            checked={autoSubtitles}
                            description="无官方字幕时尝试提取自动生成字幕"
                            icon={<Languages className="h-4 w-4" />}
                            label="尝试自动字幕"
                            onChange={setAutoSubtitles}
                        />
                    </fieldset>

                    {/* Primary Download Bar */}
                    <div className="mt-6 flex flex-col gap-4 rounded-2xl border border-[#1D5BFF]/12 bg-gradient-to-r from-[#F6F9FF] via-white to-[#EFF5FF] p-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
                        <div className="min-w-0">
                            <div className="flex items-center gap-2">
                                <span className="h-2 w-2 rounded-full bg-[#1D5BFF]" />
                                <p className="text-sm font-black text-[#0A1629]">
                                    已选档位 · {selectedQuality?.label || "默认推荐格式"}
                                </p>
                            </div>
                            <p
                                className="mt-1 truncate text-xs font-semibold text-[#6B7E9C] tabular-nums"
                                style={{ fontFamily: "var(--font-mono)" }}
                            >
                                {formatFormatSummary(selectedFormat)}
                            </p>
                        </div>

                        <MagneticButton
                            className="inline-flex h-13 shrink-0 items-center justify-center gap-2.5 rounded-full bg-gradient-to-r from-[#1D5BFF] via-[#2466FF] to-[#1344D8] px-8 text-[15px] font-extrabold text-white shadow-[0_14px_32px_-10px_rgba(29,91,255,0.65)] hover:shadow-[0_18px_38px_-10px_rgba(29,91,255,0.8)] disabled:from-[#93BDFF] disabled:via-[#93BDFF] disabled:to-[#93BDFF] disabled:shadow-none"
                            disabled={!canDownload}
                            onClick={onDownload}
                            strength={3.5}
                        >
                            {isStarting || downloading ? (
                                <>
                                    <Loader2 className="h-4 w-4 animate-spin" />
                                    <span>{isStarting ? "创建任务中…" : "下载中…"}</span>
                                </>
                            ) : (
                                <>
                                    <Download className="h-4 w-4" />
                                    <span>立即下载</span>
                                </>
                            )}
                        </MagneticButton>
                    </div>

                    {/* Live Download Task Progress */}
                    <TaskProgressPanel
                        completedFileUrl={completedFileUrl}
                        onRetry={canDownload ? onDownload : null}
                        progress={progress}
                        task={task}
                    />

                    {/* Compact Runtime Capability Status Strip */}
                    <div className="mt-5 grid gap-2.5 text-xs font-semibold lg:grid-cols-3">
                        <CapabilityPill
                            active
                            icon={<Globe2 className="h-3.5 w-3.5" />}
                            text="yt-dlp 多平台提取引擎就绪"
                        />
                        <CapabilityPill
                            active={ffmpegAvailable !== false}
                            icon={<Gauge className="h-3.5 w-3.5" />}
                            text={
                                ffmpegAvailable === false
                                    ? "未检测到 FFmpeg（高清合并受限）"
                                    : "FFmpeg 高清音视频融合与转码可用"
                            }
                        />
                        <CapabilityPill
                            active
                            icon={<Lock className="h-3.5 w-3.5" />}
                            text={
                                platformLimitEnabled
                                    ? "服务端平台增强策略已激活"
                                    : "平台凭据默认隔离关闭（安全模式）"
                            }
                        />
                    </div>
                </div>
            </div>
        </section>
    );
}

function MetaChip({ icon, text }) {
    return (
        <div className="flex items-center gap-2 rounded-xl border border-[#0A1629]/6 bg-[#F8FAFD] px-3 py-2 text-xs font-semibold text-[#3B4D6B]">
            <span className="shrink-0 text-[#1D5BFF]">{icon}</span>
            <span className="truncate">{text}</span>
        </div>
    );
}

function SpringToggle({ checked, description, icon, label, onChange }) {
    return (
        <button
            aria-checked={checked}
            className={`flex min-h-[58px] cursor-pointer items-center justify-between gap-3 rounded-2xl border px-4 py-3 text-left transition-all duration-200 active:scale-[0.99] ${
                checked
                    ? "border-[#1D5BFF]/35 bg-[#EFF5FF]/90 text-[#0A1629] shadow-[0_6px_18px_-12px_rgba(29,91,255,0.45)]"
                    : "border-[#0A1629]/8 bg-white text-[#425575] hover:border-[#1D5BFF]/25 hover:bg-[#F8FBFF]"
            }`}
            onClick={() => onChange(!checked)}
            role="switch"
            type="button"
        >
            <span className="flex min-w-0 items-center gap-3">
                <span
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition-colors ${
                        checked ? "bg-[#1D5BFF] text-white" : "bg-[#F2F6FC] text-[#6B7E9C]"
                    }`}
                >
                    {icon}
                </span>
                <span className="min-w-0">
                    <span className="block text-sm font-bold text-[#0A1629]">{label}</span>
                    <span className="block truncate text-[11px] font-medium text-[#6B7E9C]">
                        {description}
                    </span>
                </span>
            </span>

            <span
                className={`flex h-6 w-11 shrink-0 items-center rounded-full p-0.5 transition-colors duration-250 ${
                    checked ? "bg-[#1D5BFF]" : "bg-[#D5DFEE]"
                }`}
            >
                <span
                    className={`h-5 w-5 rounded-full bg-white shadow-sm transition-transform duration-300 ease-[cubic-bezier(0.34,1.56,0.64,1)] ${
                        checked ? "translate-x-5" : "translate-x-0"
                    }`}
                />
            </span>
        </button>
    );
}

function CapabilityPill({ active, icon, text }) {
    return (
        <div className="flex items-center gap-2 rounded-xl border border-[#0A1629]/6 bg-[#F8FAFD] px-3.5 py-2.5 text-[#425575]">
            <span
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full ${
                    active ? "bg-emerald-100 text-emerald-600" : "bg-amber-100 text-amber-600"
                }`}
            >
                {icon}
            </span>
            <span className="truncate">{text}</span>
        </div>
    );
}
