import { useEffect } from "react";
import { Check, Crown, ShieldCheck, X } from "lucide-react";

/**
 * Clean accessible modal for previewing Account / Pro roadmap actions.
 */
export default function InfoModal({ mode, onClose }) {
    useEffect(() => {
        if (!mode) {
            return undefined;
        }
        function onKeyDown(event) {
            if (event.key === "Escape") {
                onClose();
            }
        }
        window.addEventListener("keydown", onKeyDown);
        return () => window.removeEventListener("keydown", onKeyDown);
    }, [mode, onClose]);

    if (!mode) {
        return null;
    }

    const isPro = mode === "pro";

    return (
        <div
            aria-modal="true"
            className="fixed inset-0 z-50 flex items-center justify-center bg-[#0A1629]/45 p-4 backdrop-blur-sm"
            onClick={onClose}
            role="dialog"
        >
            <div
                className="panel-enter relative w-full max-w-md overflow-hidden rounded-[26px] border border-[#1D5BFF]/18 bg-white p-6 shadow-[0_32px_90px_-24px_rgba(10,22,41,0.4)]"
                onClick={(event) => event.stopPropagation()}
            >
                <div className="flex items-start justify-between gap-4">
                    <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#EFF5FF] text-[#1D5BFF]">
                        {isPro ? <Crown className="h-6 w-6" /> : <ShieldCheck className="h-6 w-6" />}
                    </span>
                    <button
                        aria-label="关闭弹窗"
                        className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-full text-[#6B7E9C] transition hover:bg-[#EFF5FF] hover:text-[#0A1629]"
                        onClick={onClose}
                        type="button"
                    >
                        <X className="h-4 w-4" />
                    </button>
                </div>

                <h3 className="mt-4 text-xl font-black text-[#0A1629]">
                    {isPro ? "SaveAny Pro 正在打磨中" : "当前免登录即可直接使用"}
                </h3>
                <p className="mt-2 text-sm font-medium leading-6 text-[#5A6C89]">
                    {isPro
                        ? "当前版本已开放全部核心解析与多档高清下载功能。专业版将聚焦批量队列、字幕 AI 翻译与视频摘要工作流。"
                        : "SaveAny MVP 阶段无需注册或绑定个人平台账号，直接在首页粘贴公开视频链接即可开始解析和下载。"}
                </p>

                <div className="mt-5 space-y-2.5 rounded-2xl bg-[#F7FAFF] p-4">
                    {(isPro
                        ? ["批量多链接并发下载", "AI 字幕双语翻译与导出", "视频核心内容自动总结"]
                        : ["支持 YouTube / Bilibili / 抖音 / TikTok", "免 Cookie 公开视频高清解析", "FFmpeg 服务端自动融合音视频"]
                    ).map((item) => (
                        <div className="flex items-center gap-2.5 text-xs font-bold text-[#1E2E4A]" key={item}>
                            <span className="flex h-4 w-4 items-center justify-center rounded-full bg-[#1D5BFF] text-white">
                                <Check className="h-2.5 w-2.5" />
                            </span>
                            <span>{item}</span>
                        </div>
                    ))}
                </div>

                <button
                    className="mt-6 inline-flex h-11 w-full cursor-pointer items-center justify-center rounded-full bg-[#1D5BFF] text-sm font-extrabold text-white shadow-[0_10px_24px_-8px_rgba(29,91,255,0.65)] transition hover:bg-[#1344D8] active:scale-[0.99]"
                    onClick={onClose}
                    type="button"
                >
                    知道了，去解析视频
                </button>
            </div>
        </div>
    );
}
