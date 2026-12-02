# Origen del SUT

| Dato | Valor |
|---|---|
| Repositorio | https://github.com/Rene3FG/ADO-Project |
| Rama | `Excel` |
| Commit copiado | `8bd3af64db16770404edbe1614ddfae4fa3e2165` (`8bd3af6` — "Demo: ADO-101 recorre las 6 estaciones, ADO-102 ruta corta") |
| Fecha de la copia | 2026-12-02 |

Copia de solo lectura del backend: archivos versionados en esa rama (`git ls-files`),
**excluyendo** `.git`, los cuadernos `*.ipynb` (exploratorios, no forman parte del
backend desplegado), `.env`, `credentials/` y cualquier frontend.

El repositorio ADO-Project no pertenece al autor de este portafolio: no se crearon
ramas ni se hizo push en él. Todos los cambios hechos durante la auditoría se
aplican aquí, sobre `sut/`, en commits separados, y se exportan como parches en
[`patches/`](patches/) (`git format-patch`) para poder aplicarlos al proyecto
original con `git am` (desde la raíz de ADO-Project: `git am -p2 sut/patches/*.patch`).
