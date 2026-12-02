const UNAVAILABLE_MSG = 'Analysis service is temporarily unavailable. No result was generated.';

export async function proxyToBackend(context, targetPath) {
  const baseUrl = (context.env?.ANALYSIS_API_BASE_URL || '').trim().replace(/\/+$/, '');
  if (!baseUrl) {
    return jsonError(503, UNAVAILABLE_MSG);
  }

  const reqUrl = new URL(context.request.url);
  const upstreamUrl = `${baseUrl}${targetPath}${reqUrl.search}`;

  const headers = new Headers();
  const contentType = context.request.headers.get('Content-Type');
  if (contentType) headers.set('Content-Type', contentType);
  const reqId = context.request.headers.get('X-Request-Id') || crypto.randomUUID();
  headers.set('X-Request-Id', reqId);

  const init = {
    method: context.request.method,
    headers,
    signal: AbortSignal.timeout(15000),
  };

  if (context.request.method !== 'GET' && context.request.method !== 'HEAD') {
    init.body = await context.request.text();
  }

  try {
    const upstreamRes = await fetch(upstreamUrl, init);
    const resHeaders = new Headers({
      'Content-Type': upstreamRes.headers.get('Content-Type') || 'application/json',
      'X-Request-Id': upstreamRes.headers.get('X-Request-Id') || reqId,
    });
    const bodyText = await upstreamRes.text();
    return new Response(bodyText, {
      status: upstreamRes.status,
      headers: resHeaders,
    });
  } catch {
    return jsonError(503, UNAVAILABLE_MSG);
  }
}

export function jsonError(status, message) {
  return new Response(JSON.stringify({ error: message }), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}
