// Prueba de carga (línea base): rampa → meseta → bajada.
//   docker compose run --rm k6 run --out influxdb=http://influxdb:8086/k6 load_test.js
import { login, iteracion } from './comun.js';

const VUS = Number(__ENV.VUS || 30);

export const options = {
  stages: [
    { duration: '1m', target: VUS },   // rampa
    { duration: '3m', target: VUS },   // meseta
    { duration: '30s', target: 0 },    // bajada
  ],
  thresholds: {
    http_req_duration: ['p(95)<500'],
    http_req_failed: ['rate<0.01'],
  },
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)'],
};

export function setup() { return login(); }
export default function (data) { iteracion(data); }
