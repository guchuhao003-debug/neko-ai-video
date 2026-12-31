import { AlertTriangle, ArrowDownToLine, Check, FileCheck2, RotateCcw } from "lucide-react";
import MagneticButton from "./motion/MagneticButton";

const STEPS = [
    { id: "connect", label: "连接节点" },
    { id: "download", label: "拉取流媒体" },
    { id: "process", label: "封装 / 转码" },
    { id: "done", label: "就绪保存" },
];

/**
 * Resolves the active step index (0..3) from backend task state.
 */
function resolveStepIndex(task, progress) {
    if (!task) {
        return 0;
    }
    if (task.status === "completed") {
        return 3;
    }
    if (task.status === "processing" || progress >= 92) {
        return 2;
    }
    if (task.status === "running" && progress > 3) {
        return 1;
    }
    return 0;
}

/**
 * Converts raw task messages to concise Chinese copy when needed.
 */
function formatTaskMessage(task) {
    if (!task?.message) {
        return "等待开始";
    }
    const map = {
        "Waiting to start": "等待开始",
        下载完成: "下载完成，可立即保存到本地",
        下载失败: "下载任务失败",
    };
    return map[task.message] || task.message;
}

/**
 * Liquid-stream download progress panel with step indicators and completion celebration.
 */
export default function TaskProgressPanel({ completedFileUrl, onRetry, progress, task }) {
    if (!task) {
        return null;
    }

    const clamped = Math.min(100, Math.max(0, Number(progress) || 0));
    const isCompleted = task.status === "completed";
    const isFailed = task.status === "failed";
    const activeStep = resolveStepIndex(task, clamped);

    return (
        <div
            className={`panel-enter mt-5 overflow-hidden rounded-2xl border p-5 transition-colors duration-300 ${
                isFailed
                    ? "border-rose-200 bg-rose-50/75"
                    : isCompleted
                        ? "border-[#1D5BFF]/25 bg-gradient-to-br from-[#F2F7FF] via-white to-[#EFFAF5]"
                        : "border-[#1D5BFF]/18 bg-[#F6F9FF]"
            }`}
        >
            <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                    {isCompleted ? (
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-500 text-white shadow-[0_8px_20px_-6px_rgba(16,185,129,0.65)]">
                            <svg aria-hidden="true" className="h-5 w-5" fill="none" viewBox="0 0 24 24">
                                <path
                                    className="check-stroke-draw"
                                    d="M5 13L9.5 17.5L19 7.5"
                                    stroke="currentColor"
                                    strokeLinecap="round"
                                    strokeLinejoin="round"
                                    strokeWidth="2.8"
                                />
                            </svg>
                        </span>
                    ) : isFailed ? (
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-rose-500 text-white">
                            <AlertTriangle className="h-4 w-4" />
                        </span>
                    ) : (
                        <span className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#1D5BFF] text-white">
                            <span className="h-2.5 w-2.5 animate-ping rounded-full bg-white/80" />
                            <span className="absolute h-2.5 w-2.5 rounded-full bg-white" />
                        </span>
                    )}

                    <div>
                        <p
                            className={`text-sm font-extrabold ${
                                isFailed ? "text-rose-800" : "text-[#0A1629]"
                            }`}
                        >
                            {formatTaskMessage(task)}
                        </p>
                        {task.file_name ? (
                            <p className="mt-0.5 flex items-center gap-1.5 text-xs font-medium text-[#6B7E9C]">
                                <FileCheck2 className="h-3.5 w-3.5 text-[#1D5BFF]" />
                                <span className="max-w-xs truncate sm:max-w-md">{task.file_name}</span>
                            </p>
                        ) : null}
                    </div>
                </div>

                <span
                    className={`text-lg font-extrabold tabular-nums sm:text-xl ${
                        isFailed
                            ? "rounded-full bg-rose-100 px-3 py-0.5 text-xs tracking-wide text-rose-700"
                            : isCompleted
                                ? "text-emerald-600"
                                : "text-[#1D5BFF]"
                    }`}
                    style={{ fontFamily: "var(--font-mono)" }}
                >
                    {isFailed ? "已中断" : `${Math.round(clamped)}%`}
                </span>
            </div>

            {/* Liquid optical progress track */}
            <div className="relative mt-4 h-3 overflow-hidden rounded-full bg-white ring-1 ring-[#1D5BFF]/10">
                <div
                    className={`relative h-full rounded-full transition-[width] duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] ${
                        isFailed
                            ? "bg-rose-400/80"
                            : isCompleted
                                ? "bg-gradient-to-r from-[#1D5BFF] to-emerald-500"
                                : "progress-stream-fill"
                    }`}
                    style={{ width: `${isFailed ? 100 : clamped}%` }}
                >
                    {!isCompleted && !isFailed ? (
                        <div className="progress-stripes absolute inset-0 opacity-75" />
                    ) : null}
                </div>
            </div>

            {/* Pipeline step strip */}
            {!isFailed ? (
                <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                    {STEPS.map((step, index) => {
                        const done = isCompleted || index < activeStep;
                        const current = !isCompleted && index === activeStep;
                        return (
                            <div
                                className={`flex items-center gap-2 rounded-xl px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                                    done
                                        ? "bg-white text-[#0A1629] shadow-[0_1px_4px_rgba(10,22,41,0.05)]"
                                        : current
                                            ? "bg-[#1D5BFF]/10 text-[#1D5BFF]"
                                            : "text-[#8A9BB8]"
                                }`}
                                key={step.id}
                            >
                                <span
                                    className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] ${
                                        done
                                            ? "bg-emerald-500 text-white"
                                            : current
                                                ? "bg-[#1D5BFF] text-white"
                                                : "bg-[#DCE5F4] text-[#778AA8]"
                                    }`}
                                >
                                    {done ? <Check className="h-2.5 w-2.5" /> : index + 1}
                                </span>
                                <span className="truncate">{step.label}</span>
                            </div>
                        );
                    })}
                </div>
            ) : null}

            {isFailed ? (
                <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <p className="text-sm font-semibold leading-6 text-rose-700">{task.error}</p>
                    {onRetry ? (
                        <button
                            className="inline-flex h-10 shrink-0 cursor-pointer items-center justify-center gap-2 rounded-full bg-white px-4 text-xs font-bold text-rose-700 shadow-xs ring-1 ring-rose-200 transition hover:bg-rose-100"
                            onClick={onRetry}
                            type="button"
                        >
                            <RotateCcw className="h-3.5 w-3.5" />
                            重试下载
                        </button>
                    ) : null}
                </div>
            ) : null}

            {completedFileUrl ? (
                <div className="mt-4">
                    <a
                        className="btn-sheen group inline-flex h-13 w-full items-center justify-center gap-2.5 rounded-full bg-gradient-to-r from-[#1D5BFF] via-[#1B57F5] to-emerald-500 px-6 text-sm font-extrabold text-white shadow-[0_14px_30px_-10px_rgba(29,91,255,0.55)] transition-transform duration-200 hover:scale-[1.005] active:scale-[0.99]"
                        href={completedFileUrl}
                    >
                        <ArrowDownToLine className="h-4 w-4 transition-transform duration-200 group-hover:translate-y-0.5" />
                        <span>立即保存到本地设备</span>
                    </a>
                </div>
            ) : null}
        </div>
    );
}
