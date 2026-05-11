# Guia de Scraping con `fair_scrapers`

Esta documentacion esta pensada para pasar de una idea vaga de scraping a una configuracion concreta y reutilizable para una web real.

La libreria ya tiene dos bases comunes:

- `RequestsBaseScraper`: para webs donde el HTML ya viene en la respuesta HTTP.
- `SeleniumBaseScraper`: para webs que cargan contenido con JavaScript o necesitan navegador.

Encima de esas bases tienes varios scrapers de ejemplo:

- `WebScraperValencia`: orientado a scrapings por detalle de URL y campos configurables.
- `WebScrapperMilano`: orientado a listados con fichas de expositores.
- `WebScrapperBologna`: orientado a scrapings con `requests` y regex/HTML mixto.
- `WebScraperFrontale`: utilidades simples para scrapings HTTP.

## 1. Como pensar un scraping antes de programarlo

Antes de tocar codigo, responde estas preguntas:

1. Que quieres sacar exactamente.
2. Si la web es publica y estable o cambia mucho.
3. Si los datos aparecen ya en el HTML o se pintan con JavaScript.
4. Si necesitas scrapear una lista de fichas o una sola pagina.
5. Que columnas quieres en el resultado final.

Si no tienes esto claro, el scraping se vuelve fragil aunque el codigo sea correcto.

## 2. Cuando usar `requests` y cuando usar `selenium`

Usa `RequestsBaseScraper` cuando:

- El contenido aparece en `Ver codigo fuente` o en la respuesta HTTP.
- No necesitas hacer click, scroll o esperar renderizado.
- Quieres mas velocidad y menos consumo de recursos.

Usa `SeleniumBaseScraper` cuando:

- La web carga tarjetas, tablas o fichas con JavaScript.
- El contenido no esta en el HTML inicial.
- Necesitas esperar a un selector o simular navegador.

Regla practica:

- Si puedes sacar el dato con `requests` y `BeautifulSoup`, hazlo asi.
- Si la web depende del renderizado del navegador, usa `selenium`.

## 3. Arquitectura actual

### `BaseScraper`

Responsabilidades comunes:

- Guarda resultados en `self.records`.
- Expone `pandas_df` y `scrap_dict`.
- Exporta a CSV o Excel con `write()`.
- Incluye helpers como `extract_email()` y `find_matching_urls()`.

### `RequestsBaseScraper`

Incluye:

- `requests.Session()` compartida.
- `timeout`.
- `max_retries`.
- `retry_delay`.
- `fetch_html(url)`.

### `SeleniumBaseScraper`

Incluye:

- Inicializacion del navegador.
- `headless=True/False`.
- espera por `document.readyState == complete`.
- opcion de `wait_selector`.
- reintentos si falla la carga.

## 4. Ficha de configuracion para una web concreta

Copia y rellena este bloque antes de implementar el scraper:

```md
# Brief del scraping

- Nombre del proyecto:
- Web objetivo:
- Objetivo del scraping:
- Salida esperada: CSV / Excel / DataFrame
- Frecuencia de uso: puntual / diaria / semanal

# Tipo de web

- Los datos aparecen en HTML inicial: si / no
- La web necesita JavaScript: si / no
- Requiere login: si / no
- Hay paginacion: si / no
- Hay fichas de detalle: si / no

# Estrategia elegida

- Base elegida: RequestsBaseScraper / SeleniumBaseScraper
- URL base:
- Lista de paths o paginas:
- Selector o patron para enlaces de detalle:
- Selector de espera si usas selenium:

# Campos a extraer

| Campo | Selector o patron | Obligatorio | Ejemplo esperado |
|---|---|---|---|
| nombre |  | si/no |  |
| email |  | si/no |  |
| telefono |  | si/no |  |
| direccion |  | si/no |  |
| categoria |  | si/no |  |

# Riesgos

- La web bloquea scraping:
- El HTML cambia mucho:
- El email no siempre existe:
- Los datos vienen partidos en varias paginas:
```

Esta ficha obliga a definir el scraping antes de escribirlo y te evita improvisar selectores sin criterio.

## 5. Configuracion rapida si ya conoces los selectores

Si tu caso se parece a Valencia, puedes configurar un scraping sin crear una clase nueva.

```python
from fair_scrapers import WebScraperValencia

scraper = WebScraperValencia(
    url="https://miweb.com/exhibitors/{}",
    paths=["empresa-1", "empresa-2", "empresa-3"],
    fields_to_scrap={
        "nombre": ".company-name",
        "telefono": ".company-phone",
        "direccion": ".company-address",
        "categoria": ".company-category",
    },
    wait_timeout=20,
    max_retries=3,
    retry_delay=2,
    headless=True,
)

df = scraper.run()
scraper.write("resultado_valencia.xlsx", file_format="excel")
print(df.head())
```

Cuando este enfoque encaja bien:

- Tienes una lista de `paths`.
- Cada `path` lleva a una ficha.
- Cada campo sale de un selector CSS o una clase.

## 6. Plantilla para crear un scraper nuevo con `requests`

Usa esta plantilla si la web no necesita navegador:

