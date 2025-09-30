import type { Metadata } from 'next';
import { Inter, JetBrains_Mono } from 'next/font/google';
import { Providers } from './providers';
import './globals.css';

const inter = Inter({ 
  subsets: ['latin'],
  variable: '--font-inter',
});

const jetbrainsMono = JetBrains_Mono({ 
  subsets: ['latin'],
  variable: '--font-jetbrains-mono',
});

export const metadata: Metadata = {
  title: 'CrewNexus - Multi-Agent Orchestration Platform',
  description: 'Build, manage, and monitor AI agent workflows with CrewAI and Cerebras AI integration',
  keywords: [
    'AI agents',
    'multi-agent systems',
    'CrewAI',
    'Cerebras AI',
    'workflow automation',
    'AI orchestration',
    'agent collaboration'
  ],
  authors: [{ name: 'CrewNexus Team' }],
  creator: 'CrewNexus',
  publisher: 'CrewNexus',
  formatDetection: {
    email: false,
    address: false,
    telephone: false,
  },
  metadataBase: new URL(process.env.NEXT_PUBLIC_API_URL || 'http://localhost:3000'),
  openGraph: {
    title: 'CrewNexus - Multi-Agent Orchestration Platform',
    description: 'Build, manage, and monitor AI agent workflows with CrewAI and Cerebras AI integration',
    url: '/',
    siteName: 'CrewNexus',
    images: [
      {
        url: '/og-image.png',
        width: 1200,
        height: 630,
        alt: 'CrewNexus - Multi-Agent Orchestration Platform',
      },
    ],
    locale: 'en_US',
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'CrewNexus - Multi-Agent Orchestration Platform',
    description: 'Build, manage, and monitor AI agent workflows with CrewAI and Cerebras AI integration',
    images: ['/twitter-image.png'],
  },
  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      'max-video-preview': -1,
      'max-image-preview': 'large',
      'max-snippet': -1,
    },
  },
  icons: {
    icon: '/favicon.ico',
    shortcut: '/favicon-16x16.png',
    apple: '/apple-touch-icon.png',
    other: [
      {
        rel: 'icon',
        type: 'image/png',
        sizes: '32x32',
        url: '/favicon-32x32.png',
      },
    ],
  },
  manifest: '/site.webmanifest',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.variable} ${jetbrainsMono.variable} font-sans`}>
        <Providers>
          {children}
        </Providers>
      </body>
    </html>
  );
}