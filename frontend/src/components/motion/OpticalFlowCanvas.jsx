import { useEffect, useRef } from "react";

/**
 * Bespoke 60fps HTML5 Canvas optical stream background for the hero viewport.
 * Renders minimalist cobalt-blue video-stream filaments and luminous data packets
 * that respond smoothly to cursor movement and parsing/download states.
 */
export default function OpticalFlowCanvas({ mode = "idle", progress = 0 }) {
    const canvasRef = useRef(null);
    const stateRef = useRef({ mode, progress });

    useEffect(() => {
        stateRef.current = { mode, progress };
    }, [mode, progress]);

    useEffect(() => {
        const canvas = canvasRef.current;
        if (!canvas) {
            return undefined;
        }
        const ctx = canvas.getContext("2d");
        if (!ctx) {
            return undefined;
        }

        const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        let width = 0;
        let height = 0;
        let dpr = Math.min(window.devicePixelRatio || 1, 2);
        let animationFrame = 0;
        let lastTime = performance.now();
        let phase = 0;
        let speedSmooth = 1;
        let completionPulse = 0;
        let prevMode = stateRef.current.mode;

        const pointer = {
            x: 0.5,
            y: 0.42,
            targetX: 0.5,
            targetY: 0.42,
            active: false,
            strength: 0,
        };

        const ribbons = [
            { yRatio: 0.22, amp: 24, freq: 0.0022, speed: 0.42, alpha: 0.14, width: 1.4, color: "29, 91, 255" },
            { yRatio: 0.36, amp: 32, freq: 0.0018, speed: 0.56, alpha: 0.18, width: 1.6, color: "56, 189, 248" },
            { yRatio: 0.50, amp: 28, freq: 0.0024, speed: 0.48, alpha: 0.16, width: 1.5, color: "29, 91, 255" },
            { yRatio: 0.65, amp: 26, freq: 0.0019, speed: 0.36, alpha: 0.12, width: 1.25, color: "92, 152, 255" },
            { yRatio: 0.79, amp: 20, freq: 0.0026, speed: 0.30, alpha: 0.09, width: 1.1, color: "56, 189, 248" },
        ];

        const packets = Array.from({ length: 26 }, (_, index) => ({
            ribbonIndex: index % ribbons.length,
            t: (index * 0.173) % 1,
            velocity: 0.022 + (index % 5) * 0.009,
            radius: 1.8 + (index % 3) * 0.85,
            glow: 8 + (index % 4) * 4,
        }));

        function resize() {
            const rect = canvas.getBoundingClientRect();
            width = Math.max(1, rect.width);
            height = Math.max(1, rect.height);
            dpr = Math.min(window.devicePixelRatio || 1, 2);
            canvas.width = Math.round(width * dpr);
            canvas.height = Math.round(height * dpr);
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        }

        function sampleRibbonY(ribbon, x, currentPhase, focusPull) {
            const baseY = ribbon.yRatio * height;
            const waveA = Math.sin(x * ribbon.freq + currentPhase * ribbon.speed) * ribbon.amp;
            const waveB = Math.cos(x * ribbon.freq * 1.65 - currentPhase * ribbon.speed * 0.75) * (ribbon.amp * 0.38);
            let y = baseY + waveA + waveB;

            // Gentle optical convergence toward the hero search bar while analyzing
            if (focusPull > 0.001) {
                const centerDist = Math.abs(x / width - 0.5);
                const centerFactor = Math.exp(-centerDist * centerDist * 7.5);
                const focusY = height * 0.46;
                y += (focusY - y) * centerFactor * 0.42 * focusPull;
            }

            // Soft cursor magnetic refraction
            if (pointer.strength > 0.005) {
                const px = pointer.x * width;
                const py = pointer.y * height;
                const dx = x - px;
                const dy = y - py;
                const distSq = dx * dx + dy * dy;
                const influenceRadius = 230 * 230;
                if (distSq < influenceRadius) {
                    const falloff = 1 - distSq / influenceRadius;
                    y += (py - y) * falloff * falloff * 0.24 * pointer.strength;
                }
            }

            return y;
        }

        function drawFrame(now) {
            const dt = Math.min(0.05, (now - lastTime) / 1000);
            lastTime = now;

            const currentMode = stateRef.current.mode;
            if (currentMode === "completed" && prevMode !== "completed") {
                completionPulse = 1;
            }
            prevMode = currentMode;

            const targetSpeed =
                currentMode === "analyzing"
                    ? 2.85
                    : currentMode === "downloading"
                        ? 2.25
                        : 1;
            speedSmooth += (targetSpeed - speedSmooth) * Math.min(1, dt * 3.5);
            phase += dt * speedSmooth;

            pointer.x += (pointer.targetX - pointer.x) * Math.min(1, dt * 6);
            pointer.y += (pointer.targetY - pointer.y) * Math.min(1, dt * 6);
            const targetStrength = pointer.active ? 1 : 0;
            pointer.strength += (targetStrength - pointer.strength) * Math.min(1, dt * 4);

            const focusPull = currentMode === "analyzing" ? 1 : 0;

            ctx.clearRect(0, 0, width, height);

            // Soft ambient cobalt mist blooms
            const haloX = width * (0.5 + (pointer.x - 0.5) * 0.16);
            const haloY = height * (0.34 + (pointer.y - 0.5) * 0.1);
            const ambientGrad = ctx.createRadialGradient(
                haloX,
                haloY,
                16,
                haloX,
                haloY,
                Math.max(width * 0.48, 340),
            );
            const ambientAlpha = currentMode === "analyzing" ? 0.13 : 0.085;
            ambientGrad.addColorStop(0, `rgba(29, 91, 255, ${ambientAlpha})`);
            ambientGrad.addColorStop(0.45, `rgba(56, 189, 248, ${ambientAlpha * 0.55})`);
            ambientGrad.addColorStop(1, "rgba(255, 255, 255, 0)");
            ctx.fillStyle = ambientGrad;
            ctx.fillRect(0, 0, width, height);

            // Draw harmonic optical ribbons
            const step = width > 900 ? 22 : 18;
            for (let r = 0; r < ribbons.length; r += 1) {
                const ribbon = ribbons[r];
                const lineGrad = ctx.createLinearGradient(0, 0, width, 0);
                const boost = currentMode === "analyzing" || currentMode === "downloading" ? 1.45 : 1;
                const a = Math.min(0.38, ribbon.alpha * boost);
                lineGrad.addColorStop(0, `rgba(${ribbon.color}, 0)`);
                lineGrad.addColorStop(0.18, `rgba(${ribbon.color}, ${a * 0.7})`);
                lineGrad.addColorStop(0.5, `rgba(${ribbon.color}, ${a})`);
                lineGrad.addColorStop(0.82, `rgba(${ribbon.color}, ${a * 0.7})`);
                lineGrad.addColorStop(1, `rgba(${ribbon.color}, 0)`);

                ctx.beginPath();
                for (let x = 0; x <= width + step; x += step) {
                    const y = sampleRibbonY(ribbon, x, phase, focusPull);
                    if (x === 0) {
                        ctx.moveTo(x, y);
                    } else {
                        ctx.lineTo(x, y);
                    }
                }
                ctx.strokeStyle = lineGrad;
                ctx.lineWidth = ribbon.width;
                ctx.stroke();
            }

            // Draw streaming optical data packets riding the ribbons
            const packetPoints = [];
            for (let i = 0; i < packets.length; i += 1) {
                const packet = packets[i];
                if (!reducedMotion) {
                    packet.t = (packet.t + packet.velocity * dt * speedSmooth) % 1;
                }
                const ribbon = ribbons[packet.ribbonIndex];
                const x = packet.t * width;
                const y = sampleRibbonY(ribbon, x, phase, focusPull);
                const edgeFade = Math.sin(packet.t * Math.PI);
                if (edgeFade < 0.04) {
                    continue;
                }

                packetPoints.push({ x, y, edgeFade });

                // Luminous halo
                const glowGrad = ctx.createRadialGradient(x, y, 0, x, y, packet.glow);
                glowGrad.addColorStop(0, `rgba(29, 91, 255, ${0.42 * edgeFade})`);
                glowGrad.addColorStop(0.55, `rgba(56, 189, 248, ${0.16 * edgeFade})`);
                glowGrad.addColorStop(1, "rgba(56, 189, 248, 0)");
                ctx.fillStyle = glowGrad;
                ctx.beginPath();
                ctx.arc(x, y, packet.glow, 0, Math.PI * 2);
                ctx.fill();

                // Core bead
                ctx.fillStyle = `rgba(29, 91, 255, ${0.72 * edgeFade})`;
                ctx.beginPath();
                ctx.arc(x, y, packet.radius, 0, Math.PI * 2);
                ctx.fill();
            }

            // Subtle optical link hairlines between nearby packets near cursor
            if (pointer.strength > 0.08) {
                const px = pointer.x * width;
                const py = pointer.y * height;
                ctx.lineWidth = 0.85;
                for (let i = 0; i < packetPoints.length; i += 1) {
                    const p = packetPoints[i];
                    const dist = Math.hypot(p.x - px, p.y - py);
                    if (dist < 170) {
                        const alpha = (1 - dist / 170) * 0.22 * pointer.strength * p.edgeFade;
                        ctx.strokeStyle = `rgba(29, 91, 255, ${alpha})`;
                        ctx.beginPath();
                        ctx.moveTo(p.x, p.y);
                        ctx.lineTo(px, py);
                        ctx.stroke();
                    }
                }
            }

            // Completion ripple pulse
            if (completionPulse > 0.01) {
                const radius = (1 - completionPulse) * Math.max(width, height) * 0.52;
                ctx.strokeStyle = `rgba(29, 91, 255, ${completionPulse * 0.28})`;
                ctx.lineWidth = 2;
                ctx.beginPath();
                ctx.arc(width * 0.5, height * 0.48, radius, 0, Math.PI * 2);
                ctx.stroke();
                completionPulse = Math.max(0, completionPulse - dt * 0.85);
            }

            if (!reducedMotion && !document.hidden) {
                animationFrame = window.requestAnimationFrame(drawFrame);
            }
        }

        function handlePointerMove(event) {
            const rect = canvas.getBoundingClientRect();
            if (
                event.clientX >= rect.left
                && event.clientX <= rect.right
                && event.clientY >= rect.top
                && event.clientY <= rect.bottom
            ) {
                pointer.targetX = (event.clientX - rect.left) / Math.max(1, rect.width);
                pointer.targetY = (event.clientY - rect.top) / Math.max(1, rect.height);
                pointer.active = true;
            } else {
                pointer.active = false;
            }
        }

        function handleVisibilityChange() {
            if (!document.hidden && !reducedMotion && !animationFrame) {
                lastTime = performance.now();
                animationFrame = window.requestAnimationFrame(drawFrame);
            } else if (document.hidden && animationFrame) {
                window.cancelAnimationFrame(animationFrame);
                animationFrame = 0;
            }
        }

        resize();
        const resizeObserver = new ResizeObserver(resize);
        resizeObserver.observe(canvas);
        window.addEventListener("pointermove", handlePointerMove, { passive: true });
        document.addEventListener("visibilitychange", handleVisibilityChange);

        drawFrame(performance.now());

        return () => {
            if (animationFrame) {
                window.cancelAnimationFrame(animationFrame);
            }
            resizeObserver.disconnect();
            window.removeEventListener("pointermove", handlePointerMove);
            document.removeEventListener("visibilitychange", handleVisibilityChange);
        };
    }, []);

    return (
        <canvas
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 h-full w-full"
            ref={canvasRef}
        />
    );
}
