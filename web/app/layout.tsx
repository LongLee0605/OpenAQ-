import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'Airwise — Hanoi PM2.5 Monitor',
  description: 'Hourly PM2.5 forecasts for Hanoi, powered by Spark and deep learning.',
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
