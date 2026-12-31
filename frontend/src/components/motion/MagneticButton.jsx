import { useRef } from "react";

/**
 * Subtle magnetic button wrapper with spring reset and light-sheen affordance.
 */
export default function MagneticButton({
    children,
    className = "",
    disabled = false,
    strength = 4,
    type = "button",
    onClick,
    ...rest
}) {
    const ref = useRef(null);

    function handlePointerMove(event) {
        if (disabled || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
            return;
        }
        const node = ref.current;
        if (!node) {
            return;
        }
        const rect = node.getBoundingClientRect();
        const relX = (event.clientX - rect.left) / rect.width - 0.5;
        const relY = (event.clientY - rect.top) / rect.height - 0.5;
        node.style.transform = `translate3d(${(relX * strength * 2).toFixed(2)}px, ${(relY * strength * 2).toFixed(2)}px, 0)`;
    }

    function handlePointerLeave() {
        const node = ref.current;
        if (!node) {
            return;
        }
        node.style.transform = "translate3d(0, 0, 0)";
    }

    return (
        <button
            className={`btn-sheen cursor-pointer transition-[transform,background-color,box-shadow,color,border-color] duration-200 ease-[cubic-bezier(0.16,1,0.3,1)] active:scale-[0.98] disabled:cursor-not-allowed ${className}`}
            disabled={disabled}
            onClick={onClick}
            onPointerLeave={handlePointerLeave}
            onPointerMove={handlePointerMove}
            ref={ref}
            type={type}
            {...rest}
        >
            {children}
        </button>
    );
}
