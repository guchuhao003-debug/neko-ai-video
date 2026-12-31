import { useEffect, useMemo, useRef, useState } from "react";
import { ShieldCheck, Sparkles, Zap } from "lucide-react";
import AnalyzeForm from "./components/AnalyzeForm";
import FeatureBento from "./components/FeatureBento";
import Header from "./components/Header";
import InfoModal from "./components/InfoModal";
import OpticalFlowCanvas from "./components/motion/OpticalFlowCanvas";
import ParsingScanner from "./components/ParsingScanner";
import PlatformMarquee from "./components/PlatformMarquee";
import ResultWorkbench from "./components/ResultWorkbench";
import StrategyAndPro from "./components/StrategyAndPro";
import { getJson, postJson } from "./lib/api";
import {
    addDouyinFallbackFormats,
    buildQualityOptions,
    isVideoFormat,
} from "./lib/formatOptions";
import { detectPlatformFromUrl, extractVideoUrl } from "./lib/platformDetector";
import {
    getDownloadAvailability,
    getInlineResultMode,
    isDownloadBusy,
    pollDownload,
} from "./lib/resultPanel";

const HERO_METRICS = [
    { icon: Sparkles, label: "1800+ 平台支持" },
    { icon: Zap, label: "DASH 音画无损融合" },
    { icon: ShieldCheck, label: "免前端 Cookie 安全架构" },
];

/**
 * Picks the best visible quality card for the next download request.
 */
function pickDefaultFormatId(video) {
    const qualityOptions = buildQualityOptions(video?.formats || []);
    const defaultQuality = [...qualityOptions].reverse().find((option) => option.available);
    if (defaultQuality?.format?.format_id) {
        return defaultQuality.format.format_id;
    }
    return (video?.formats || []).find(isVideoFormat)?.format_id || "";
}

/**
 * Main React app for SaveAny — minimalist blue & white optical video downloader.
 */
