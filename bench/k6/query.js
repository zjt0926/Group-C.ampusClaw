import http from 'k6/http';
import { check } from 'k6';
import { BASE_URL, authHeaders, login } from './common.js';

export const options = {
  vus: Number(__ENV.VUS || 5),
  duration: __ENV.DURATION || '20s',
};

export function setup() {
  const token = login();
  const query = http.get(`${BASE_URL}/api/submissions?subject=数学`, authHeaders(token));
  const items = query.json('items');
  return { token: token, submissionId: items.length ? items[0].id : null };
}

export default function (data) {
  if (!data.submissionId) {
    throw new Error('缺少可查询的 submission_id');
  }
  const response = http.get(`${BASE_URL}/api/submissions/${data.submissionId}`, {
    headers: { Authorization: `Bearer ${data.token}` },
    tags: { endpoint: 'query' },
  });
  check(response, {
    'query 200': (result) => result.status === 200,
    'has status': (result) => Boolean(result.json('submission.status')),
  });
}
