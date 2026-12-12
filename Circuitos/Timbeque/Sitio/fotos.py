"""Figura 3.10: panel de fotografías de los sitios A, B y C, y vista satelital del sitio B."""
from PIL import Image
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5})
D = "../Fotos/"
pan = [("WhatsApp Image 2026-11-21 at 12.10.28 PM.jpeg", None, "(a) Sitio A: patio de la subestación Timbeque II,\nfrente al edificio de control"),
       ("WhatsApp Image 2026-11-21 at 12.10.34 PM.jpeg", None, "(b) Sitio B: patio de materiales al norte de los puentes;\na la izquierda, una torre de la línea de 138 kV"),
       ("WhatsApp Image 2026-11-21 at 5.20.49 PM nueva.jpeg", None, "(c) Sitio C: área verde dentro del lazo del distribuidor vial"),
       ("Captura de pantalla 2026-11-21 160655.png", (129, 0, 796, 500), "(d) Sitio B en la imagen satelital,\nentre la calle La Fuente y el troncal de TIM208")]
fig, axs = plt.subplots(2, 2, figsize=(7.0, 5.9), dpi=220)
for ax, (f, crop, lab) in zip(axs.flat, pan):
    im = Image.open(D + f).convert("RGB")
    if crop: im = im.crop(crop)
    im = im.resize((1200, 900), Image.LANCZOS)
    ax.imshow(im); ax.set_axis_off()
    ax.text(0, -0.04, lab, fontsize=7.8, ha="left", va="top", transform=ax.transAxes)
    if "Captura" in f:
        ax.text(1190, 890, "Imagen: Google", fontsize=6, color="white", ha="right", va="bottom",
                bbox=dict(boxstyle="square,pad=0.15", fc="black", ec="none", alpha=0.45))
fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.1, wspace=0.04, hspace=0.24)
fig.savefig("fig310_sitios.jpg", bbox_inches="tight", pad_inches=0.04, pil_kwargs={"quality": 88})
print("ok")
