# -*- coding: utf-8 -*-
"""
一次性构建脚本（仅开发时用，运行时不需要 Pillow）。
把按钮的两种状态渲染成"预乘 BGRA"位图二进制资源，供主程序零依赖加载。

资源格式: 8 字节头 [width:u32LE, height:u32LE] + w*h*4 字节预乘 BGRA。
"""
import os
import struct

from PIL import Image, ImageDraw, ImageFont

DIR = os.path.dirname(os.path.abspath(__file__))
W, H = 192, 168          # 物理像素(3840x2160 屏 = 2x 逻辑 96x84)
SS = 3                   # 超采样
BTN_W, BTN_H, BTN_R = 96.0, 84.0, 20.0
PILL_NORMAL = (37, 49, 61, 242)
PILL_PRESS = (61, 71, 81, 255)
ICON_WHITE = (246, 254, 255, 255)
LABEL_GRAY = (214, 224, 236, 255)


def _font(size_px):
    for name in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf"):
        p = os.path.join(r"C:\Windows\Fonts", name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size_px)
            except Exception:
                pass
    return ImageFont.load_default()


def render_button(w_px, h_px, pressed):
    W2, H2 = int(w_px * SS), int(h_px * SS)
    img = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fill = PILL_PRESS if pressed else PILL_NORMAL
    d.rounded_rectangle([0, 0, W2 - 1, H2 - 1], radius=int(BTN_R * SS), fill=fill)

    scale = w_px / BTN_W * SS
    lw = max(2, int(round(3.4 * scale)))
    white = ICON_WHITE[:3]

    head_w, head_h = int(30 * scale), int(20 * scale)
    head_layer = Image.new("RGBA", (head_w + lw * 4, head_h + lw * 4), (0, 0, 0, 0))
    hd = ImageDraw.Draw(head_layer)
    hd.rounded_rectangle([lw * 2, lw * 2, lw * 2 + head_w, lw * 2 + head_h],
                         radius=int(5 * scale), outline=white, width=lw)
    cx, cy = lw * 2 + head_w // 2, lw * 2 + head_h // 2
    lr = int(4.2 * scale)
    hd.ellipse([cx - lr, cy - lr, cx + lr, cy + lr], outline=white,
               width=max(2, lw // 2 + 1))
    head_layer = head_layer.rotate(14, resample=Image.BICUBIC, expand=True)

    ox = int(w_px * SS * 0.5 - head_layer.width / 2)
    oy = int(h_px * SS * 0.10)
    img.alpha_composite(head_layer, (ox, oy))

    d = ImageDraw.Draw(img)
    arm_x = int(38 * scale)
    top_y = oy + head_layer.height - int(2 * scale)
    elbow_y = int(56 * scale)
    base_y = int(60 * scale)
    d.line([(arm_x, top_y), (arm_x, elbow_y)], fill=white, width=lw)
    d.line([(arm_x, elbow_y), (int(30 * scale), base_y)], fill=white, width=lw)
    d.line([(int(24 * scale), base_y), (int(44 * scale), base_y)],
           fill=white, width=lw, joint="curve")

    fnt = _font(int(16 * scale))
    text = "展台"
    bb = d.textbbox((0, 0), text, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text((int(w_px * SS / 2 - tw / 2), int(h_px * SS * 0.70)), text,
           font=fnt, fill=LABEL_GRAY[:3])

    return img.resize((int(w_px), int(h_px)), Image.LANCZOS)


def to_premultiplied_bgra(img):
    px = img.load()
    w, h = img.size
    buf = bytearray(w * h * 4)
    i = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            buf[i] = (b * a) // 255
            buf[i + 1] = (g * a) // 255
            buf[i + 2] = (r * a) // 255
            buf[i + 3] = a
            i += 4
    return bytes(buf)


def main():
    for name, pressed in (("btn_normal.bin", False), ("btn_press.bin", True)):
        img = render_button(W, H, pressed)
        data = to_premultiplied_bgra(img)
        path = os.path.join(DIR, name)
        with open(path, "wb") as f:
            f.write(struct.pack("<II", W, H))
            f.write(data)
        print(name, len(data), "bytes")


if __name__ == "__main__":
    main()
