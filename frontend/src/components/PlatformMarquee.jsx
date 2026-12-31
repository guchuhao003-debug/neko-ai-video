const ROW_ONE = [
    { name: "YouTube", spec: "4K / PO Token" },
    { name: "Bilibili", spec: "1080P+ DASH" },
    { name: "抖音 Douyin", spec: "无水印多档" },
    { name: "TikTok", spec: "高清直链" },
    { name: "Twitter / X", spec: "极速提取" },
    { name: "Instagram", spec: "Reels / 1080P" },
    { name: "Vimeo", spec: "高码率母流" },
    { name: "小红书", spec: "公开视频" },
    { name: "Twitch", spec: "回放片段" },
    { name: "SoundCloud", spec: "高保真音频" },
];

/**
 * Edge-faded minimalist blue-and-white platform stream marquee.
 */
export default function PlatformMarquee() {
    const items = [...ROW_ONE, ...ROW_ONE];

    return (
        <div
            aria-label="支持的主流平台列表"
            className="marquee-viewport relative overflow-hidden border-y border-[#0A1629]/6 bg-[#F8FBFF]/80 py-4"
            style={{
                maskImage:
                    "linear-gradient(90deg, transparent, black 10%, black 90%, transparent)",
                WebkitMaskImage:
                    "linear-gradient(90deg, transparent, black 10%, black 90%, transparent)",
            }}
        >
            <div className="marquee-track items-center gap-3">
                {items.map((item, index) => (
                    <div
                        className="flex shrink-0 items-center gap-2.5 rounded-full border border-[#1D5BFF]/10 bg-white px-4 py-2 shadow-[0_2px_10px_-4px_rgba(29,91,255,0.12)]"
                        key={`${item.name}-${index}`}
                    >
                        <span className="h-1.5 w-1.5 rounded-full bg-[#1D5BFF]" />
                        <span
                            className="text-sm font-bold text-[#0A1629]"
                            style={{ fontFamily: "var(--font-display)" }}
                        >
                            {item.name}
                        </span>
                        <span
                            className="text-[11px] font-semibold text-[#6B7E9C]"
                            style={{ fontFamily: "var(--font-mono)" }}
                        >
                            {item.spec}
                        </span>
                    </div>
                ))}
            </div>
        </div>
    );
}
