import type { Metadata, Viewport } from "next";
import { Noto_Sans, Noto_Sans_Devanagari, Noto_Serif } from "next/font/google";
import { CoverageSheet } from "@/components/CoverageSheet";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { Providers } from "@/components/Providers";
import { Tr } from "@/components/Tr";
import { UI } from "@/lib/i18n";
import "./globals.css";

const sans = Noto_Sans({ subsets: ["latin"], variable: "--font-noto-sans", display: "swap" });
const deva = Noto_Sans_Devanagari({ subsets: ["devanagari"], variable: "--font-noto-deva", display: "swap" });
const serif = Noto_Serif({ subsets: ["latin"], weight: ["700"], variable: "--font-noto-serif", display: "swap" });

export const metadata: Metadata = {
  title: { default: "7AM Edition — India's morning news digest", template: "%s · 7AM Edition" },
  description:
    "Free daily digest of India's English, Hindi and Marathi newspapers: 50-word summaries, exam tags for UPSC & MPSC, and links to the original stories.",
  applicationName: "7AM Edition",
  formatDetection: { telephone: false },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f7f6f2" },
    { media: "(prefers-color-scheme: dark)", color: "#0f1012" },
  ],
};

// Runs before first paint: apply saved theme + language so nothing flashes.
// ?lang=hi|mr|en and ?theme=dark|light in the URL override (handy for sharing a link in Hindi/Marathi).
// Also moves settings saved under the app's old name ("akhbaar.*") to "7am.*" once.
const PREPAINT = `try{var S=localStorage;['lang','theme'].forEach(function(k){var o=S.getItem('akhbaar.'+k);if(o!==null){if(S.getItem('7am.'+k)===null)S.setItem('7am.'+k,o);S.removeItem('akhbaar.'+k)}});S.removeItem('akhbaar.saved');S.removeItem('7am.saved');var d=document.documentElement,q=new URLSearchParams(location.search),t=q.get('theme')||S.getItem('7am.theme');if(t==='dark'){d.classList.add('dark');d.style.colorScheme='dark'}var l=q.get('lang');if(l==='en'||l==='hi'||l==='mr'){S.setItem('7am.lang',l)}else{l=S.getItem('7am.lang')}if(l==='en'||l==='hi'||l==='mr'){d.dataset.lang=l;d.lang=l==='en'?'en-IN':l}}catch(e){}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-IN" data-lang="en" suppressHydrationWarning className={`${sans.variable} ${deva.variable} ${serif.variable}`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: PREPAINT }} />
      </head>
      <body className="min-h-screen bg-bg font-sans text-ink antialiased">
        <Providers serverNow={Date.now()}>
          <a href="#main" className="sr-only z-50 rounded-md bg-ink px-3 py-2 text-bg focus:not-sr-only focus:fixed focus:left-3 focus:top-3">
            <Tr t={UI.skip} />
          </a>
          <Header />
          <main id="main" className="mx-auto max-w-6xl px-4 pb-6 pt-6 sm:px-6 sm:pt-8">
            {children}
          </main>
          <Footer />
          <CoverageSheet />
        </Providers>
      </body>
    </html>
  );
}
