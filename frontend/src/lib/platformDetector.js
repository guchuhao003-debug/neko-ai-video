const PLATFORM_RULES = [
    {
        id: "youtube",
        name: "YouTube",
        hint: "支持高清流与字幕",
        domains: ["youtube.com", "youtu.be", "youtube-nocookie.com"],
    },
    {
        id: "bilibili",
        name: "Bilibili",
        hint: "支持 1080P+ DASH 融合",
        domains: ["bilibili.com", "b23.tv"],
    },
    {
        id: "douyin",
        name: "抖音",
        hint: "支持无水印与多档清晰度",
        domains: ["douyin.com", "iesdouyin.com"],
    },
    {
        id: "tiktok",
        name: "TikTok",
        hint: "支持高清直链解析",
        domains: ["tiktok.com"],
    },
    {
        id: "twitter",
        name: "Twitter / X",
        hint: "支持视频与动图解析",
        domains: ["x.com", "twitter.com"],
    },
    {
        id: "instagram",
        name: "Instagram",
        hint: "支持 Reels / 视频解析",
        domains: ["instagram.com"],
    },
    {
        id: "xiaohongshu",
        name: "小红书",
        hint: "支持公开笔记视频",
        domains: ["xiaohongshu.com", "xhslink.com"],
    },
    {
        id: "vimeo",
        name: "Vimeo",
        hint: "支持高码率源流",
        domains: ["vimeo.com"],
    },
    {
        id: "twitch",
        name: "Twitch",
        hint: "支持公开视频片段",
        domains: ["twitch.tv"],
    },
];

/**
 * Extracts the first HTTP link in a share message, preserving signed query strings.
 */
export function extractVideoUrl(rawUrl) {
    const text = String(rawUrl || "").trim();
    // Standalone URLs may contain literal Chinese punctuation in a path or signature.
    let link = text;
    if (!/^https?:\/\/\S+$/i.test(text)) {
        const match = text.match(/https?:\/\/[^\s<>"“”【】，。！？；、]+/i);
        if (!match) {
            return "";
        }
        link = match[0].replace(/[）』》.,!;]+$/u, "");
        if (link.endsWith(")") && !link.includes("(")) {
            link = link.slice(0, -1);
        }
    }
    try {
        const url = new URL(link);
        return url.hostname && !url.username && !url.password ? link : "";
    } catch {
        return "";
    }
}

/**
 * Identifies a video platform from user input for live visual feedback.
 */
export function detectPlatformFromUrl(rawUrl) {
    const value = extractVideoUrl(rawUrl);
    if (!value) {
        return null;
    }

    const host = new URL(value).hostname.replace(/\.$/, "");
    for (const rule of PLATFORM_RULES) {
        if (rule.domains.some((domain) => host === domain || host.endsWith("." + domain))) {
            return {
                id: rule.id,
                name: rule.name,
                hint: rule.hint,
            };
        }
    }

    if (host.includes(".")) {
        return {
            id: "generic",
            name: "通用视频链接",
            hint: "将由 yt-dlp 自动匹配提取器",
        };
    }

    return null;
}
