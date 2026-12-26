import { searchSearxng } from '@/lib/searxng';

export const runtime = 'nodejs';

export async function POST(request: Request) {
  const body = await request.json().catch(() => null);
  const query = typeof body?.query === 'string' ? body.query.trim().slice(0, 300) : '';
  if (!query) return Response.json({ message: 'A search query is required.' }, { status: 400 });

  try {
    const { results } = await searchSearxng(query, {
      categories: ['general'],
      engines: ['google', 'duckduckgo', 'bing'],
    });
    const sources = results.flatMap((result) => {
      const url = typeof result.url === 'string' ? result.url.trim() : '';
      try {
        const parsed = new URL(url);
        if (!['http:', 'https:'].includes(parsed.protocol) || !parsed.hostname || parsed.pathname === '/url') {
          return [];
        }
        return [{
          content: result.content ?? '',
          metadata: { title: result.title, url: parsed.toString() },
        }];
      } catch {
        return [];
      }
    }).slice(0, 12);
    return Response.json({
      sources,
    });
  } catch {
    return Response.json({ message: 'Vane search is unavailable.' }, { status: 503 });
  }
}
