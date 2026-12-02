import { proxyToBackend } from './_proxy.js';

export async function onRequestPost(context) {
  return proxyToBackend(context, '/api/analyze');
}
