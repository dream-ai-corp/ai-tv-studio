import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI TV Studio",
  description: "Automated TV show generator powered by LLM + AI video generation",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#0f0f14] text-[#e8e8f0]">
        <nav className="border-b border-[#2a2a38] px-6 py-4 flex items-center gap-6">
          <span className="text-lg font-bold text-purple-400">AI TV Studio</span>
          <a href="/" className="text-sm text-gray-400 hover:text-white transition-colors">
            Shows
          </a>
          <a href="/jobs" className="text-sm text-gray-400 hover:text-white transition-colors">
            Jobs
          </a>
        </nav>
        <main className="max-w-6xl mx-auto px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
