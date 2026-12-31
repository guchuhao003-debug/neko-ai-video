export const QUALITY_LEVELS = [360, 480, 720, 1080];

/**
 * Returns whether a parsed format contains a video stream.
 */
export function isVideoFormat(format) {
    // A missing codec means the extractor could not identify it (e.g. Twitch).
    return Boolean(format?.format_id && format.vcodec !== "none");
}

/**
 * Parses a resolution string such as 1920x1080 or 1080p.
 */
export function parseHeight(resolution) {
    if (!resolution) {
        return 0;
    }

    const value = String(resolution);
    const resolutionMatch = value.match(/(\d{3,4})\s*x\s*(\d{3,4})/i);
    if (resolutionMatch) {
        return Math.min(Number(resolutionMatch[1]), Number(resolutionMatch[2]));
    }

    const labelMatch = value.match(/(\d{3,4})\s*p/i);
    return labelMatch ? Number(labelMatch[1]) : 0;
}

/**
 * Resolves the best known video height for one parsed format.
 */
export function getFormatHeight(format) {
    const width = Number(format?.width) || 0;
    const height = Number(format?.height) || 0;
    if (width && height) {
        return Math.min(width, height);
    }
    return height || width || parseHeight(format?.resolution);
}

/**
 * Resolves the highest parsed video height for user-facing platform hints.
 */
export function getMaxVideoHeight(formats) {
    return (formats || []).reduce((maxHeight, format) => {
        if (!isVideoFormat(format)) {
            return maxHeight;
        }
        return Math.max(maxHeight, getFormatHeight(format));
    }, 0);
}

/**
 * Adds downloadable generated qualities when a Douyin response only has one source stream.
 */
export function addDouyinFallbackFormats(video) {
    const formats = video?.formats || [];
    const platform = String(video?.platform || "").toLowerCase();
    if (!platform.includes("douyin") || !video?.id) {
        return video;
    }

    const sourceFormat = formats
        .filter(isVideoFormat)
        .sort((left, right) => getFormatHeight(right) - getFormatHeight(left))[0];
    const sourceHeight = getFormatHeight(sourceFormat);
    if (!sourceFormat || !sourceHeight) {
        return video;
    }

    const availableHeights = new Set(
        buildQualityOptions(formats)
            .filter((option) => option.available)
            .map((option) => option.height),
    );
    const generatedFormats = QUALITY_LEVELS
        .filter((height) => height <= sourceHeight && !availableHeights.has(height))
        .map((height) => buildDouyinGeneratedFormat(video.id, sourceFormat, height));

    if (!generatedFormats.length) {
        return video;
    }
    return {
        ...video,
        formats: [...formats, ...generatedFormats],
    };
}

/**
 * Builds one client-side format descriptor backed by the server's FFmpeg download path.
 */
function buildDouyinGeneratedFormat(videoId, sourceFormat, targetHeight) {
    const width = Number(sourceFormat?.width) || 0;
    const height = Number(sourceFormat?.height) || 0;
    let targetWidth = 0;
    let targetVideoHeight = targetHeight;

    if (width && height) {
        if (width >= height) {
            targetWidth = makeEven((width / height) * targetHeight);
        } else {
            targetWidth = targetHeight;
            targetVideoHeight = makeEven((height / width) * targetHeight);
        }
    }

    return {
        format_id: `douyin_transcode:${videoId}:${targetHeight}`,
        label: `${targetHeight}P / MP4 / 服务端转码`,
        ext: "mp4",
        resolution: `${targetWidth}x${targetVideoHeight}`,
        width: targetWidth,
        height: targetVideoHeight,
        vcodec: "h264",
        acodec: "aac",
        note: `服务端生成 ${targetHeight}P`,
    };
}

/**
 * Returns an even video dimension for H.264 compatibility.
 */
function makeEven(value) {
    return Math.round(value / 2) * 2;
}

/**
 * Keep the common tiers and expose source-only links, small videos and UHD sources.
 */
export function buildQualityOptions(formats) {
    const videoFormats = (formats || []).filter(isVideoFormat);
    const heights = videoFormats.map(getFormatHeight);
    const levels = [...QUALITY_LEVELS];
    if (heights.some((height) => height > 0 && height < 360)) {
        levels.unshift(Math.max(...heights.filter((height) => height < 360)));
    }
    for (const height of [1440, 2160, 4320]) {
        if (heights.some((value) => value >= height)) {
            levels.push(height);
        }
    }
    if (videoFormats.length && !heights.some(Boolean)) {
        const format = [...videoFormats].sort(compareFormatsByQuality)[0];
        return [{ height: 0, label: "源视频", available: true, format }];
    }

    return levels.map((height, index) => {
        const upper = levels[index + 1] || Infinity;
        const format = videoFormats
            .filter((item) => getFormatHeight(item) >= height && getFormatHeight(item) < upper)
            .sort(compareFormatsByQuality)[0] || null;
        return {
            height,
            label: `${getFormatHeight(format) || height}P`,
            format,
            available: Boolean(format),
        };
    });
}

/**
 * Sorts formats by practical playback quality.
 */
function compareFormatsByQuality(left, right) {
    const leftScore = [
        getFormatHeight(left),
        Number(left?.fps) || 0,
        scoreVideoCodec(left?.vcodec),
        Number(left?.filesize) || 0,
    ];
    const rightScore = [
        getFormatHeight(right),
        Number(right?.fps) || 0,
        scoreVideoCodec(right?.vcodec),
        Number(right?.filesize) || 0,
    ];

    for (let index = 0; index < leftScore.length; index += 1) {
        if (leftScore[index] !== rightScore[index]) {
            return rightScore[index] - leftScore[index];
        }
    }
    return 0;
}

/**
 * Scores codecs so MP4/H.264 remains the friendliest default for users.
 */
function scoreVideoCodec(codec) {
    const value = String(codec || "").toLowerCase();
    if (value.startsWith("avc") || value.startsWith("h264")) {
        return 40;
    }
    if (value.startsWith("hev") || value.startsWith("hvc") || value.startsWith("h265")) {
        return 30;
    }
    if (value.startsWith("vp9")) {
        return 20;
    }
    if (value.startsWith("av01") || value.startsWith("av1")) {
        return 10;
    }
    return value && value !== "none" ? 1 : 0;
}
