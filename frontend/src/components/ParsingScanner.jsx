import { useEffect, useState } from "react";
import { Check, Film, Loader2, Radio, Sparkles } from "lucide-react";

const SCAN_STAGES = [
    "正在连接目标平台节点",
    "提取封面、标题与元数据",
    "匹配最佳清晰度与音视频轨道",
];

/**
 * Optical scan skeleton matching ResultWorkbench geometry to avoid layout shifts.
 */
export default function ParsingScanner({ platformName }) {
    const [stageIndex, setStageIndex] = useState(0);

    useEffect(() => {
        setStageIndex(0);
        const timer = window.setInterval(() => {
            setStageIndex((current) => (current < SCAN_STAGES.length - 1 ? current + 1 : current));
        }, 950);
        return () => window.clearInterval(timer);
    }, [platformName]);

    return (
        <section
            aria-live="polite"
            className="panel-enter mx-auto mt-10 max-w-5xl text-left"
            role="status"
        >
            <div className="overflow-hidden rounded-[28px] border border-[#1D5BFF]/16 bg-white/95 shadow-[0_28px_80px_-28px_rgba(29,91,255,0.2)] backdrop-blur-xl">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#0A1629]/6 bg-gradient-to-r from-[#EFF5FF] via-white to-[#F4F9FF] px-6 py-4">
                    <div className="flex items-center gap-3">
                        <span className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-[#1D5BFF] text-white shadow-[0_8px_20px_-6px_rgba(29,91,255,0.65)]">
                            <Loader2 className="h-5 w-5 animate-spin" />
                        </span>
                        <div>
                            <p className="text-base font-extrabold text-[#0A1629]">
                                正在解析视频流
                                {platformName ? ` · ${platformName}` : ""}
                            </p>
                            <p className="text-xs font-semibold text-[#6B7E9C]">
                                光学解析管道已启动，完成后结果将在此无缝展开
                            </p>
                        </div>
                    </div>

                    <span className="inline-flex items-center gap-1.5 rounded-full border border-[#1D5BFF]/20 bg-white px-3.5 py-1.5 text-xs font-bold text-[#1D5BFF]">
                        <Radio className="h-3.5 w-3.5 animate-pulse" />
                        <span>LIVE EXTRACT</span>
                    </span>
                </div>

                <div className="p-6">
                    <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
                        {/* Optical scanline thumbnail placeholder */}
                        <div className="relative aspect-video overflow-hidden rounded-2xl border border-[#1D5BFF]/15 bg-gradient-to-br from-[#0A1E4F] via-[#0F2C74] to-[#1344D8]">
                            <div className="bg-fine-lines absolute inset-0 opacity-40" />
                            {/* Corner optical viewfinders */}
                            <span className="absolute top-3 left-3 h-4 w-4 border-t-2 border-l-2 border-sky-300/70" />
                            <span className="absolute top-3 right-3 h-4 w-4 border-t-2 border-r-2 border-sky-300/70" />
                            <span className="absolute bottom-3 left-3 h-4 w-4 border-b-2 border-l-2 border-sky-300/70" />
                            <span className="absolute right-3 bottom-3 h-4 w-4 border-r-2 border-b-2 border-sky-300/70" />

                            <div className="scanline-beam absolute inset-x-0 top-0 h-16" />

                            <div className="relative z-10 flex h-full flex-col items-center justify-center gap-2 text-white/90">
                                <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/10 ring-1 ring-white/20 backdrop-blur">
                                    <Film className="h-6 w-6 text-sky-200" />
                                </span>
                                <span
                                    className="text-xs font-semibold tracking-wider text-sky-100/85"
                                    style={{ fontFamily: "var(--font-mono)" }}
                                >
                                    SCANNING STREAM...
                                </span>
                            </div>
                        </div>

                        {/* Live pipeline stages + metadata skeletons */}
                        <div className="flex flex-col justify-between gap-5">
                            <div className="space-y-3">
                                {SCAN_STAGES.map((stage, index) => {
                                    const completed = index < stageIndex;
                                    const active = index === stageIndex;
                                    return (
                                        <div
                                            className={`flex items-center gap-3 rounded-xl border px-3.5 py-2.5 text-sm font-semibold transition-all duration-300 ${
                                                active
                                                    ? "border-[#1D5BFF]/25 bg-[#EFF5FF] text-[#1D5BFF]"
                                                    : completed
                                                        ? "border-[#1D5BFF]/10 bg-white text-[#0A1629]"
                                                        : "border-transparent bg-[#F8FBFF] text-[#8A9BB8]"
                                            }`}
                                            key={stage}
                                        >
                                            <span
                                                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs ${
                                                    completed
                                                        ? "bg-[#1D5BFF] text-white"
                                                        : active
                                                            ? "bg-white text-[#1D5BFF] ring-1 ring-[#1D5BFF]/30"
                                                            : "bg-[#E6EEF9] text-[#8A9BB8]"
                                                }`}
                                            >
                                                {completed ? (
                                                    <Check className="h-3.5 w-3.5" />
                                                ) : active ? (
                                                    <Sparkles className="h-3 w-3 animate-pulse" />
                                                ) : (
                                                    index + 1
                                                )}
                                            </span>
                                            <span>{stage}</span>
                                        </div>
                                    );
                                })}
                            </div>

                            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                                {[0, 1, 2, 3].map((slot) => (
                                    <div
                                        className="skeleton-shimmer h-14 rounded-xl"
                                        key={slot}
                                    />
                                ))}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </section>
    );
}
