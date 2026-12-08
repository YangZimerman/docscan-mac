import cv2
import numpy as np

from docscan.enhance import (
    RED_MODE_THRESHOLD,
    clean_borders,
    erase_regions,
    red_fraction,
    remove_edge_components,
)
from docscan.settings import EraseRect


def test_red_seal_is_detected():
    image = np.full((600, 600, 3), 255, dtype=np.uint8)
    cv2.circle(image, (420, 420), 60, (30, 30, 190), 8)
    assert red_fraction(image) > RED_MODE_THRESHOLD


def test_white_page_is_not_colour_mode():
    image = np.full((600, 600, 3), 255, dtype=np.uint8)
    cv2.putText(image, "TEXT", (30, 80), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 3)
    assert red_fraction(image) < RED_MODE_THRESHOLD


def test_erase_region_sets_white():
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    out = erase_regions(image, [EraseRect(0, 0, 0.5, 0.5)])
    assert out[10, 10].tolist() == [255, 255, 255]
    assert out[80, 80].tolist() == [0, 0, 0]


def test_border_cleanup_preserves_dark_content():
    image = np.full((500, 400, 3), 235, dtype=np.uint8)
    cv2.putText(image, "KEEP", (40, 260), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 0), 5)
    out = clean_borders(image, (0.05, 0.05, 0.05, 0.05))
    assert int(out[10, 10].min()) == 255  # light margin becomes white
    assert int(out[180:280, 30:220].min()) < 60  # dark text remains


def test_edge_component_removal_removes_bottom_bar():
    image = np.full((400, 300, 3), 255, dtype=np.uint8)
    image[-5:, :] = 0
    out = remove_edge_components(image)
    assert int(out[-1, :].min()) == 255
