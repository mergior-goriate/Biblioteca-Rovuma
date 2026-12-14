"""Check the processor's OCR binaries and languages against an image-only PDF."""
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont
from documents.management.commands.index_document import extract


def main():
    languages = check_output(["tesseract", "--list-langs"], text=True, timeout=15).splitlines()
    if not {"por", "eng"}.issubset(languages):
        raise RuntimeError("Faltam os modelos de OCR em português ou inglês.")
    with TemporaryDirectory() as directory:
        pdf = Path(directory) / "teste.pdf"
        page = Image.new("RGB", (1500, 500), "white")
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 70)
        ImageDraw.Draw(page).multiline_text((90, 120), "Biblioteca Rovuma\nPesquisa e leitura", fill="black", font=font, spacing=24)
        page.save(pdf, "PDF", resolution=160)
        if "biblioteca" not in extract(pdf, ocr=True).casefold():
            raise RuntimeError("Falha no ensaio de OCR com PDF sem camada de texto.")


if __name__ == "__main__":
    main()
