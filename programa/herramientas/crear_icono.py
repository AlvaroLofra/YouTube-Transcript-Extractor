"""
Dibuja el icono del programa (diseño propio, sin marcas de terceros) y lo guarda en programa/web/:
  - icono.ico (16 a 256 px): icono del .exe y de la pestaña del navegador.
  - icono.png (256 px): para el README.

Motivo: una hoja con líneas de texto sobre fondo oscuro y, debajo, la barra de capítulos
segmentada en rojo que usa la propia interfaz. Requiere Pillow (requirements-dev.txt).
Uso: python programa/herramientas/crear_icono.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

WEB = Path(__file__).resolve().parent.parent / "web"
INK, SHEET, LINE, RED, RULE = "#17212b", "#ffffff", "#c9d2dc", "#d3392e", "#5b6977"
SIZE = 1024  # se dibuja grande y se reduce: bordes suaves en todos los tamaños


def draw() -> Image.Image:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((32, 32, SIZE - 32, SIZE - 32), radius=200, fill=INK)

    # Hoja con la esquina doblada
    left, top, right, bottom, fold = 250, 170, 774, 700, 120
    d.polygon([(left, top), (right - fold, top), (right, top + fold), (right, bottom), (left, bottom)], fill=SHEET)
    d.polygon([(right - fold, top), (right - fold, top + fold), (right, top + fold)], fill=LINE)

    # Líneas de texto (la última más corta, como un párrafo)
    for i, width in enumerate((380, 420, 420, 300)):
        y = 330 + i * 85
        d.rounded_rectangle((left + 60, y, left + 60 + width, y + 36), radius=18, fill=LINE)

    # Barra de capítulos segmentada, como la de la interfaz
    y0, y1 = 780, 860
    segments = [(250, 520, RED), (545, 650, RED), (675, 774, RULE)]
    for x0, x1, color in segments:
        d.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=color)
    return img


def main() -> None:
    img = draw()
    WEB.mkdir(exist_ok=True)
    img.save(WEB / "icono.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    img.resize((256, 256), Image.LANCZOS).save(WEB / "icono.png", optimize=True)
    print(f"Icono guardado en {WEB / 'icono.ico'} y {WEB / 'icono.png'}")


if __name__ == "__main__":
    main()
