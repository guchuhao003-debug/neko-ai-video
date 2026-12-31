import assert from "node:assert/strict";
import test from "node:test";
import { detectPlatformFromUrl, extractVideoUrl } from "./platformDetector.js";

test("detects major video platforms from standard and short URLs", () => {
    assert.equal(detectPlatformFromUrl("https://www.youtube.com/watch?v=abc")?.name, "YouTube");
    assert.equal(detectPlatformFromUrl("https://youtu.be/abc")?.name, "YouTube");
    assert.equal(detectPlatformFromUrl("https://www.bilibili.com/video/BV1demo/")?.name, "Bilibili");
    assert.equal(detectPlatformFromUrl("https://b23.tv/demo")?.name, "Bilibili");
    assert.equal(detectPlatformFromUrl("https://v.douyin.com/demo/")?.name, "抖音");
    assert.equal(detectPlatformFromUrl("https://x.com/user/status/123")?.name, "Twitter / X");
});

test("returns generic platform for unknown http URLs and null for empty input", () => {
    assert.equal(detectPlatformFromUrl("https://example.org/watch/1")?.id, "generic");
    assert.equal(detectPlatformFromUrl(""), null);
    assert.equal(detectPlatformFromUrl("not-a-url"), null);
});

test("extracts links from share text without dropping signed parameters", () => {
    const url = "https://www.xiaohongshu.com/explore/abc?xsec_token=a%2Bb%3D&x=2";
    assert.equal(extractVideoUrl(`看看这个笔记【${url}】\n点击打开`), url);
    assert.equal(extractVideoUrl("去抖音 https://v.douyin.com/x/，复制"), "https://v.douyin.com/x/");
    assert.equal(extractVideoUrl("https://[bad/video"), "");
    assert.equal(extractVideoUrl("ftp://example.com/test.mp4"), "");
    assert.equal(extractVideoUrl("https://user:secret@example.com/"), "");
    const direct = "https://cdn.example.org/【高清】预告片.mp4?name=你好，世界&token=abc";
    assert.equal(extractVideoUrl(direct), direct);
});

test("uses the actual hostname, including aliases and short links", () => {
    const sites = [
        ["clips.twitch.tv", "twitch"],
        ["vm.tiktok.com", "tiktok"],
        ["twitter.com", "twitter"],
        ["www.instagram.com", "instagram"],
        ["xhslink.com", "xiaohongshu"],
        ["player.vimeo.com", "vimeo"],
        ["notyoutube.com", "generic"],
        ["youtube.com.example.org", "generic"],
    ];
    for (const [host, expected] of sites) {
        assert.equal(detectPlatformFromUrl(`https://${host}/?q=x.com`)?.id, expected);
    }
});
