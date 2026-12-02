// Prueba de estrés: rampa agresiva 50 → 100 → 200 → 400 → 800 VUs para encontrar el punto de quiebre.
// Cada escalón: 20 s de subida + 40 s sostenido. Los umbrales se evalúan pero no abortan la prueba.
import { login, iteracion } from './comun.js';

const escalones = [50, 100, 200, 400, 800];
const stages = [];
for (const v of escalones) {
  stages.push({ duration: '20s', target: v });
  stages.push({ duration: '40s', target: v });
}
stages.push({ duration: '30s', target: 0 });

export const options = {
  stages,
  thresholds: {
    http_req_duration: ['p(95)<500'],
    http_req_failed: ['rate<0.01'],
  },
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)'],
  setupTimeout: '60s',
};

export function setup() { return login(); }
export default function (data) { iteracion(data); }
