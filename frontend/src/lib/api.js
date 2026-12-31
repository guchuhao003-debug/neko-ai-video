const API_BASE = "";

/**
 * Reads an error response and returns a concise user-facing message.
 */
async function readError(response) {
    try {
        const payload = await response.json();
        return typeof payload.detail === "string"
            ? payload.detail
            : "请检查视频链接及下载选项";
    } catch {
        return "请求失败，请稍后重试";
    }
}

/**
 * Sends JSON to the backend API and returns the parsed response.
 */
export async function postJson(path, body) {
    const response = await fetch(`${API_BASE}${path}`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
    });

    if (!response.ok) {
        throw new Error(await readError(response));
    }
    return response.json();
}

/**
 * Fetches JSON from the backend API.
 */
export async function getJson(path) {
    const response = await fetch(`${API_BASE}${path}`, {
        signal: AbortSignal.timeout(15000),
    });
    if (!response.ok) {
        const error = new Error(await readError(response));
        error.status = response.status;
        throw error;
    }
    return response.json();
}