```python
from urllib.parse import urljoin

from fair_scrapers.base import RequestsBaseScraper


class MiWebRequestsScraper(RequestsBaseScraper):
    def __init__(self, base_url: str):
        super().__init__(timeout=20, max_retries=3, retry_delay=2)
        self.base_url = base_url.rstrip("/")

    def scrape(self, output_path: str = "resultado.csv"):
        listado_html = self.fetch_html(self.base_url)
        soup = self.make_soup(listado_html)

        self.clear_records()
        for link in soup.select(".company-card a"):
            detail_url = urljoin(f"{self.base_url}/", link.get("href", ""))
            if not detail_url:
                continue

            detail_html = self.fetch_html(detail_url)
            detail_soup = self.make_soup(detail_html)

            self.records.append(
                {
                    "nombre": detail_soup.select_one(".company-name").get_text(strip=True)
                    if detail_soup.select_one(".company-name")
                    else "",
                    "email": self.extract_email(detail_html),
                    "pais": detail_soup.select_one(".country").get_text(strip=True)
                    if detail_soup.select_one(".country")
                    else "",
                    "url": detail_url,
                }
            )

        self.write(output_path, file_format="csv")
        self.close()
        return self.pandas_df
```

## 7. Plantilla para crear un scraper nuevo con `selenium`

Usa esta plantilla si la web pinta el contenido con JavaScript:

```python
from urllib.parse import urljoin

from fair_scrapers.base import SeleniumBaseScraper


class MiWebSeleniumScraper(SeleniumBaseScraper):
    def __init__(self, base_url: str):
        super().__init__(wait_timeout=20, max_retries=3, retry_delay=2, headless=True)
        self.base_url = base_url.rstrip("/")

    def scrape(self, output_path: str = "resultado.csv"):
        listado_html = self.fetch_html(self.base_url, wait_selector=".company-card")
        soup = self.make_soup(listado_html)

        self.clear_records()
        for link in soup.select(".company-card a"):
            detail_url = urljoin(f"{self.base_url}/", link.get("href", ""))
            if not detail_url:
                continue

            detail_html = self.fetch_html(detail_url, wait_selector=".company-name")
            detail_soup = self.make_soup(detail_html)

            self.records.append(
                {
                    "nombre": detail_soup.select_one(".company-name").get_text(strip=True)
                    if detail_soup.select_one(".company-name")
                    else "",
                    "email": self.extract_email(detail_html),
                    "url": detail_url,
                }
            )

        self.write(output_path, file_format="csv")
        self.close()
        return self.pandas_df
```

## 8. Ejemplos ya incluidos en la libreria

### Ejemplo Bologna

```powershell
python webscraping.py bologna --output "feria-bologna-leads.csv"
```

### Ejemplo Milano

```powershell
python webscraping.py milano --base-url "https://tu-feria.com/exhibitors" --path "page/1" --path "page/2" --output "scraping-Feria-Milan.csv"
```

### Plantilla Valencia

```powershell
python webscraping.py valencia-template
```

## 9. Como inspeccionar una web de forma ordenada

Proceso recomendado:

1. Abre la web en el navegador.
2. Localiza el dato que quieres extraer.
3. Inspecciona el HTML del elemento.
4. Decide si el selector sera por clase, id o estructura.
5. Comprueba si el contenido existe en el HTML inicial o solo aparece tras render.
6. Haz una prueba con un solo campo antes de scrapear todo.

Selectores normalmente robustos:

- `#id-unico`
- `.clase-estable`
- `.bloque .subbloque .campo`

Selectores fragiles:

- clases autogeneradas muy largas
- selectores basados en posicion (`div:nth-child(7)`)
- texto visible que cambia mucho

## 10. Errores tipicos

### El scraper no encuentra nada

Posibles causas:

- El selector esta mal.
- La web carga con JavaScript y estas usando `requests`.
- Estas esperando poco tiempo.

### El scraper devuelve HTML vacio o incompleto

Posibles causas:

- Falta `User-Agent`.
- La web bloquea bots.
- Hay redireccion o contenido bajo login.

### El email no sale aunque se ve en pantalla

Posibles causas:

- No esta en `mailto:`.
- Se construye con JavaScript.
- Esta ofuscado.

## 11. Recomendacion practica para nuevos casos

Si me das una web concreta, el orden correcto suele ser este:

1. Analizar si vale `requests` o hace falta `selenium`.
2. Definir una ficha de configuracion como la del apartado 4.
3. Probar 2 o 3 selectores manualmente.
4. Implementar un scraper minimo que saque solo `nombre`, `email` y `url`.
5. Ampliar campos cuando la estructura ya sea estable.

## 12. Dependencias

Instala lo necesario con:

```powershell
pip install pandas requests beautifulsoup4 selenium
```

Si usas Selenium, recuerda tener Chrome y su driver disponibles.

## 13. Plantilla para pedirme un scraping concreto

Si quieres convertir una web concreta en scraper sin empezar de cero, puedes copiar este bloque y rellenarlo:

```md
Quiero scrapear esta web:

- URL principal:
- Tipo de web: listado / fichas / tienda / directorio / otra
- Quiero sacar estos campos:
- El contenido aparece en HTML inicial o tras cargar JavaScript:
- Hay paginacion: si / no
- Hay enlaces a fichas de detalle: si / no
- Necesito CSV o Excel:
- Selectores que ya he localizado:
- Restricciones o problemas vistos:

Necesito que me propongas:

1. Si conviene `requests` o `selenium`.
2. La estructura del scraper.
3. Los selectores o patrones recomendados.
4. Un ejemplo de codigo adaptado a esta web.
```

Con ese bloque ya se puede aterrizar un caso real mucho mas rapido y con menos ambiguedad.

## 14. Nota de uso responsable

Antes de scrapear una web real, conviene revisar:

- si la informacion es publica
- si el ritmo de peticiones es razonable
- si hay restricciones de acceso, login o protecciones anti-bot
- si necesitas identificarte con `User-Agent` o reducir frecuencia

La idea de esta libreria es automatizar de forma ordenada, no lanzar scrapings agresivos o fragiles.