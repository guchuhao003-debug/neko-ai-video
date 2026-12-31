import {
    Check,
    ChevronRight,
    Crown,
    Lock,
    Server,
    ShieldCheck,
    Sliders,
} from "lucide-react";
import Reveal from "./motion/Reveal";
import SpotlightCard from "./motion/SpotlightCard";
import MagneticButton from "./motion/MagneticButton";

const PRO_BENEFITS = [
    "高并发批量链接队列解析与打包",
    "多语种 AI 字幕翻译与 SRT / VTT 导出",
    "一键生成视频精华摘要与思维导图",
    "更长下载任务保留与断点续传记录",
];

/**
 * Live server-side strategy showcase + high-contrast midnight-cobalt Pro card + footer.
 */
export default function StrategyAndPro({ onOpenModal, platformLimitConfig = {} }) {
    const strategies = [
        {
            title: "YouTube PO Token 服务",
            desc: "服务端自动托管 bgutil Provider，减少机器人校验拦截，无需前端输入凭据。",
            active: Boolean(
                platformLimitConfig.youtube_pot_provider
                || platformLimitConfig.youtube_po_token,
            ),
            activeText: "服务已运行",
            idleText: "按需启用",
        },
        {
            title: "平台隔离凭据（Cookie）",
            desc: "仅限部署方通过环境变量配置 HTTPS 专属服务账号，禁止跨重定向泄露。",
            active: Boolean(
                platformLimitConfig.cookies_file
                || platformLimitConfig.bilibili_cookie_file
                || platformLimitConfig.bilibili_cookie_header
                || platformLimitConfig.douyin_cookie_file
                || platformLimitConfig.douyin_cookie_header,
            ),
            activeText: "已配置",
            idleText: "默认关闭",
        },
        {
            title: "抖音多清晰度与代理通道",
            desc: "支持公开码率元数据接口与匿名分享页降级，同时支持地区代理配置。",
            active: Boolean(
                platformLimitConfig.douyin_metadata_api
                || platformLimitConfig.proxy,
            ),
            activeText: "通道可用",
            idleText: "基础模式",
        },
        {
            title: "DRM 与付费墙合规边界",
            desc: "严格遵循合法使用边界，不提供任何 DRM 破解或付费内容绕过能力。",
            active: false,
            locked: true,
            idleText: "严格不支持",
        },
    ];

    return (
        <>
            <section
                id="strategy"
                className="relative scroll-mt-24 border-t border-[#0A1629]/6 bg-gradient-to-b from-[#F8FBFF] to-white py-20 sm:py-24"
            >
                <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
                    <div className="grid items-stretch gap-6 lg:grid-cols-12">
                        {/* Left: Server-side platform strategy architecture */}
                        <Reveal className="lg:col-span-7">
                            <SpotlightCard className="h-full rounded-[28px] border border-[#0A1629]/8 bg-white p-7 shadow-[0_18px_50px_-28px_rgba(10,22,41,0.14)] sm:p-8">
                                <div className="flex flex-wrap items-center justify-between gap-4">
                                    <div className="flex items-center gap-3.5">
                                        <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#0A1629] text-white shadow-sm">
                                            <ShieldCheck className="h-6 w-6" />
                                        </span>
                                        <div>
                                            <h2 className="text-xl font-black text-[#0A1629] sm:text-2xl">
                                                平台限制与安全隔离策略
                                            </h2>
                                            <p className="mt-0.5 text-sm font-medium text-[#5A6C89]">
                                                所有高阶能力均在服务端按需托管，不向用户索取个人账号
                                            </p>
                                        </div>
                                    </div>
                                    <span className="inline-flex items-center gap-1.5 rounded-full border border-[#1D5BFF]/15 bg-[#EFF5FF] px-3 py-1 text-xs font-bold text-[#1D5BFF]">
                                        <Server className="h-3.5 w-3.5" />
                                        实时同步后端状态
                                    </span>
                                </div>

                                <div className="mt-7 grid gap-3.5 sm:grid-cols-2">
                                    {strategies.map((item) => (
                                        <div
                                            className="flex flex-col justify-between rounded-2xl border border-[#0A1629]/7 bg-[#F8FBFF] p-4 transition-colors hover:border-[#1D5BFF]/20 hover:bg-[#F2F7FF]"
                                            key={item.title}
                                        >
                                            <div>
                                                <div className="flex items-center justify-between gap-2">
                                                    <span className="flex items-center gap-1.5 text-sm font-extrabold text-[#0A1629]">
                                                        {item.locked ? (
                                                            <Lock className="h-3.5 w-3.5 text-rose-500" />
                                                        ) : (
                                                            <Sliders className="h-3.5 w-3.5 text-[#1D5BFF]" />
                                                        )}
                                                        {item.title}
                                                    </span>
                                                </div>
                                                <p className="mt-2 text-xs font-medium leading-6 text-[#5A6C89]">
                                                    {item.desc}
                                                </p>
                                            </div>

                                            <div className="mt-4">
                                                <span
                                                    className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                                                        item.locked
                                                            ? "bg-rose-50 text-rose-600 ring-1 ring-rose-200/80"
                                                            : item.active
                                                                ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200/80"
                                                                : "bg-white text-[#6B7E9C] ring-1 ring-[#0A1629]/10"
                                                    }`}
                                                >
                                                    <span
                                                        className={`h-1.5 w-1.5 rounded-full ${
                                                            item.locked
                                                                ? "bg-rose-500"
                                                                : item.active
                                                                    ? "bg-emerald-500"
                                                                    : "bg-[#9AA8C0]"
                                                        }`}
                                                    />
                                                    {item.active ? item.activeText : item.idleText}
                                                </span>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            </SpotlightCard>
                        </Reveal>

                        {/* Right: Midnight-Cobalt Pro card */}
                        <Reveal className="lg:col-span-5" delay={110}>
                            <section
                                id="pricing"
                                className="optical-beam-ring relative flex h-full flex-col justify-between overflow-hidden rounded-[28px] bg-gradient-to-br from-[#0A1629] via-[#0E2457] to-[#1344D8] p-7 text-white shadow-[0_28px_70px_-24px_rgba(19,68,216,0.55)] sm:p-8"
                                data-active="true"
                            >
                                {/* Ambient radial cobalt bloom */}
                                <span
                                    aria-hidden="true"
                                    className="pointer-events-none absolute -top-24 -right-20 h-64 w-64 rounded-full bg-[#38BDF8]/25 blur-3xl"
                                />
                                <span
                                    aria-hidden="true"
                                    className="pointer-events-none absolute -bottom-24 -left-16 h-56 w-56 rounded-full bg-[#1D5BFF]/30 blur-3xl"
                                />

                                <div className="relative z-10">
                                    <div className="flex items-center justify-between gap-3">
                                        <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/12 text-sky-300 ring-1 ring-white/20 backdrop-blur">
                                            <Crown className="h-6 w-6" />
                                        </span>
                                        <span
                                            className="rounded-full bg-white/12 px-3 py-1 text-xs font-bold tracking-wider text-sky-200 ring-1 ring-white/15"
                                            style={{ fontFamily: "var(--font-mono)" }}
                                        >
                                            PRO ROADMAP
                                        </span>
                                    </div>

                                    <h2 className="mt-6 text-2xl font-black tracking-tight text-white">
                                        SaveAny Pro 专业版
                                    </h2>
                                    <p className="mt-2 text-sm font-medium leading-6 text-sky-100/80">
                                        当前核心下载体验完全免费开放，专业版将在稳定性与 AI 工作流成熟后上线。
                                    </p>

                                    <ul className="mt-6 space-y-3.5">
                                        {PRO_BENEFITS.map((benefit) => (
                                            <li
                                                className="flex items-start gap-3 text-sm font-semibold text-white/95"
                                                key={benefit}
                                            >
                                                <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-sky-400/20 text-sky-300 ring-1 ring-sky-300/30">
                                                    <Check className="h-3 w-3" />
                                                </span>
                                                <span>{benefit}</span>
                                            </li>
                                        ))}
                                    </ul>
                                </div>

                                <div className="relative z-10 mt-8">
                                    <MagneticButton
                                        className="inline-flex h-12 w-full items-center justify-center gap-2 rounded-full bg-white px-6 text-sm font-extrabold text-[#0A1629] shadow-[0_12px_30px_-10px_rgba(0,0,0,0.45)] hover:bg-[#EFF5FF] hover:text-[#1D5BFF]"
                                        onClick={() => onOpenModal("pro")}
                                        strength={3}
                                    >
                                        <span>查看专业版规划</span>
                                        <ChevronRight className="h-4 w-4" />
                                    </MagneticButton>
                                </div>
                            </section>
                        </Reveal>
                    </div>
                </div>
            </section>

            {/* Minimalist porcelain footer */}
            <footer className="border-t border-[#0A1629]/6 bg-white py-10">
                <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 text-center sm:flex-row sm:px-6 sm:text-left lg:px-8">
                    <div className="flex items-center gap-2.5">
                        <span
                            className="text-base font-extrabold tracking-tight text-[#0A1629]"
                            style={{ fontFamily: "var(--font-display)" }}
                        >
                            SaveAny
                        </span>
                        <span className="text-xs font-medium text-[#778AA8]">
                            · FluxSave Video Engine
                        </span>
                    </div>
                    <p className="text-xs font-medium text-[#778AA8]">
                        请仅下载您拥有合法保存权限的公开视频内容 · 极简蓝白光学体验
                    </p>
                </div>
            </footer>
        </>
    );
}
