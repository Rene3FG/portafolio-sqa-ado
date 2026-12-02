// Lógica compartida por load_test.js y stress_test.js.
import http from 'k6/http';
import { check, sleep } from 'k6';

export const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
export const THINK_TIME = Number(__ENV.THINK_TIME || 1);       // segundos entre peticiones de un VU
const CICLO_MIN = 5001, CICLO_MAX = 5100;                        // unidades "de ciclo" de seed.sql

export function login() {
  const r = http.post(`${BASE_URL}/login`, JSON.stringify({ username: 'admin', password: 'demo2026' }),
    { headers: { 'Content-Type': 'application/json' }, tags: { name: 'POST /login (setup)' } });
  if (r.status !== 200) throw new Error(`login falló: HTTP ${r.status} ${r.body}`);
  return { token: r.json('token') };
}

// Mezcla de tráfico (proporción por iteración):
//   40 % GET /camiones · 25 % GET /corridas · 25 % GET /registros · 10 % POST /camiones/{serie}/avanzar
export function iteracion(data) {
  const p = { headers: { Authorization: `Bearer ${data.token}`, 'Content-Type': 'application/json' } };
  const x = Math.random();
  let r;
  if (x < 0.40) {
    r = http.get(`${BASE_URL}/camiones`, Object.assign({ tags: { name: 'GET /camiones' } }, p));
  } else if (x < 0.65) {
    r = http.get(`${BASE_URL}/corridas`, Object.assign({ tags: { name: 'GET /corridas' } }, p));
  } else if (x < 0.90) {
    r = http.get(`${BASE_URL}/registros`, Object.assign({ tags: { name: 'GET /registros' } }, p));
  } else {
    const serie = CICLO_MIN + Math.floor(Math.random() * (CICLO_MAX - CICLO_MIN + 1));
    r = http.post(`${BASE_URL}/camiones/${serie}/avanzar`, null,
      Object.assign({ tags: { name: 'POST /camiones/{serie}/avanzar' } }, p));
  }
  check(r, { 'estado 2xx': (res) => res.status >= 200 && res.status < 300 });
  sleep(THINK_TIME);
}
