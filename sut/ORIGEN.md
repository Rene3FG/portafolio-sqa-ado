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
original con `git am`. Los parches se generaron con `--relative=sut`, así que sus rutas son las del
repositorio original:

```bash
cd ADO-Project && git checkout Excel
git am /ruta/al/portafolio-sqa-ado/sut/patches/*.patch
```

| Parche | Commit en este repo | Cambio |
|---|---|---|
| [`0001-SUT-GET-health-…patch`](patches/0001-SUT-GET-health-con-SELECT-1-200-ok-503-sin-BD.patch) | `6089251` | `GET /health` (200 / 503) |
| [`0002-SUT-migration_008-…patch`](patches/0002-SUT-migration_008-ndices-de-rendimiento-en-movements.patch) | `98922e2` | `migration_008_indices_rendimiento.sql` |

Se verificó con `git apply --check` que ambos aplican limpio sobre `8bd3af6`.
