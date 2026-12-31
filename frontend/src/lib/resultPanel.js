import { isVideoFormat } from "./formatOptions.js";

/**
 * Resolves which inline result panel state should be visible near the search form.
 */
export function getInlineResultMode({ isAnalyzing, video, task }) {
    if (isAnalyzing) {
        return "loading";
    }

    if (video || task) {
        return "result";
    }

    return "hidden";
}


/** Keep input and format selection stable until the active job has finished. */
export function isDownloadBusy({ isStarting, task }) {
    return Boolean(isStarting || (task && !["completed", "failed"].includes(task.status)));
}

/** Only enable downloads when a playable format and a free task slot exist. */
export function getDownloadAvailability({ isStarting, url, video, task }) {
    return Boolean(
        url && video?.formats?.some(isVideoFormat) && !isDownloadBusy({ isStarting, task }),
    );
}

/**
 * Poll one task at a time. Ignore late replies when the user switches videos.
 */
export function pollDownload(taskId, fetchTask, onUpdate, delay = 1200) {
    let cancelled = false;
    let timer;
    let failures = 0;

    async function poll() {
        try {
            const next = await fetchTask(`/api/tasks/${taskId}`);
            if (cancelled) {
                return;
            }
            failures = 0;
            onUpdate(next);
            if (["completed", "failed"].includes(next.status)) {
                return;
            }
        } catch (error) {
            if (cancelled) {
                return;
            }
            failures += 1;
            if (error.status === 404 || failures >= 3) {
                onUpdate({
                    task_id: taskId,
                    status: "failed",
                    message: "无法获取下载进度",
                    error: error.status === 404
                        ? "任务已失效，请重新下载"
                        : "连接中断，暂时无法确认下载结果",
                });
                return;
            }
        }
        timer = setTimeout(poll, delay);
    }

    timer = setTimeout(poll, delay);
    return () => {
        cancelled = true;
        clearTimeout(timer);
    };
}
