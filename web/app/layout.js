import { Barlow_Condensed, DynaPuff } from "next/font/google";
import "./style.css";

const heading = DynaPuff({ subsets: ["latin"], weight: "700", variable: "--heading" });
const body = Barlow_Condensed({ subsets: ["latin"], weight: ["500", "600"], variable: "--body" });

export const metadata = {
  title: "CloudShadow",
  description: "Which cloud companies do India's everyday digital services depend on?",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${heading.variable} ${body.variable}`}>
      <body>{children}</body>
    </html>
  );
}