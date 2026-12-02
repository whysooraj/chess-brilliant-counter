import { proxyToBackend } from '../_proxy.js';

export async function onRequestGet(context) {
  const jobId = encodeURIComponent(context.params.job_id || '');
  return proxyToBackend(context, `/api/results/${jobId}`);
}
