/**
 * Extracts a compact badge describing the stream encoding or delivery path.
 */
function getFormatBadge(format) {
    if (!format) {
        return null;
    }
    const id = String(format.format_id || "");
    if (id.startsWith("douyin_transcode:")) {
        return "FFmpeg 转码";
    }
    if (id.startsWith("bili_trylook:")) {
        return "DASH 高清";
    }
    const codec = String(format.vcodec || "").toLowerCase();
    if (codec.startsWith("avc") || codec.startsWith("h264")) {
        return "H.264";
    }
    if (codec.startsWith("hev") || codec.startsWith("hvc") || codec.startsWith("h265")) {
        return "H.265";
    }
    if (codec.startsWith("vp9")) {
        return "VP9";
    }
    if (codec.startsWith("av01") || codec.startsWith("av1")) {
        return "AV1";
    }
    return format.ext ? format.ext.toUpperCase() : null;
}

/**
 * Formats byte sizes for compact quality cards.
 */
export function formatBytes(size) {
    if (!size) {
        return "";
    }
    const units = ["B", "KB", "MB", "GB"];
    let value = Number(size);
    let unitIndex = 0;
    while (value >= 1024 && unitIndex < units.length - 1) {
        value /= 1024;
        unitIndex += 1;
    }
    return `${value.toFixed(1)}${units[unitIndex]}`;
}

/**
 * Selectable quality tier card with tactile cobalt elevation and animated checkmark draw.
 */
export default function QualityCard({ onSelect, option, selected }) {
    const format = option.format;
    const disabled = !option.available;
    const badge = getFormatBadge(format);
    const sizeText = formatBytes(format?.filesize);
    const fpsText = format?.fps ? `${Math.round(Number(format.fps))}FPS` : null;

    return (
        <button
            aria-pressed={selected}
            className={`group relative flex min-h-[138px] flex-col justify-between overflow-hidden rounded-2xl border p-4 text-left transition-all duration-250 ease-[cubic-bezier(0.16,1,0.3,1)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1D5BFF] ${
                disabled
                    ? "cursor-not-allowed border-dashed border-[#0A1629]/10 bg-[#F8FAFD] text-[#9AA8C0]"
                    : selected
                        ? "cursor-pointer border-[#1D5BFF] bg-gradient-to-br from-[#1D5BFF] via-[#1B57F5] to-[#113DC7] text-white shadow-[0_18px_38px_-14px_rgba(29,91,255,0.65)] active:scale-[0.985]"
                        : "cursor-pointer border-[#0A1629]/10 bg-white text-[#0A1629] hover:-translate-y-0.5 hover:border-[#1D5BFF]/40 hover:bg-[#F7FAFF] hover:shadow-[0_14px_28px_-16px_rgba(29,91,255,0.35)] active:scale-[0.985]"
            }`}
            disabled={disabled}
            onClick={onSelect}
            type="button"
        >
            {/* Subtle top luminous highlight on selected card */}
            {selected ? (
                <span
                    aria-hidden="true"
                    className="pointer-events-none absolute -top-10 -right-10 h-28 w-28 rounded-full bg-sky-300/25 blur-2xl"
                />
            ) : null}

            <div className="relative z-10 flex items-start justify-between gap-2">
                <div>
                    <span
                        className="block text-2xl font-extrabold tracking-tight tabular-nums"
                        style={{ fontFamily: "var(--font-display)" }}
                    >
                        {option.label}
                    </span>
                    {badge ? (
                        <span
                            className={`mt-1 inline-flex rounded-md px-1.5 py-0.5 text-[10px] font-bold tracking-wide ${
                                selected
                                    ? "bg-white/18 text-white"
                                    : "bg-[#EFF5FF] text-[#1D5BFF]"
                            }`}
                            style={{ fontFamily: "var(--font-mono)" }}
                        >
                            {badge}
                        </span>
                    ) : null}
                </div>

                {selected ? (
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-white text-[#1D5BFF] shadow-sm">
                        <svg
                            aria-hidden="true"
                            className="h-4 w-4"
                            fill="none"
                            viewBox="0 0 24 24"
                        >
                            <path
                                className="check-stroke-draw"
                                d="M5 13L9.5 17.5L19 7.5"
                                stroke="currentColor"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                strokeWidth="3"
                            />
                        </svg>
                    </span>
                ) : !disabled ? (
                    <span className="h-5 w-5 shrink-0 rounded-full border-2 border-[#D4DFEF] transition-colors group-hover:border-[#1D5BFF]/50" />
                ) : null}
            </div>

            <div className="relative z-10 mt-4">
                <p
                    className={`text-xs font-bold tabular-nums ${
                        disabled
                            ? "text-[#9AA8C0]"
                            : selected
                                ? "text-white/95"
                                : "text-[#1E2E4A]"
                    }`}
                    style={{ fontFamily: "var(--font-mono)" }}
                >
                    {format?.resolution || (disabled ? "暂不可用" : "分辨率未知")}
                </p>
                <p
                    className={`mt-1 text-[11px] font-medium ${
                        disabled
                            ? "text-[#A7B4CA]"
                            : selected
                                ? "text-sky-100/90"
                                : "text-[#6B7E9C]"
                    }`}
                >
                    {disabled
                        ? "平台本次未返回该档位"
                        : [
                              format?.ext ? format.ext.toUpperCase() : "MP4",
                              fpsText,
                              sizeText || "大小待估算",
                          ]
                              .filter(Boolean)
                              .join(" · ")}
                </p>
            </div>
        </button>
    );
}
