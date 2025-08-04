import typer
from pathlib import Path
from rich.console import Console

from hypercard.importer import AnkiImporter
from hypercard.db import init_db

app = typer.Typer(
    name="hypercard",
    help="Spaced Repetition for the Command Line.",
    add_completion=False,
)
console = Console()


@app.command(name="import")
def import_deck(
    apkg_path: Path = typer.Argument(
        ...,
        help="Path to the Anki .apkg file to import.",
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
        resolve_path=True,
    )
):
    """
    Import an Anki deck from a .apkg file into HyperCard.
    """
    console.print("Initializing database...")
    init_db()  # Ensure the database is ready

    console.print(f"Starting import of [bold cyan]{apkg_path.name}[/bold cyan]...")

    try:
        # The AnkiImporter handles opening, processing, and closing the apkg
        with AnkiImporter(str(apkg_path)) as importer:
            importer.translate_and_import()

        # The importer prints its own success message, but we can add one here too.
        console.print("[bold green]CLI command finished.[/bold green]")

    except FileNotFoundError as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"[bold red]An unexpected error occurred during import:[/bold red]")
        console.print_exception(show_locals=True)
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
