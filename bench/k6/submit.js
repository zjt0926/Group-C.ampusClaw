import http from 'k6/http';
import { check } from 'k6';
import { BASE_URL, authHeaders, login, resolveAssignment } from './common.js';

export const options = {
  vus: Number(__ENV.VUS || 5),
  duration: __ENV.DURATION || '20s',
};

export function setup() {
  const token = login();
  return { token: token, assignmentId: resolveAssignment(token) };
}

export default function (data) {
  const key = `k6-${__VU}-${__ITER}-${Date.now()}`;
  const response = http.post(
    `${BASE_URL}/api/assignments/${data.assignmentId}/submit`,
    JSON.stringify({
      content: 'Δ=25-24=1，x=(5±1)/2，x₁=3，x₂=2。',
      idempotency_key: key,
    }),
    {
      headers: {
        Authorization: `Bearer ${data.token}`,
        'Content-Type': 'application/json',
      },
      tags: { endpoint: 'submit' },
    }
  );
  check(response, {
    'submit 202': (result) => result.status === 202,
    'has submission_id': (result) => Boolean(result.json('submission_id')),
  });
}
