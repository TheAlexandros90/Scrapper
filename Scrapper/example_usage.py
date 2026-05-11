from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import List, Optional

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    fair_scrapers = importlib.import_module("fair_scrapers")
    WebScraperValencia = fair_scrapers.WebScraperValencia
    WebScrapperBologna = fair_scrapers.WebScrapperBologna
    WebScrapperMilano = fair_scrapers.WebScrapperMilano
else:
    from . import WebScraperValencia, WebScrapperBologna, WebScrapperMilano


def run_bologna_example(output_path: str) -> None:
    scraper = WebScrapperBologna("https://www.marca.bolognafiere.it")
    df = scraper.scrape_exhibitors(output_path=output_path)
    print(df.head())
    print(f"Resultado guardado en: {output_path}")


def run_milano_example(base_url: str, paths: List[str], output_path: str) -> None:
    scraper = WebScrapperMilano(base_url=base_url, paths=paths)
    df = scraper.scrape_exhibitors(file_name=output_path)
    print(df.head())
    print(f"Resultado guardado en: {output_path}")


def print_valencia_template() -> None:
    template = '''from fair_scrapers import WebScraperValencia

scraper = WebScraperValencia(
    url="https://tu-feria.com/exhibitors/{}",
    paths=["empresa-1", "empresa-2"],
    fields_to_scrap={
        "nombre": ".company-name",
        "telefono": ".company-phone",
        "direccion": ".company-address",
    },
    wait_timeout=20,
    max_retries=3,
    retry_delay=2,
    headless=True,
)

df = scraper.run()
scraper.write("valencia_exhibitors.xlsx", file_format="excel")
print(df.head())'''
    print(template)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ejemplos de ejecucion para la libreria de scrapers."
    )
    parser.add_argument(
        "example",
        choices=["bologna", "milano", "valencia-template"],
        help="Ejemplo que quieres ejecutar.",
    )
    parser.add_argument(
        "--output",
        default="",
        help="Ruta del archivo de salida. Si no indicas nada, se usa el nombre por defecto.",
    )
    parser.add_argument(
        "--base-url",
        default="",
        help="Base URL para el ejemplo de Milano.",
    )
    parser.add_argument(
        "--path",
        action="append",
        dest="paths",
        default=[],
        help="Path adicional para Milano. Puedes repetir --path varias veces.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.example == "bologna":
        output_path = args.output or "feria-bologna-leads.csv"
        run_bologna_example(output_path)
        return

    if args.example == "milano":
        if not args.base_url:
            parser.error("--base-url es obligatorio para el ejemplo de Milano")
        output_path = args.output or "scraping-Feria-Milan.csv"
        run_milano_example(args.base_url, args.paths, output_path)
        return

    print_valencia_template()


if __name__ == "__main__":
    main()