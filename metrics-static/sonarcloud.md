# SonarCloud: cómo conectar el análisis continuo

La configuración ya está en el repositorio:

* [`../sonar-project.properties`](../sonar-project.properties): analiza solo `sut/` (excluye pruebas,
  demo y scripts) e importa los reportes que generan los scripts de este portafolio: cobertura
  (`coverage.xml`), resultados JUnit, flake8 y bandit.
* [`../.github/workflows/sonarcloud.yml`](../.github/workflows/sonarcloud.yml): workflow de GitHub
  Actions que lanza el escáner en cada push a `main`.

## Pasos (una sola vez)

1. Entrar a <https://sonarcloud.io> con **"Log in with GitHub"** y autorizar la app de SonarCloud
   para la cuenta `Rene3FG`.
2. **+ → Analyze new project** → elegir el repositorio `portafolio-sqa-ado`. Si SonarCloud propone
   otra organización o llave de proyecto, copiarlas a `sonar.organization` y `sonar.projectKey` en
   `sonar-project.properties`.
3. En **Administration → Analysis Method** desactivar *Automatic Analysis*, porque el análisis
   automático ignora los reportes de cobertura. Elegir **GitHub Actions**.
4. SonarCloud muestra un `SONAR_TOKEN`: copiarlo a **GitHub → Settings → Secrets and variables →
   Actions → New repository secret** con el nombre `SONAR_TOKEN`.
5. Antes de cada push, generar los reportes que SonarCloud importa:
   ```bash
   metrics-static/run_static.sh          # flake8_report.txt, bandit_report.json
   tests-functional/run_tests.sh         # results/coverage.xml, results/junit.xml
   git add -A && git commit -m "reportes" && git push
   ```
   (Alternativa: añadir esos dos pasos al workflow, con un servicio `postgres` para las pruebas.)
6. Revisar el panel: *Quality Gate*, *Reliability*, *Security Hotspots* (aparecerán los 19 B608, que se
   marcan como *Safe* con la justificación de [`deuda_tecnica.md`](deuda_tecnica.md#31-bandit-22-hallazgos-revisados-uno-por-uno))
   y *Maintainability* (deuda en minutos y calificación A–E).

## Análisis local sin cuenta (opcional)

```bash
docker run --rm -e SONAR_HOST_URL=https://sonarcloud.io -e SONAR_TOKEN=<token> \
  -v "$PWD:/usr/src" sonarsource/sonar-scanner-cli
```

## Estado

`TODO (manual)`: conectar el repositorio requiere iniciar sesión en SonarCloud con la cuenta de GitHub
del alumno y crear el secreto `SONAR_TOKEN`. No se puede automatizar sin esas credenciales, así que
este portafolio **no incluye cifras de SonarCloud**; todas las métricas estáticas provienen de
radon, flake8, bandit, pylint y `cbo_lcom.py`, ejecutados localmente.
