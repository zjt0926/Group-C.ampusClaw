import http from 'k6/http';
import { check } from 'k6';
import { BASE_URL, authHeaders, login } from './common.js';

export const options = {
  vus: Number(__ENV.VUS || 5),
  duration: __ENV.DURATION || '20s',
};

export function setup() {
  return { token: login() };
}

export default function (data) {
  const response = http.get(
    `${BASE_URL}/api/materials/search?subject=${encodeURIComponent('数学')}&q=${encodeURIComponent('求根公式 判别式')}`,
    {
      headers: { Authorization: `Bearer ${data.token}` },
      tags: { endpoint: 'search' },
    }
  );
  check(response, {
    'search 200': (result) => result.status === 200,
    'matched true': (result) => result.json('matched') === true,
  });
}
