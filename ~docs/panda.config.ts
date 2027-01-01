import { defineConfig, defineGlobalStyles } from "@pandacss/dev";

// Token names are not resolved inside globalCss, so reference them with token().
const globalCss = defineGlobalStyles({
    html: {
        colorScheme: "light",
        scrollbarGutter: "stable",
        backgroundColor: "token(colors.bg.default)",
        color: "token(colors.fg.default)",
    },
    body: {
        fontFamily: "token(fonts.sans)",
        fontWeight: "500",
        fontSize: "1.03125rem",
        lineHeight: "1.85",
        letterSpacing: "0.02em",
        backgroundColor: "token(colors.bg.default)",
        color: "token(colors.fg.default)",
        minHeight: "100vh",
    },
    "h1, h2, h3, h4, h5, h6": {
        fontFamily: "token(fonts.sans)",
        fontWeight: "700",
        letterSpacing: "-0.015em",
        lineHeight: "1.35",
    },
    "::selection": {
        backgroundColor: "token(colors.selection.bg)",
        color: "token(colors.fg.default)",
    },
    ":focus-visible": {
        outline: "1.5px solid token(colors.accent.default)",
        outlineOffset: "2px",
        boxShadow: "0 0 0 3px token(colors.focus.halo)",
    },
});

export default defineConfig({
    preflight: true,
    prefix: "pt",
    include: ["./src/**/*.{ts,tsx}"],
    outdir: "styled-system",
    theme: {
        extend: {
            tokens: {
                colors: {
                    bg: {
                        default: { value: "oklch(1 0 0)" },
                        secondary: { value: "oklch(0.2137 0.0231 265.53)" },
                        secondaryHover: { value: "oklch(0.2659 0.0335 266.89)" },
                        plate: { value: "oklch(0.9876 0.0017 247.84)" },
                        wash: { value: "oklch(0.9662 0.0034 247.86)" },
                    },
                    fg: {
                        default: { value: "oklch(0 0 0)" },
                        secondary: { value: "oklch(1 0 0)" },
                        sub: { value: "oklch(0.531 0.0205 253.45)" },
                        faint: { value: "oklch(0.7863 0.012 252.11)" },
                    },
                    border: {
                        rule: { value: "oklch(0.9447 0.0052 247.88)" },
                        underline: { value: "oklch(0.8806 0.0081 253.86)" },
                    },
                    accent: {
                        default: { value: "oklch(0.5771 0.2152 27.33)" },
                        bright: { value: "oklch(0.6368 0.2078 25.33)" },
                        deep: { value: "oklch(0.4421 0.1629 27.12)" },
                        soft: { value: "oklch(0.9705 0.0129 17.38)" },
                    },
                    focus: {
                        halo: { value: "oklch(0.5771 0.2152 27.33 / 0.14)" },
                        wash: { value: "oklch(0.5771 0.2152 27.33 / 0.06)" },
                    },
                    selection: {
                        bg: { value: "oklch(0.6368 0.2078 25.33 / 0.28)" },
                        onSecondary: { value: "oklch(0.6368 0.2078 25.33 / 0.45)" },
                    },
                },
                fonts: {
                    sans: { value: "'Outfit Rounded', 'GenJyuuGothicP', system-ui, -apple-system, sans-serif" },
                    mono: { value: "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" },
                },
                easings: {
                    settle: { value: "cubic-bezier(0.22, 0.9, 0.3, 1)" },
                },
                radii: {
                    sm: { value: "6px" },
                    md: { value: "10px" },
                    lg: { value: "14px" },
                    xl: { value: "20px" },
                },
            },
        },
    },
    globalCss,
});
