import fs from 'node:fs/promises';
import path from 'node:path';
import { Dashboard } from '@/components/dashboard';
import { parseResults } from '@/lib/results';

export const dynamic = 'force-static';

async function getResults() {
  try {
    const file = path.join(process.cwd(), 'public', 'results', 'latest.json');
    return parseResults(JSON.parse(await fs.readFile(file, 'utf8')));
  } catch {
    return parseResults({
      schemaVersion: 1,
      status: 'unavailable',
      generatedAt: null,
      source: { name: 'OpenAQ', kind: 'live', lastObservedAt: null },
      forecast: null,
      history: [],
      metrics: [],
      stations: [],
      message: 'Kết quả pipeline chưa có hoặc không đúng định dạng. Chạy kiểm tra dữ liệu trước khi hiển thị.',
    });
  }
}

export default async function Home() {
  const data = await getResults();
  return <Dashboard data={data} />;
}
