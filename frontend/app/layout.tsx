import type { Metadata } from 'next'
import { Geist, Geist_Mono } from 'next/font/google'
import { Analytics } from '@vercel/analytics/next'
import './globals.css'

const _geist = Geist({ subsets: ["latin"] });
const _geistMono = Geist_Mono({ subsets: ["latin"] });

// Browser translation (Chrome/Google Translate) and some extensions replace text
// nodes with their own <font> elements. When React later removes or inserts next
// to a node they moved, the browser throws "removeChild/insertBefore: not a child
// of this node" and the page crashes. This guard (from facebook/react#11538) skips
// just that one DOM step with a warning, so translated pages keep working.
const TRANSLATION_GUARD = `(function () {
  if (typeof Node !== "function" || !Node.prototype || Node.prototype.__translationGuard) return;
  Node.prototype.__translationGuard = true;
  var removeChild = Node.prototype.removeChild;
  Node.prototype.removeChild = function (child) {
    if (child && child.parentNode !== this) {
      console.warn("[translation-guard] skipped removeChild of a node moved by the browser", child);
      return child;
    }
    return removeChild.apply(this, arguments);
  };
  var insertBefore = Node.prototype.insertBefore;
  Node.prototype.insertBefore = function (newNode, referenceNode) {
    if (referenceNode && referenceNode.parentNode !== this) {
      console.warn("[translation-guard] skipped insertBefore next to a node moved by the browser", referenceNode);
      return newNode;
    }
    return insertBefore.apply(this, arguments);
  };
})();`

export const metadata: Metadata = {
  title: 'MapExplore - 探索世界的每一處細節',
  description: '導航、探索、發現您喜愛的新去處',
  generator: 'v0.app',
  icons: {
    icon: [
      {
        url: '/icon-light-32x32.png',
        media: '(prefers-color-scheme: light)',
      },
      {
        url: '/icon-dark-32x32.png',
        media: '(prefers-color-scheme: dark)',
      },
      {
        url: '/icon.svg',
        type: 'image/svg+xml',
      },
    ],
    apple: '/apple-icon.png',
  },
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    // suppressHydrationWarning: browser extensions (Grammarly, dark-mode, translators)
    // add attributes to <html>/<body> before React loads. This ignores attribute
    // differences on these two tags only; mismatches inside the page still warn.
    <html lang="zh-TW" className="bg-background" suppressHydrationWarning>
      <head>
        {/* Runs before React loads; see TRANSLATION_GUARD above. */}
        <script dangerouslySetInnerHTML={{ __html: TRANSLATION_GUARD }} />
      </head>
      <body className="font-sans antialiased" suppressHydrationWarning>
        {children}
        {process.env.NODE_ENV === 'production' && <Analytics />}
      </body>
    </html>
  )
}
