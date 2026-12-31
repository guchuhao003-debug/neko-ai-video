import assert from "node:assert/strict";
import test from "node:test";
import {
    addDouyinFallbackFormats,
    buildQualityOptions,
    getMaxVideoHeight,
    parseHeight,
} from "./formatOptions.js";

test("builds fixed quality cards for 360P through 1080P", () => {
    const options = buildQualityOptions([
        {
            format_id: "18",
            height: 360,
            resolution: "640x360",
            vcodec: "h264",
            acodec: "aac",
        },
        {
            format_id: "22",
            height: 720,
            resolution: "1280x720",
            vcodec: "h264",
            acodec: "aac",
        },
        {
            format_id: "137+140",
            height: 1080,
            resolution: "1920x1080",
            vcodec: "h264",
            acodec: "aac",
        },
    ]);

    assert.deepEqual(options.map((option) => option.label), ["360P", "480P", "720P", "1080P"]);
    assert.equal(options[0].format.format_id, "18");
    assert.equal(options[1].available, false);
    assert.equal(options[2].format.format_id, "22");
    assert.equal(options[3].format.format_id, "137+140");
});

test("prefers friendlier 1080P video when multiple codecs are available", () => {
    const options = buildQualityOptions([
        {
            format_id: "399+140",
            height: 1080,
            fps: 30,
            vcodec: "av01.0.08M.08",
            acodec: "aac",
        },
        {
            format_id: "137+140",
            height: 1080,
            fps: 30,
            vcodec: "h264",
            acodec: "aac",
        },
    ]);

    assert.equal(options[3].format.format_id, "137+140");
});

test("ignores audio-only formats when building quality cards", () => {
    const options = buildQualityOptions([
        {
            format_id: "140",
            height: null,
            vcodec: "none",
            acodec: "aac",
        },
    ]);

    assert.equal(options.every((option) => option.available === false), true);
});

test("parses common resolution labels and resolves max height", () => {
    assert.equal(parseHeight("1920x1080"), 1080);
    assert.equal(parseHeight("1080x1920"), 1080);
    assert.equal(parseHeight("720p"), 720);
    assert.equal(getMaxVideoHeight([
        { format_id: "18", resolution: "640x360", vcodec: "h264" },
        { format_id: "22", resolution: "1280x720", vcodec: "h264" },
    ]), 720);
});

test("uses the short edge for portrait video quality cards", () => {
    const options = buildQualityOptions([
        {
            format_id: "douyin_api:demo:0",
            width: 1080,
            height: 1920,
            resolution: "1080x1920",
            vcodec: "h264",
            acodec: "aac",
        },
    ]);

    assert.equal(options[3].available, true);
    assert.equal(options[3].format.format_id, "douyin_api:demo:0");
    assert.equal(options[2].available, false);
});

test("adds all lower Douyin qualities when only a 1080P share stream is returned", () => {
    const video = addDouyinFallbackFormats({
        id: "7656640613539273609",
        platform: "Douyin",
        formats: [
            {
                format_id: "douyin_share:7656640613539273609",
                width: 1080,
                height: 1920,
                vcodec: "h264",
                acodec: "aac",
            },
        ],
    });
    const options = buildQualityOptions(video.formats);

    assert.equal(options.every((option) => option.available), true);
    assert.deepEqual(
        options.map((option) => option.format.format_id),
        [
            "douyin_transcode:7656640613539273609:360",
            "douyin_transcode:7656640613539273609:480",
            "douyin_transcode:7656640613539273609:720",
            "douyin_share:7656640613539273609",
        ],
    );
    assert.equal(options[0].format.resolution, "360x640");
    assert.equal(options[1].format.resolution, "480x854");
    assert.equal(options[2].format.resolution, "720x1280");
});

test("does not add generated formats to another platform", () => {
    const video = {
        id: "demo",
        platform: "YouTube",
        formats: [{ format_id: "137", height: 1080, vcodec: "h264" }],
    };

    assert.equal(addDouyinFallbackFormats(video), video);
});

test("shows direct MP4 and Twitch sources even when codecs are unknown", () => {
    const direct = buildQualityOptions([{ format_id: "mp4", ext: "mp4", vcodec: null }]);
    assert.equal(direct.length, 1);
    assert.equal(direct[0].label, "源视频");
    assert.equal(direct[0].format.format_id, "mp4");
    const twitch = buildQualityOptions([{ format_id: "720", ext: "mp4", height: 720 }]);
    assert.equal(twitch[2].available, true);
});

test("labels the actual source resolution for low, portrait and 4K video", () => {
    const options = buildQualityOptions([
        { format_id: "133+140", height: 240, width: 320, vcodec: "avc1" },
        { format_id: "v", height: 1024, width: 576, vcodec: "h264" },
        { format_id: "hd", height: 1080, vcodec: "h264" },
        { format_id: "uhd", height: 2160, vcodec: "vp9" },
    ]);
    assert.deepEqual(
        options.filter((option) => option.available).map((option) => option.label),
        ["240P", "576P", "1080P", "2160P"],
    );
});
