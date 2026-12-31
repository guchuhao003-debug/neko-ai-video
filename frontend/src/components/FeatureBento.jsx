import {
    Cpu,
    Globe2,
    Layers,
    MonitorSmartphone,
    Sparkles,
    Zap,
} from "lucide-react";
import Reveal from "./motion/Reveal";
import SpotlightCard from "./motion/SpotlightCard";

const QUALITY_BARS = [
    { label: "360P", height: "34%", delay: "0ms" },
    { label: "480P", height: "50%", delay: "180ms" },
    { label: "720P", height: "68%", delay: "360ms" },
    { label: "1080P", height: "86%", delay: "540ms" },
    { label: "4K", height: "100%", delay: "720ms", highlight: true },
];

/**
 * Asymmetric 6-column Bento feature showcase with custom code-driven vector animations
 * and mouse-tracking cobalt spotlights.
 */
export default function FeatureBento({ ffmpegAvailable }) {
    return (
        <section id="features" className="relative scroll-mt-24 bg-white py-20 sm:py-24">
            <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
                <Reveal className="mx-auto max-w-2xl text-center">
                    <span
                        className="inline-flex items-center gap-2 rounded-full border border-[#1D5BFF]/15 bg-[#EFF5FF] px-3.5 py-1 text-xs font-extrabold tracking-wider text-[#1D5BFF] uppercase"
                        style={{ fontFamily: "var(--font-display)" }}
                    >
                        <Zap className="h-3.5 w-3.5" />
                        CORE ENGINE
                    </span>
                    <h2 className="mt-4 text-3xl font-black tracking-tight text-[#0A1629] sm:text-4xl">
                        为清晰度与稳定性打造的
                        <span className="text-[#1D5BFF]">现代解析引擎</span>
                    </h2>
                    <p className="mt-3 text-base font-medium leading-7 text-[#5A6C89]">
                        去繁就简的瓷白交互之下，是对多平台音视频流、防盗链代理与服务端融合转码的深度打磨。
                    </p>
                </Reveal>

                <div className="mt-12 grid grid-cols-1 gap-5 md:grid-cols-6">
                    {/* Bento 1: Wide multi-platform optical routing visualizer */}
                    <Reveal className="md:col-span-3" delay={40}>
                        <SpotlightCard className="h-full rounded-[26px] border border-[#0A1629]/8 bg-gradient-to-b from-white to-[#F7FAFF] p-7 shadow-[0_14px_40px_-24px_rgba(10,22,41,0.14)]">
                            <div className="flex h-full flex-col justify-between gap-6">
                                <div>
                                    <div className="flex items-center justify-between">
                                        <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#EFF5FF] text-[#1D5BFF]">
                                            <Globe2 className="h-5 w-5" />
                                        </span>
                                        <span
                                            className="rounded-full bg-[#EFF5FF] px-3 py-1 text-xs font-bold text-[#1D5BFF] tabular-nums"
                                            style={{ fontFamily: "var(--font-mono)" }}
                                        >
                                            1,800+ SITES
                                        </span>
                                    </div>
                                    <h3 className="mt-5 text-xl font-black text-[#0A1629]">
                                        全域平台智能路由
                                    </h3>
                                    <p className="mt-2 text-sm font-medium leading-6 text-[#5A6C89]">
                                        基于 yt-dlp 引擎并叠加 YouTube PO Token、B 站 try_look DASH 与抖音多级降级链路，自动选择最稳路径。
                                    </p>
                                </div>

                                {/* Animated SVG stream-convergence visual */}
                                <div className="relative overflow-hidden rounded-2xl border border-[#1D5BFF]/10 bg-white p-4">
                                    <svg
                                        aria-hidden="true"
                                        className="h-28 w-full"
                                        fill="none"
                                        viewBox="0 0 420 112"
                                    >
                                        <path
                                            d="M68 24 C 155 24, 175 56, 240 56"
                                            stroke="#DBE9FF"
                                            strokeWidth="2"
                                        />
                                        <path
                                            className="signal-dash"
                                            d="M68 24 C 155 24, 175 56, 240 56"
                                            stroke="#1D5BFF"
                                            strokeLinecap="round"
                                            strokeWidth="2.2"
                                        />
                                        <path
                                            d="M68 56 L 240 56"
                                            stroke="#DBE9FF"
                                            strokeWidth="2"
                                        />
                                        <path
                                            className="signal-dash"
                                            d="M68 56 L 240 56"
                                            stroke="#38BDF8"
                                            strokeLinecap="round"
                                            strokeWidth="2.2"
                                        />
                                        <path
                                            d="M68 88 C 155 88, 175 56, 240 56"
                                            stroke="#DBE9FF"
                                            strokeWidth="2"
                                        />
                                        <path
                                            className="signal-dash"
                                            d="M68 88 C 155 88, 175 56, 240 56"
                                            stroke="#1D5BFF"
                                            strokeLinecap="round"
                                            strokeWidth="2.2"
                                        />
                                        <path
                                            d="M300 56 L 372 56"
                                            stroke="#DBE9FF"
                                            strokeWidth="2.5"
                                        />
                                        <path
                                            className="signal-dash"
                                            d="M300 56 L 372 56"
                                            stroke="#1D5BFF"
                                            strokeLinecap="round"
                                            strokeWidth="2.5"
                                        />

                                        {/* Source platform pills */}
                                        {[
                                            { y: 12, label: "YouTube" },
                                            { y: 44, label: "Bilibili" },
                                            { y: 76, label: "Douyin" },
                                        ].map((node) => (
                                            <g key={node.label}>
                                                <rect
                                                    fill="#F6F9FF"
                                                    height="24"
                                                    rx="12"
                                                    stroke="#BFD7FF"
                                                    width="66"
                                                    x="4"
                                                    y={node.y}
                                                />
                                                <text
                                                    fill="#1E2E4A"
                                                    fontFamily="Outfit, sans-serif"
                                                    fontSize="10"
                                                    fontWeight="700"
                                                    textAnchor="middle"
                                                    x="37"
                                                    y={node.y + 15.5}
                                                >
                                                    {node.label}
                                                </text>
                                            </g>
                                        ))}

                                        {/* SaveAny Core Node */}
                                        <rect
                                            fill="#1D5BFF"
                                            height="44"
                                            rx="14"
                                            width="66"
                                            x="236"
                                            y="34"
                                        />
                                        <text
                                            fill="#FFFFFF"
                                            fontFamily="Outfit, sans-serif"
                                            fontSize="11"
                                            fontWeight="800"
                                            textAnchor="middle"
                                            x="269"
                                            y="59.5"
                                        >
                                            CORE
                                        </text>

                                        {/* Output MP4 pill */}
                                        <rect
                                            fill="#0A1629"
                                            height="30"
                                            rx="15"
                                            width="54"
                                            x="362"
                                            y="41"
                                        />
                                        <text
                                            fill="#FFFFFF"
                                            fontFamily="JetBrains Mono, monospace"
                                            fontSize="10"
                                            fontWeight="700"
                                            textAnchor="middle"
                                            x="389"
                                            y="59.5"
                                        >
                                            MP4
                                        </text>
                                    </svg>
                                </div>
                            </div>
                        </SpotlightCard>
                    </Reveal>

                    {/* Bento 2: Wide quality spectrum & FFmpeg fusion */}
                    <Reveal className="md:col-span-3" delay={110}>
                        <SpotlightCard className="h-full rounded-[26px] border border-[#0A1629]/8 bg-gradient-to-b from-white to-[#F7FAFF] p-7 shadow-[0_14px_40px_-24px_rgba(10,22,41,0.14)]">
                            <div className="flex h-full flex-col justify-between gap-6">
                                <div>
                                    <div className="flex items-center justify-between">
                                        <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#EFF5FF] text-[#1D5BFF]">
                                            <Layers className="h-5 w-5" />
                                        </span>
                                        <span
                                            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ring-1 ${
                                                ffmpegAvailable === true
                                                    ? "bg-emerald-50 text-emerald-700 ring-emerald-200/70"
                                                    : ffmpegAvailable === false
                                                        ? "bg-amber-50 text-amber-700 ring-amber-200/80"
                                                        : "bg-[#EFF5FF] text-[#1D5BFF] ring-[#1D5BFF]/18"
                                            }`}
                                        >
                                            <span
                                                className={`h-1.5 w-1.5 rounded-full ${
                                                    ffmpegAvailable === true
                                                        ? "bg-emerald-500"
                                                        : ffmpegAvailable === false
                                                            ? "bg-amber-500"
                                                            : "animate-pulse bg-[#1D5BFF]"
                                                }`}
                                            />
                                            {ffmpegAvailable === true
                                                ? "FFmpeg 融合就绪"
                                                : ffmpegAvailable === false
                                                    ? "FFmpeg 未检测到"
                                                    : "检测 FFmpeg 中"}
                                        </span>
                                    </div>
                                    <h3 className="mt-5 text-xl font-black text-[#0A1629]">
                                        多档清晰度与无损封装
                                    </h3>
                                    <p className="mt-2 text-sm font-medium leading-6 text-[#5A6C89]">
                                        横竖屏按短边精准归档 360P 至 1080P/4K，自动优选 H.264 兼容编码；DASH 音视频自动融合为即播 MP4。
                                    </p>
                                </div>

                                {/* Animated quality spectrum equalizer */}
                                <div className="rounded-2xl border border-[#1D5BFF]/10 bg-white px-5 pt-5 pb-4">
                                    <div className="flex h-24 items-end justify-between gap-3">
                                        {QUALITY_BARS.map((bar) => (
                                            <div
                                                className="flex h-full flex-1 flex-col items-center justify-end gap-2"
                                                key={bar.label}
                                            >
                                                <div className="flex w-full flex-1 items-end">
                                                    <div
                                                        className={`eq-bar w-full rounded-t-xl ${
                                                            bar.highlight
                                                                ? "bg-gradient-to-t from-[#1D5BFF] to-[#38BDF8] shadow-[0_8px_20px_-6px_rgba(29,91,255,0.55)]"
                                                                : "bg-gradient-to-t from-[#BFD7FF] to-[#DBE9FF]"
                                                        }`}
                                                        style={{
                                                            height: bar.height,
                                                            "--bar-delay": bar.delay,
                                                        }}
                                                    />
                                                </div>
                                                <span
                                                    className={`text-[11px] font-bold tabular-nums ${
                                                        bar.highlight
                                                            ? "text-[#1D5BFF]"
                                                            : "text-[#6B7E9C]"
                                                    }`}
                                                    style={{ fontFamily: "var(--font-mono)" }}
                                                >
                                                    {bar.label}
                                                </span>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            </div>
                        </SpotlightCard>
                    </Reveal>

                    {/* Bento 3: Anti-hotlink preview & safe download */}
                    <Reveal className="md:col-span-2" delay={170}>
                        <SpotlightCard className="h-full rounded-[26px] border border-[#0A1629]/8 bg-white p-6 shadow-[0_14px_40px_-24px_rgba(10,22,41,0.12)]">
                            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#EFF5FF] text-[#1D5BFF]">
                                <Cpu className="h-5 w-5" />
                            </span>
                            <h3 className="mt-5 text-lg font-black text-[#0A1629]">
                                极速解析与断流重试
                            </h3>
                            <p className="mt-2 text-sm font-medium leading-6 text-[#5A6C89]">
                                内置封面防盗链代理与多节点 CDN 自动容灾重试，校验流完整度，避免残片与坏档。
                            </p>
                            <div className="mt-5 flex items-center gap-2 text-xs font-bold text-[#1D5BFF]">
                                <span
                                    className="rounded-lg bg-[#EFF5FF] px-2.5 py-1"
                                    style={{ fontFamily: "var(--font-mono)" }}
                                >
                                    CDN FAILOVER
                                </span>
                                <span
                                    className="rounded-lg bg-[#F4F7FC] px-2.5 py-1 text-[#425575]"
                                    style={{ fontFamily: "var(--font-mono)" }}
                                >
                                    +FASTSTART
                                </span>
                            </div>
                        </SpotlightCard>
                    </Reveal>

                    {/* Bento 4: Cross-device responsive experience */}
                    <Reveal className="md:col-span-2" delay={230}>
                        <SpotlightCard className="h-full rounded-[26px] border border-[#0A1629]/8 bg-white p-6 shadow-[0_14px_40px_-24px_rgba(10,22,41,0.12)]">
                            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#EFF5FF] text-[#1D5BFF]">
                                <MonitorSmartphone className="h-5 w-5" />
                            </span>
                            <h3 className="mt-5 text-lg font-black text-[#0A1629]">
                                桌面与手机一致流畅
                            </h3>
                            <p className="mt-2 text-sm font-medium leading-6 text-[#5A6C89]">
                                零客户端安装，浏览器打开即可一键粘贴解析，全面适配触控大按钮与移动端视口。
                            </p>
                            <div className="mt-5 flex items-end gap-2.5 rounded-xl border border-[#1D5BFF]/10 bg-[#F7FAFF] px-3.5 py-2.5">
                                <div className="flex h-10 flex-1 flex-col justify-between rounded-lg border border-[#BFD7FF] bg-white p-1.5">
                                    <span className="h-1 w-8 rounded-full bg-[#1D5BFF]/70" />
                                    <div className="flex gap-1">
                                        <span className="h-3 flex-1 rounded-xs bg-[#EFF5FF]" />
                                        <span className="h-3 w-5 rounded-xs bg-[#1D5BFF]" />
                                    </div>
                                </div>
                                <div className="flex h-12 w-7 flex-col justify-between rounded-lg border border-[#1D5BFF]/30 bg-white p-1 shadow-xs">
                                    <span className="mx-auto h-0.5 w-3 rounded-full bg-[#BFD7FF]" />
                                    <span className="h-3.5 w-full rounded-xs bg-[#1D5BFF]" />
                                </div>
                            </div>
                        </SpotlightCard>
                    </Reveal>

                    {/* Bento 5: AI Video Summary roadmap preview */}
                    <Reveal className="md:col-span-2" delay={290}>
                        <SpotlightCard className="h-full rounded-[26px] border border-[#1D5BFF]/16 bg-gradient-to-br from-[#F4F8FF] via-white to-[#EFF5FF] p-6 shadow-[0_14px_40px_-24px_rgba(29,91,255,0.18)]">
                            <div className="flex items-center justify-between">
                                <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#1D5BFF] text-white shadow-[0_8px_20px_-6px_rgba(29,91,255,0.55)]">
                                    <Sparkles className="h-5 w-5" />
                                </span>
                                <span className="rounded-full bg-white px-2.5 py-1 text-[11px] font-bold text-[#1D5BFF] ring-1 ring-[#1D5BFF]/20">
                                    即将上线
                                </span>
                            </div>
                            <h3 className="mt-5 text-lg font-black text-[#0A1629]">
                                AI 视频智能总结
                            </h3>
                            <p className="mt-2 text-sm font-medium leading-6 text-[#5A6C89]">
                                即将支持自动字幕翻译、结构化要点提炼、章节时间轴与基于视频内容的即时问答。
                            </p>
                            <div className="mt-5 rounded-xl border border-[#1D5BFF]/12 bg-white/90 px-3.5 py-2.5">
                                <div className="flex items-center gap-1.5">
                                    {[12, 20, 14, 24, 16, 10, 18].map((h, i) => (
                                        <span
                                            className="eq-bar w-1 rounded-full bg-gradient-to-t from-[#1D5BFF] to-[#38BDF8]"
                                            key={i}
                                            style={{
                                                height: `${h}px`,
                                                "--bar-delay": `${i * 120}ms`,
                                            }}
                                        />
                                    ))}
                                    <span
                                        className="ml-auto text-[10px] font-bold text-[#1D5BFF]"
                                        style={{ fontFamily: "var(--font-mono)" }}
                                    >
                                        AI SUMMARY
                                    </span>
                                </div>
                            </div>
                        </SpotlightCard>
                    </Reveal>
                </div>
            </div>
        </section>
    );
}
