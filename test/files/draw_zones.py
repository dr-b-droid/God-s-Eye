"""
draw_zones.py — Outil interactif pour définir les zones interdites (ROI)
Usage : python draw_zones.py
        python draw_zones.py --source video.mp4

Contrôles :
  Clic gauche  → ajouter un point à la zone en cours
  Entrée       → valider la zone en cours
  Z            → annuler le dernier point
  C            → effacer la zone en cours
  S            → sauvegarder toutes les zones dans config.py
  Q            → quitter
"""

import cv2
import numpy as np
import argparse
import config as cfg

COLORS = [(220,50,50),(50,180,220),(50,220,100),(220,180,50),(180,50,220)]
current_pts  = []
zones        = []
frame_ref    = None
fw, fh       = 1, 1


def mouse_callback(event, x, y, flags, param):
    global current_pts, frame_ref
    if event == cv2.EVENT_LBUTTONDOWN:
        current_pts.append((x, y))
        print(f"   Point ajouté : ({x}, {y}) → ({x/fw:.3f}, {y/fh:.3f})")


def draw_state(frame):
    display = frame.copy()
    # Zones validées
    for i, z in enumerate(zones):
        pts = np.array(z["pts"], dtype=np.int32)
        color = COLORS[i % len(COLORS)]
        overlay = display.copy()
        cv2.fillPoly(overlay, [pts], color)
        cv2.addWeighted(overlay, 0.25, display, 0.75, 0, display)
        cv2.polylines(display, [pts], True, color, 2)
        cx = int(np.mean(pts[:,0]))
        cy = int(np.mean(pts[:,1]))
        cv2.putText(display, z["name"], (cx-30, cy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 1)

    # Zone en cours
    if current_pts:
        for p in current_pts:
            cv2.circle(display, p, 5, (0,255,255), -1)
        if len(current_pts) > 1:
            cv2.polylines(display,
                          [np.array(current_pts, np.int32)],
                          False, (0,255,255), 1)

    # Instructions
    lines = [
        "Clic gauche: ajouter point",
        "Entree: valider zone",
        "Z: annuler dernier point",
        "C: effacer zone en cours",
        f"S: sauvegarder ({len(zones)} zones)",
        "Q: quitter",
    ]
    for i, l in enumerate(lines):
        cv2.putText(display, l, (10, 25+i*22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200,200,0), 1)
    return display


def save_to_config(zones_data):
    """Ecrit les zones dans config.py."""
    lines = []
    lines.append("ROI_ZONES = [\n")
    for z in zones_data:
        pts_pct = [(round(x/fw, 3), round(y/fh, 3)) for x, y in z["pts"]]
        color   = z["color"]
        lines.append(f'    {{\n')
        lines.append(f'        "name"   : "{z["name"]}",\n')
        lines.append(f'        "color"  : {color},\n')
        lines.append(f'        "points" : {pts_pct},\n')
        lines.append(f'    }},\n')
    lines.append("]\n")

    # Lire et remplacer dans config.py
    with open("config.py", "r", encoding="utf-8") as f:
        content = f.read()

    import re
    pattern = r"ROI_ZONES\s*=\s*\[.*?\]"
    new_block = "".join(lines).strip()
    new_content, n = re.subn(pattern, new_block, content, flags=re.DOTALL)
    if n == 0:
        new_content = content + "\n\n" + new_block

    with open("config.py", "w", encoding="utf-8") as f:
        f.write(new_content)
    print(f"\n  {len(zones_data)} zones sauvegardées dans config.py")


def run(source):
    global current_pts, zones, frame_ref, fw, fh

    cap = cv2.VideoCapture(0 if source == "webcam" else source)
    ret, frame = cap.read()
    if not ret:
        print("❌  Impossible de lire la source.")
        return

    fw = frame.shape[1]
    fh = frame.shape[0]
    frame_ref = frame.copy()
    cap.release()

    cv2.namedWindow("Définir zones ROI")
    cv2.setMouseCallback("Définir zones ROI", mouse_callback)

    print("\n🖊️  Définissez vos zones interdites :")
    print("   Cliquez pour ajouter des points → Entrée pour valider → S pour sauvegarder\n")

    zone_idx = len(zones)
    while True:
        display = draw_state(frame_ref)
        cv2.imshow("Définir zones ROI", display)
        key = cv2.waitKey(20) & 0xFF

        if key == ord("q"):
            break

        elif key == 13 and len(current_pts) >= 3:  # Entrée
            name = input(f"  Nom de la zone {zone_idx+1} : ").strip() or f"Zone {zone_idx+1}"
            color = COLORS[zone_idx % len(COLORS)]
            zones.append({"name": name, "pts": list(current_pts), "color": color})
            print(f"     Zone '{name}' ajoutée ({len(current_pts)} points)")
            current_pts = []
            zone_idx += 1

        elif key == ord("z") and current_pts:
            removed = current_pts.pop()
            print(f"   ↩  Dernier point supprimé ({removed})")

        elif key == ord("c"):
            current_pts = []
            print("   🗑  Zone en cours effacée")

        elif key == ord("s") and zones:
            save_to_config(zones)

    cv2.destroyAllWindows()
    if zones:
        answer = input("\nSauvegarder les zones dans config.py ? (o/n) : ")
        if answer.lower() in ("o", "y", "oui", "yes"):
            save_to_config(zones)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="webcam")
    args = parser.parse_args()
    run(args.source)
