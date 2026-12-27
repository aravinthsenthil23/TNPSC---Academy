"""Render original question figures without interpreting or redrawing them."""

import re
from pathlib import Path

import pymupdf
from PIL import Image

FIGURE_REFERENCE = re.compile(
    r"\b(?:graph|diagram|pie\s+chart|bar\s+chart|line\s+chart|histogram|scatter\s+plot|"
    r"(?:following|given|above|below)\s+figure|figure\s+(?:shows|above|below))\b"
    r"|வரைபட|கோட்டுப்பட|விளக்கப்பட|படத்தில்|கீழ்க்காணும்\s+பட", re.I,
)


def figure_reference(text: str | None) -> bool:
    return bool(text and FIGURE_REFERENCE.search(text))


def outset(rect: pymupdf.Rect, x: float, y: float) -> pymupdf.Rect:
    return pymupdf.Rect(rect.x0 - x, rect.y0 - y, rect.x1 + x, rect.y1 + y)


def plot_bounds(page: pymupdf.Page) -> list[pymupdf.Rect]:
    drawings = page.get_drawings()
    if len(drawings) > 500:
        return []
    groups: list[tuple[pymupdf.Rect, list[tuple[float, float]]]] = []
    for path in drawings:
        bounds = path["rect"]
        if max(bounds.width, bounds.height) < 4:
            continue
        segments = [
            (abs(item[1].x - item[2].x), abs(item[1].y - item[2].y))
            for item in path["items"] if item[0] == "l"
        ]
        if not segments:
            continue
        box = outset(bounds, 1, 1)
        linked = [group for group in groups if outset(group[0], 9, 9).intersects(box)]
        for group in linked:
            box |= group[0]
            segments.extend(group[1])
            groups.remove(group)
        groups.append((box, segments))

    return [
        box for box, segments in groups
        if box.width >= 55 and box.height >= 45 and len(segments) >= 4
        and box.get_area() <= page.rect.get_area() * .65
        and any(dx >= box.width * .45 and dy <= 3 for dx, dy in segments)
        and any(dy >= box.height * .5 and dx <= 3 for dx, dy in segments)
    ]


def choose_figure(page: pymupdf.Page, number: int, referenced: bool) -> pymupdf.Rect | None:
    regions = plot_bounds(page)
    if referenced:
        regions.extend(
            box for image in page.get_image_info()
            if (box := pymupdf.Rect(image["bbox"])).width >= page.rect.width * .18
            and box.height >= page.rect.height * .08
            and .025 <= box.get_area() / page.rect.get_area() <= .65
        )
    words = page.get_text("words")
    anchors = [
        word for word in words
        if word[4] in {f"{number}.", f"{number})", f"Q{number}."}
    ]
    if not regions or (not referenced and not anchors):
        return None
    if not anchors:
        return regions[0] if len(regions) == 1 else None
    anchor = min(anchors, key=lambda word: word[1])
    anchor_y = (anchor[1] + anchor[3]) / 2
    regions = [box for box in regions if box.x1 >= anchor[0] - 30]
    if not referenced:
        next_y = min((
            word[1] for word in words
            if word[1] > anchor[3] and abs(word[0] - anchor[0]) <= 10
            and re.fullmatch(r"(?:Q\s*\.?)?\d{1,3}[.)]", word[4], re.I)
        ), default=page.rect.y1)
        regions = [box for box in regions if anchor_y - 8 <= box.y0 and box.y1 < next_y]
    if not regions:
        return None

    def distance(box: pymupdf.Rect) -> float:
        return max(box.y0 - anchor_y, anchor_y - box.y1, 0)

    regions.sort(key=distance)
    closest = regions[0]
    if distance(closest) > page.rect.height * (.45 if referenced else .15):
        return None
    if len(regions) > 1 and distance(regions[1]) - distance(closest) < 20:
        return None
    return closest


def scan_plot_bounds(page: pymupdf.Page) -> pymupdf.Rect | None:
    """Recognize a clean pair of axes on a scanned page, or leave the page intact."""
    if not page.get_image_info():
        return None
    scale = min(1.2, 900 / max(page.rect.width, page.rect.height))
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY, alpha=False)
    mask = Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples).point(lambda value: 1 if value < 160 else 0)
    width, height = mask.size

    def strokes(data: bytes, stride: int, minimum: int):
        run = re.compile(rb"\x01{" + str(minimum).encode() + rb",}")
        return [
            (line, match.start(), match.end() - 1)
            for line, offset in enumerate(range(0, len(data), stride))
            for match in run.finditer(data[offset:offset + stride])
        ]

    horizontal = strokes(mask.tobytes(), width, max(20, int(width * .14)))
    # Transposing lets both axes use the same contiguous-stroke detector.
    vertical = strokes(mask.transpose(Image.Transpose.TRANSPOSE).tobytes(),
                       height, max(20, int(height * .07)))
    if len(horizontal) > 180 or len(vertical) > 180:
        return None

    matches = []
    for y, left, right in horizontal:
        for x, top, bottom in vertical:
            if abs(left - x) > 8 or abs(y - bottom) > 8:
                continue
            if not (.04 * width < x < .85 * width and .04 * height < top < .88 * height):
                continue
            if any(abs(other_x - right) <= 8 and abs(other_top - top) <= 12 and abs(other_bottom - bottom) <= 12
                   for other_x, other_top, other_bottom in vertical):
                continue
            candidate = (x, top, right, y)
            if not any(max(abs(a - b) for a, b in zip(candidate, seen)) <= 10 for seen in matches):
                matches.append(candidate)
    if len(matches) != 1:
        return None
    x0, y0, x1, y1 = matches[0]
    return pymupdf.Rect(
        page.rect.x0 + x0 / scale, page.rect.y0 + y0 / scale,
        page.rect.x0 + x1 / scale, page.rect.y0 + y1 / scale,
    )


def render_question_figure(path: Path, page_number: int, question_number: int, referenced: bool) -> bytes | None:
    with pymupdf.open(path) as pdf:
        page = pdf[page_number - 1]
        figure = choose_figure(page, question_number, referenced)
        if figure is None and referenced:
            figure = scan_plot_bounds(page)
        if figure is None and not referenced:
            return None
        # Include axis titles, tick labels, legends, and any formula just above the plot.
        clip = page.rect if figure is None else pymupdf.Rect(
            figure.x0 - 36, figure.y0 - 50, figure.x1 + 30, figure.y1 + 35,
        ) & page.rect
        scale = min(4, 2400 / max(clip.width, clip.height))
        return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=clip, alpha=False).tobytes("png")
