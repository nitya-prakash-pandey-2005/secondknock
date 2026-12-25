"""One contact sheet of the test pictures: python film/sheet.py <folder> <out.jpg> [columns]"""

import sys
from pathlib import Path

import cv2
import numpy as np

folder, out, columns = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3
tiles = []
for file in sorted(folder.glob("*.jpg")):
    tile = cv2.resize(cv2.imread(str(file)), (640, 360), interpolation=cv2.INTER_AREA)
    cv2.putText(tile, file.stem, (8, 350), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
    cv2.putText(tile, file.stem, (8, 350), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    tiles.append(tile)
tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % columns)
cv2.imwrite(out, np.vstack([np.hstack(tiles[n : n + columns]) for n in range(0, len(tiles), columns)]), [1, 88])
