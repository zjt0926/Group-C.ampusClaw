import http from 'k6/http';

export const BASE_URL = (__ENV.BASE_URL || 'http://host.docker.internal:8000').replace(/\/$/, '');
export const USERNAME = __ENV.BENCH_USER || 'student_bench';
export const PASSWORD = __ENV.BENCH_PASSWORD || 'Campus@123';

export function login() {
  const response = http.post(
    `${BASE_URL}/api/auth/login`,
    JSON.stringify({ username: USERNAME, password: PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } }
  );
  if (response.status !== 200) {
    throw new Error(`login failed: ${response.status} ${response.body}`);
  }
  return response.json('token');
}

export function authHeaders(token) {
  return { headers: { Authorization: `Bearer ${token}` } };
}

export function resolveAssignment(token) {
  if (__ENV.ASSIGNMENT_ID) {
    return Number(__ENV.ASSIGNMENT_ID);
  }
  const response = http.get(`${BASE_URL}/api/assignments?subject=数学`, authHeaders(token));
  return response.json('items')[0].id;
}
