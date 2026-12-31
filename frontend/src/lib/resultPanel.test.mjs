import assert from "node:assert/strict";
import test from "node:test";
import {
    getDownloadAvailability,
    getInlineResultMode,
    isDownloadBusy,
    pollDownload,
} from "./resultPanel.js";

test("returns loading mode while the analyzer request is pending", () => {
    const mode = getInlineResultMode({
        isAnalyzing: true,
        task: null,
        video: null,
    });

    assert.equal(mode, "loading");
});

test("returns result mode when a parsed video exists", () => {
    const mode = getInlineResultMode({
        isAnalyzing: false,
        task: null,
        video: { title: "Demo video" },
    });

    assert.equal(mode, "result");
});

test("returns hidden mode before a parse request starts", () => {
    const mode = getInlineResultMode({
        isAnalyzing: false,
        task: null,
        video: null,
    });

    assert.equal(mode, "hidden");
});


test("disables downloading when no selectable formats exist", () => {
    const canDownload = getDownloadAvailability({
        isStarting: false,
        url: "https://example.com/video",
        video: { formats: [] },
    });

    assert.equal(canDownload, false);
});

test("enables downloading when a parsed video has formats", () => {
    const canDownload = getDownloadAvailability({
        isStarting: false,
        url: "https://example.com/video",
        video: { formats: [{ format_id: "18" }] },
    });

    assert.equal(canDownload, true);
});


test("disables downloading when only audio formats exist", () => {
    assert.equal(getDownloadAvailability({
        isStarting: false,
        url: "https://example.com/video",
        video: { formats: [{ format_id: "140", vcodec: "none" }] },
    }), false);
});

test("prevents duplicate jobs while allowing retry after failure", () => {
    const args = {
        url: "https://example.org/test.mp4",
        video: { formats: [{ format_id: "mp4", vcodec: null }] },
    };
    assert.equal(getDownloadAvailability({ ...args, isStarting: true }), false);
    for (const status of ["queued", "running", "processing"]) {
        assert.equal(isDownloadBusy({ task: { status } }), true);
        assert.equal(getDownloadAvailability({ ...args, task: { status } }), false);
    }
    assert.equal(isDownloadBusy({ isStarting: true }), true);
    assert.equal(isDownloadBusy({ task: { status: "completed" } }), false);
    assert.equal(getDownloadAvailability({ ...args, task: { status: "failed" } }), true);
});

test("polling recovers from a dropped request and stops at completion", async () => {
    let calls = 0;
    const fetchTask = async () => {
        if (++calls === 1) {
            throw new Error("network");
        }
        return { status: "completed" };
    };
    const result = await new Promise((resolve) => pollDownload("abc", fetchTask, resolve, 0));
    assert.equal(result.status, "completed");
    assert.equal(calls, 2);
});

test("missing tasks stop immediately and consecutive errors have a retry limit", async () => {
    for (const status of [404, 503]) {
        let calls = 0;
        const fetchTask = async () => {
            calls += 1;
            throw Object.assign(new Error(), { status });
        };
        const task = await new Promise((resolve) => pollDownload("abc", fetchTask, resolve, 0));
        assert.equal(task.status, "failed");
        assert.equal(calls, status === 404 ? 1 : 3);
    }
});

test("a late poll cannot overwrite a different video", async () => {
    const updates = [];
    const pending = Promise.withResolvers();
    const started = Promise.withResolvers();
    const cancel = pollDownload("old", () => {
        started.resolve();
        return pending.promise;
    }, (task) => updates.push(task), 0);
    await started.promise;
    cancel();
    pending.resolve({ status: "completed" });
    await pending.promise;
    assert.deepEqual(updates, []);
});
