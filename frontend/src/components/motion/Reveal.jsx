import { useEffect, useRef, useState } from "react";

/**
 * Scroll-triggered entrance wrapper using GPU transform + opacity transitions.
 */
export default function Reveal({
    children,
    className = "",
    delay = 0,
    distance = 20,
}) {
    const ref = useRef(null);
    const [visible, setVisible] = useState(false);

    useEffect(() => {
        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
            setVisible(true);
            return undefined;
        }

        const node = ref.current;
        if (!node) {
            return undefined;
        }

        const observer = new IntersectionObserver(
            (entries) => {
                if (entries[0]?.isIntersecting) {
                    setVisible(true);
                    observer.disconnect();
                }
            },
            { threshold: 0.12, rootMargin: "0px 0px -36px 0px" },
        );

        observer.observe(node);
        return () => observer.disconnect();
    }, []);

    return (
        <div
            className={`transition-[opacity,transform] duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] will-change-[opacity,transform] ${className}`}
            ref={ref}
            style={{
                opacity: visible ? 1 : 0,
                transform: visible ? "translate3d(0, 0, 0)" : `translate3d(0, ${distance}px, 0)`,
                transitionDelay: `${delay}ms`,
            }}
        >
            {children}
        </div>
    );
}
