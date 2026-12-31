import { useRef } from "react";

/**
 * Interactive porcelain-white card with cursor-tracked cobalt border & surface spotlight.
 * Updates CSS variables directly on the DOM node to maintain 60fps without React re-renders.
 */
export default function SpotlightCard({
    as: Component = "div",
    children,
    className = "",
    ...rest
}) {
    const ref = useRef(null);

    function handlePointerMove(event) {
        const node = ref.current;
        if (!node) {
            return;
        }
        const rect = node.getBoundingClientRect();
        node.style.setProperty("--mx", `${event.clientX - rect.left}px`);
        node.style.setProperty("--my", `${event.clientY - rect.top}px`);
        node.style.setProperty("--spot-opacity", "1");
    }

    function handlePointerLeave() {
        const node = ref.current;
        if (!node) {
            return;
        }
        node.style.setProperty("--spot-opacity", "0");
    }

    return (
        <Component
            className={`spotlight-surface ${className}`}
            onPointerLeave={handlePointerLeave}
            onPointerMove={handlePointerMove}
            ref={ref}
            {...rest}
        >
            <div className="relative z-10 h-full">{children}</div>
        </Component>
    );
}
