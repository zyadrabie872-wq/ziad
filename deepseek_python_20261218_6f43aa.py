"""يولّد أيقونات PNG 192 و512 باستخدام Pillow."""
from PIL import Image, ImageDraw
import os

os.makedirs("static/icons", exist_ok=True)
for size in (192, 512):
    img = Image.new("RGB", (size, size), "#0f172a")
    d = ImageDraw.Draw(img)
    pad = size // 8
    d.rounded_rectangle([pad, pad, size - pad, size - pad],
                        radius=size // 6, fill="#38bdf8")
    d.text((size // 2, size // 2), "Q", fill="#0f172a", anchor="mm")
    img.save(f"static/icons/icon-{size}.png")
print("تم توليد الأيقونات")