# CAPDESIS GitHub Pages (`capdesis.github.io`)

Sitio estático público en GitHub Pages para **CAPDESIS**. Es solo un conjunto de redirecciones: la raíz va a `capdesis.com` y las rutas heredadas de **Fotos de clase** (`photos_class/`, `photos_class/privacy.html`) redirigen a ClassPhotos, el sitio vigente del producto (#5). El espejo estático anterior quedó retirado: anunciaba el precio de un prototipo y un aviso de privacidad que ya no describían el producto.

Public static GitHub Pages site for **CAPDESIS**. It is only a set of redirects: the root goes to `capdesis.com` and the legacy **Fotos de clase** routes (`photos_class/`, `photos_class/privacy.html`) redirect to ClassPhotos, the current product site (#5). The former static mirror is retired: it advertised a prototype price and a privacy notice that no longer described the product.

## Estructura del repositorio / Repository structure

```text
.
├── .github/
│   ├── tests/test_site.py      # Pruebas offline de HTML, CSP, enlaces, workflows y artefacto Pages
│   └── workflows/
│       ├── deploy-pages.yml    # Build y publicación de _site + /version.json en GitHub Pages
│       ├── develop-check.yml   # Admisión de integración para PRs hacia develop/main
│       └── pages-check.yml     # Pruebas estáticas y escaneo gitleaks en PRs y push a main
├── scripts/
│   └── build_pages_site.py     # Empaqueta solo los archivos publicables y sella version.json
├── AGENTS.md                   # Reglas operativas del repositorio
├── 404.html                    # Página 404 personalizada con enlaces a sitios canónicos
├── index.html                  # Redirección raíz hacia https://capdesis.com/ / Root redirect to https://capdesis.com/
└── photos_class/
    ├── index.html              # Redirección hacia https://classphotos.com.mx/ / Redirect to https://classphotos.com.mx/
    ├── privacy.html            # Redirección hacia https://classphotos.com.mx/privacy.html / Redirect to https://classphotos.com.mx/privacy.html
    ├── icon.png                # Ícono heredado (ya no referenciado) / Legacy icon (no longer referenced)
    └── shots/                  # Capturas heredadas (ya no referenciadas) / Legacy screenshots (no longer referenced)
        ├── 01-materias.jpg
        ├── 01-materias.webp
        ├── 03-fotos.jpg
        ├── 03-fotos.webp
        ├── 04-visor.jpg
        ├── 04-visor.webp
        ├── 05-horario.jpg
        └── 05-horario.webp
```

## Arquitectura estática y CSP / Static design & CSP

- **HTML puro, sin JavaScript / Pure HTML, no JavaScript:** las páginas de redirección (`index.html`, `photos_class/index.html`, `photos_class/privacy.html`) usan `<link rel="canonical">`, `<meta name="robots" content="noindex, follow">` y `<meta http-equiv="refresh">` con enlace visible de respaldo; `404.html` enlaza a los sitios canónicos sin redirección automática. Sin compilación ni dependencias externas.
- **Content Security Policy estricta / Strict CSP:** las cuatro páginas (`index.html`, `404.html`, `photos_class/index.html`, `photos_class/privacy.html`) declaran `<meta http-equiv="Content-Security-Policy" ...>` con `default-src 'none'`, `base-uri 'none'` y `form-action 'none'`.
- **Sin backend ni recopilación de datos / No backend or tracking:** el sitio no sirve contenido propio ni recopila datos; solo redirige a los sitios canónicos.

## Vista previa local / Local preview

Desde la raíz del repositorio, levanta cualquier servidor HTTP estático y abre `http://localhost:8080/photos_class/`:

```bash
python3 -m http.server 8080
```

## Publicación y CI / Publishing & CI

- **GitHub Pages:** `deploy-pages.yml` (`ubuntu-latest`) prepara el artefacto con `scripts/build_pages_site.py`, excluye metadatos internos (`.github/`, `scripts/`, `README.md`, `AGENTS.md`) y genera `/version.json` con el `sha` exacto desplegado desde `main`. Para que `/version.json` no sea sobrescrito por el flujo heredado `pages-build-deployment`, el origen de Pages en GitHub debe configurarse como **GitHub Actions** (`build_type: workflow`).
- **CI:** `pages-check.yml` ejecuta `python3 -I .github/tests/test_site.py -v` y `gitleaks` (pinneado por SHA/SHA-256) en cada PR y push a `main` (incluye pruebas negativas de enlaces rotos, CSP y HTML malformado, además de comprobar la ausencia de textos obsoletos del espejo retirado). `develop-check.yml` valida los PRs de integración hacia `develop`/`main`.

## Soporte / Support

- Reportes e incidencias: [GitHub Issues](https://github.com/CAPDESIS/capdesis.github.io/issues) (no adjuntes fotos, horarios ni datos personales).

## Prueba local y entrega

Ejecuta `python3 -I .github/tests/test_site.py -v` desde la raíz con Python 3.9 o posterior.
Comprueba las redirecciones canónicas, la ausencia de contenido obsoleto,
los enlaces y recursos locales, los fragmentos, la política de contenido,
las pruebas negativas (enlace roto, CSP incompleta y HTML malformado),
el empaquetado de `_site` + `/version.json` y el endurecimiento de los workflows
sin consultar sitios externos.
El PR a `main` y su push ejecutan la misma prueba en Linux. Consulta [AGENTS.md](AGENTS.md) antes de elegir la rama base.

En modo activo, `develop` recibe los PR de trabajo. El supervisor valida el lote
antes de llegar a `main`. Comprueba que la última compilación de Pages corresponde
al commit integrado y que el contenido público de `/`, `/photos_class/` y
`/photos_class/privacy.html` coincide con los tres archivos HTML de ese commit.
Si el sitio aún sirve una versión anterior, la entrega queda pendiente.
