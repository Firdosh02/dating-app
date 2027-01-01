import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: { extend: { colors: { cream: "#fffaf7", ink: "#30252a", muted: "#81736f", coral: "#e76f61" }, fontFamily: { display: ["Georgia", "serif"] }, boxShadow: { card: "0 12px 36px -24px rgba(77, 43, 38, .28)" } } },
  plugins: [],
};

export default config;
