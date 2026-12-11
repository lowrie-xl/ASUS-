"""生成 Aura Studio 的图标：exe 用 .ico，页面用 favicon.png。"""
from PIL import Image, ImageDraw

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

# 背景：蓝 → 紫 → 青 的斜向渐变圆角方
grad = Image.new("RGBA", (S, S))
gd = ImageDraw.Draw(grad)
c1 = (94, 124, 255)
c2 = (167, 139, 250)
c3 = (56, 225, 255)
for y in range(S):
    t = y / (S - 1)
    r = int(c1[0] + (c2[0] - c1[0]) * t * 0.6 + (c3[0] - c1[0]) * t * 0.4)
    g = int(c1[1] + (c2[1] - c1[1]) * t * 0.6 + (c3[1] - c1[1]) * t * 0.4)
    b = int(c1[2] + (c2[2] - c1[2]) * t * 0.6 + (c3[2] - c1[2]) * t * 0.4)
    gd.line([(0, y), (S, y)], fill=(r, g, b, 255))

mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=255)
img.paste(grad, (0, 0), mask)
d = ImageDraw.Draw(img)

# ---- 先算键位几何，再按内容画底板，避免底板下方留大片空白 ----
key_w, key_h = int(S * 0.079), int(S * 0.068)
gap = int(S * 0.019)
cols, rows = 7, 3
total_w = cols * key_w + (cols - 1) * gap
x0 = (S - total_w) // 2
bar_h = key_h
block_h = rows * key_h + (rows - 1) * gap + gap + bar_h
y0 = (S - block_h) // 2

margin = int(S * 0.042)
d.rounded_rectangle([x0 - margin, y0 - margin, x0 + total_w + margin, y0 + block_h + margin],
                    radius=int(S * 0.065), fill=(10, 13, 19, 244))

accent = {(1, 1): (56, 225, 255), (2, 2): (167, 139, 250), (0, 3): (255, 120, 180)}
for r in range(rows):
    for c in range(cols):
        x = x0 + c * (key_w + gap)
        y = y0 + r * (key_h + gap)
        col = accent.get((r, c), (223, 233, 255))
        d.rounded_rectangle([x, y, x + key_w, y + key_h],
                            radius=int(key_h * 0.3),
                            fill=(col[0], col[1], col[2], 255 if (r, c) in accent else 216))

# 空格条：两侧小键 + 中间长条
sy = y0 + rows * key_h + rows * gap
side_w = int(key_w * 1.45)
d.rounded_rectangle([x0, sy, x0 + side_w, sy + bar_h],
                    radius=int(bar_h * 0.3), fill=(223, 233, 255, 216))
d.rounded_rectangle([x0 + total_w - side_w, sy, x0 + total_w, sy + bar_h],
                    radius=int(bar_h * 0.3), fill=(223, 233, 255, 216))
bl = x0 + side_w + gap
br = x0 + total_w - side_w - gap
d.rounded_rectangle([bl, sy, br, sy + bar_h], radius=int(bar_h * 0.3), fill=(120, 170, 255, 240))

img.save("_build/icon.png")
img.resize((256, 256), Image.LANCZOS).save(
    "_build/icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
img.resize((64, 64), Image.LANCZOS).save("_build/favicon.png")
print("icon ok")
