import "./style.css";

export const metadata = {
  title: "CloudShadow",
  description: "Which cloud companies do India's everyday digital services depend on?",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}