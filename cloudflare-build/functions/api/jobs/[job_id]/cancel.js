import { proxyToBackend } from '../../_proxy.js';

export async function onRequestPost(context) {
  const jobId = encodeURIComponent(context.params.job_id || '');
  return proxyToBackend(context, `/api/jobs/${jobId}/cancel`);
}