export default function App() {
    const [url, setUrl] = useState("");
    const [video, setVideo] = useState(null);
    const [task, setTask] = useState(null);
    const [formatId, setFormatId] = useState("");
    const [writeSubtitles, setWriteSubtitles] = useState(false);
    const [autoSubtitles, setAutoSubtitles] = useState(false);
    const [isAnalyzing, setIsAnalyzing] = useState(false);
    const [isStarting, setIsStarting] = useState(false);
    const [error, setError] = useState("");
    const [healthState, setHealthState] = useState("checking");
    const [ffmpegAvailable, setFfmpegAvailable] = useState(null);
    const [platformLimitConfig, setPlatformLimitConfig] = useState({});
    const [modalMode, setModalMode] = useState(null);
    const requestVersion = useRef(0);

    const displayVideo = useMemo(() => addDouyinFallbackFormats(video), [video]);
    const canDownload = getDownloadAvailability({ isStarting, url, video: displayVideo, task });
    const isBusy = isDownloadBusy({ isStarting, task });
    const completedFileUrl = task?.status === "completed" ? `/api/files/${task.task_id}` : "";
    const detectedPlatform = useMemo(() => detectPlatformFromUrl(url), [url]);
    const inlineMode = getInlineResultMode({ isAnalyzing, task, video: displayVideo });

    const canvasMode = isAnalyzing
        ? "analyzing"
        : task?.status === "completed"
            ? "completed"
            : task && task.status !== "failed"
                ? "downloading"
                : "idle";

    useEffect(() => {
        let cancelled = false;
        let retryTimer = 0;
        let attempts = 0;

        async function fetchHealth() {
            try {
                const payload = await getJson("/api/health");
                if (cancelled) {
                    return;
                }
                setHealthState(payload?.ok ? "online" : "offline");
                setFfmpegAvailable(Boolean(payload?.ffmpeg_available));
                setPlatformLimitConfig(payload?.platform_limit_config || {});
            } catch {
                if (cancelled) {
                    return;
                }
                attempts += 1;
                if (attempts < 4) {
                    retryTimer = window.setTimeout(fetchHealth, 1500);
                } else {
                    setHealthState("offline");
                    setFfmpegAvailable(false);
                    setPlatformLimitConfig({});
                }
            }
        }

        fetchHealth();
        return () => {
            cancelled = true;
            if (retryTimer) {
                window.clearTimeout(retryTimer);
            }
        };
    }, []);

    useEffect(() => {
        if (!task?.task_id || ["completed", "failed"].includes(task.status)) {
            return undefined;
        }

        return pollDownload(task.task_id, getJson, setTask);
    }, [task?.task_id]);

    const recommendedFormats = useMemo(() => {
        if (!displayVideo?.formats?.length) {
            return [];
        }
        return displayVideo.formats.filter(isVideoFormat);
    }, [displayVideo]);

    /**
     * Discard stale requests, formats and download links when the input changes.
     */
    function handleUrlChange(value) {
        if (isBusy) {
            return;
        }
        requestVersion.current += 1;
        setUrl(value);
        setVideo(null);
        setTask(null);
        setFormatId("");
        setError("");
        setIsStarting(false);
        setIsAnalyzing(false);
    }

    /**
     * Calls the backend analyzer and refreshes the inline result workbench.
     */
    async function handleAnalyze(event) {
        event.preventDefault();
        if (isBusy || isAnalyzing) {
            return;
        }
        const link = extractVideoUrl(url);
        if (!link) {
            setError("请输入有效的视频链接");
            return;
        }
        const version = ++requestVersion.current;
        setUrl(link);
        setError("");
        setTask(null);
        setVideo(null);
        setIsAnalyzing(true);

        try {
            const payload = await postJson("/api/analyze", { url: link });
            if (version !== requestVersion.current) {
                return;
            }
            setVideo(payload);
            setFormatId(pickDefaultFormatId(payload));
            if (healthState !== "online") {
                getJson("/api/health")
                    .then((health) => {
                        setHealthState(health?.ok ? "online" : "offline");
                        setFfmpegAvailable(Boolean(health?.ffmpeg_available));
                        setPlatformLimitConfig(health?.platform_limit_config || {});
                    })
                    .catch(() => {});
            }
        } catch (analyzeError) {
            if (version === requestVersion.current) {
                setError(analyzeError.message);
            }
        } finally {
            if (version === requestVersion.current) {
                setIsAnalyzing(false);
            }
        }
    }

    /**
     * Creates a background download task with the selected options.
     */
    async function handleDownload() {
        if (!canDownload) {
            return;
        }
        const version = requestVersion.current;
        setError("");
        setTask(null);
        setIsStarting(true);

        try {
            const payload = await postJson("/api/download", {
                url,
                format_id: formatId || pickDefaultFormatId(displayVideo) || null,
                write_subtitles: writeSubtitles,
                auto_subtitles: autoSubtitles,
                subtitle_langs: ["zh-Hans", "zh", "en"],
            });
            if (version === requestVersion.current) {
                setTask(payload);
            }
        } catch (downloadError) {
            if (version === requestVersion.current) {
                setError(downloadError.message);
            }
        } finally {
            if (version === requestVersion.current) {
                setIsStarting(false);
            }
        }
    }

    return (
        <div className="min-h-dvh overflow-x-clip bg-white text-[#0A1629]">
            <Header
                ffmpegAvailable={ffmpegAvailable}
                healthState={healthState}
                onOpenModal={setModalMode}
            />

            <main>
                {/* Optical Blue & White Hero Stage */}
                <section
                    id="top"
                    className="relative scroll-mt-24 overflow-hidden bg-gradient-to-b from-[#F4F8FF] via-[#FAFCFF] to-white pt-10 pb-16 sm:pt-14 sm:pb-20 lg:pt-16 lg:pb-24"
                >
                    {/* Architectural dot matrix & interactive 60fps canvas flow */}
                    <div
                        aria-hidden="true"
                        className="bg-architectural-grid pointer-events-none absolute inset-0 opacity-60"
                        style={{
                            maskImage:
                                "radial-gradient(ellipse 80% 70% at 50% 35%, black 35%, transparent 100%)",
                            WebkitMaskImage:
                                "radial-gradient(ellipse 80% 70% at 50% 35%, black 35%, transparent 100%)",
                        }}
                    />
                    <OpticalFlowCanvas mode={canvasMode} progress={task?.progress ?? 0} />

                    <div className="relative z-10 mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
                        <div className="mx-auto max-w-4xl text-center">
                            <div
                                className="hero-enter inline-flex items-center gap-2.5 rounded-full border border-[#1D5BFF]/18 bg-white/90 px-4 py-1.5 text-xs font-bold text-[#1E2E4A] shadow-[0_8px_24px_-12px_rgba(29,91,255,0.28)] backdrop-blur-md"
                                style={{ "--delay": "40ms" }}
                            >
                                <span className="relative flex h-2 w-2">
                                    <span className="pulse-halo absolute inline-flex h-full w-full rounded-full text-[#1D5BFF]" />
                                    <span className="relative inline-flex h-2 w-2 rounded-full bg-[#1D5BFF]" />
                                </span>
                                <span>光学级在线视频解析引擎 · 永久免费开放</span>
                            </div>

                            <h1
                                className="hero-enter mx-auto mt-6 max-w-4xl text-4xl font-black tracking-tight text-[#0A1629] leading-[1.16] sm:text-5xl lg:text-[62px]"
                                style={{ "--delay": "110ms", fontFamily: "var(--font-display)" }}
                            >
                                <span className="inline-block">万能视频解析</span>
                                <span className="hidden sm:inline">，</span>
                                <br className="sm:hidden" />
                                <span className="inline-block whitespace-nowrap bg-gradient-to-r from-[#1D5BFF] via-[#2B78FF] to-[#0EA5E9] bg-clip-text text-transparent">
                                    一触即存
                                </span>
                            </h1>

                            <p
                                className="hero-enter mx-auto mt-5 max-w-2xl text-base font-medium leading-8 text-[#526582] sm:text-lg"
                                style={{ "--delay": "180ms" }}
                            >
                                粘贴任意公开视频链接，自动识别平台并提取最佳音视频源流。
                                支持 YouTube、Bilibili、抖音、TikTok 等 1800+ 站点，清晰度自由切换。
                            </p>

                            <div className="hero-enter" style={{ "--delay": "240ms" }}>
                                <AnalyzeForm
                                    error={error}
                                    isAnalyzing={isAnalyzing}
                                    isBusy={isBusy}
                                    onSubmit={handleAnalyze}
                                    setUrl={handleUrlChange}
                                    url={url}
                                />
                            </div>

                            {/* Subtle credibility metrics when result panel is collapsed */}
                            {inlineMode === "hidden" ? (
                                <div
                                    className="hero-enter mt-10 flex flex-wrap items-center justify-center gap-x-8 gap-y-3 text-xs font-semibold text-[#5A6C89]"
                                    style={{ "--delay": "310ms" }}
                                >
                                    {HERO_METRICS.map((metric) => {
                                        const Icon = metric.icon;
                                        return (
                                            <span
                                                className="inline-flex items-center gap-2"
                                                key={metric.label}
                                            >
                                                <Icon className="h-3.5 w-3.5 text-[#1D5BFF]" />
                                                <span>{metric.label}</span>
                                            </span>
                                        );
                                    })}
                                </div>
                            ) : null}
                        </div>

                        {/* Inline Parsing Scanner or Cinema Result Workbench */}
                        {inlineMode === "loading" ? (
                            <ParsingScanner platformName={detectedPlatform?.name} />
                        ) : null}

                        {inlineMode === "result" ? (
                            <ResultWorkbench
                                autoSubtitles={autoSubtitles}
                                canDownload={canDownload}
                                completedFileUrl={completedFileUrl}
                                ffmpegAvailable={ffmpegAvailable}
                                formatId={formatId}
                                formats={recommendedFormats}
                                isStarting={isStarting}
                                onDownload={handleDownload}
                                platformLimitConfig={platformLimitConfig}
                                setAutoSubtitles={setAutoSubtitles}
                                setFormatId={(value) => {
                                    if (value !== formatId) {
                                        setTask(null);
                                        setFormatId(value);
                                    }
                                }}
                                setWriteSubtitles={setWriteSubtitles}
                                task={task}
                                video={displayVideo}
                                writeSubtitles={writeSubtitles}
                            />
                        ) : null}
                    </div>
                </section>

                <PlatformMarquee />
                <FeatureBento ffmpegAvailable={ffmpegAvailable} />
                <StrategyAndPro
                    onOpenModal={setModalMode}
                    platformLimitConfig={platformLimitConfig}
                />
            </main>

            <InfoModal mode={modalMode} onClose={() => setModalMode(null)} />
        </div>
    );
}
