"""Code-drawn Jarvis identity shared by tray, window and floating orb."""
from pathlib import Path
from PIL import Image, ImageDraw

ASSET_DIR = Path(__file__).resolve().parent / 'assets'


def draw_icon(size=256):
    scale = 4
    image = Image.new('RGBA', (size * scale, size * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    def box(values):
        return tuple(int(v * size * scale / 256) for v in values)
    draw.ellipse(box((5, 5, 251, 251)), fill='#0c1726', outline='#20394c', width=max(1, size*scale//64))
    draw.arc(box((32, 32, 224, 224)), 35, 310, fill='#55e4c3', width=max(2, size*scale//22))
    draw.arc(box((54, 54, 202, 202)), 215, 475, fill='#5ca9ee', width=max(2, size*scale//55))
    # Four voice bars stay legible at tray scale.
    for x, top, bottom in [(83,112,145),(108,83,174),(133,65,191),(158,99,157)]:
        draw.rounded_rectangle(box((x,top,x+14,bottom)), radius=max(1,size*scale//32), fill='#dbfff6')
    draw.ellipse(box((211, 87, 237, 113)), fill='#55e4c3')
    return image.resize((size, size), Image.Resampling.LANCZOS)


def build_assets():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    draw_icon(512).save(ASSET_DIR / 'jarvis.png')
    draw_icon(256).save(ASSET_DIR / 'jarvis.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])


if __name__ == '__main__':
    build_assets()
