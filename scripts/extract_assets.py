#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import re
import shutil
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT_DIR = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT_DIR / "asset"
OUT_DIR = ASSET_DIR / "runtime"
PREVIEW_DIR = OUT_DIR / "previews"

DEFAULT_SPRITE_ROWS = 5
DEFAULT_SPRITE_COLS = 4
BG_COLS = 4
BG_ROWS = 4

SPRITE_ROW_COUNT_OVERRIDES: dict[str, int] = {
    "Gemini_Generated_Image_d4n7wqd4n7wqd4n7.png": 3,
}

SPRITE_ROW_LAYOUT_OVERRIDES: dict[str, list[int]] = {
    # rows: [r0, r1, r2, r3, r4]
    "Gemini_Generated_Image_5mch205mch205mch.png": [3, 3, 3, 4, 4],
    "Gemini_Generated_Image_u2yfdju2yfdju2yf.png": [3, 3, 3, 4, 4],
    "Gemini_Generated_Image_hsaa5jhsaa5jhsaa.png": [3, 4, 3, 4, 4],
    "Gemini_Generated_Image_d4n7wqd4n7wqd4n7.png": [6, 6, 6],
}

SPRITE_GROUP_TAG_OVERRIDES: dict[str, dict[int, str]] = {
    # row index -> tag
    # This sheet has a row where body and red hazard are baked together.
    "Gemini_Generated_Image_hsaa5jhsaa5jhsaa.png": {2: "mixed"},
}

SPRITE_GROUP_DEFAULT_TAG_OVERRIDES: dict[str, str] = {
    "Gemini_Generated_Image_d4n7wqd4n7wqd4n7.png": "item",
}

SPRITE_GROUP_MODE_OVERRIDES: dict[str, str] = {
    "Gemini_Generated_Image_d4n7wqd4n7wqd4n7.png": "single",
}

SPRITE_SINGLE_GROUP_ROLE_OVERRIDES: dict[str, str] = {
    "Gemini_Generated_Image_d4n7wqd4n7wqd4n7.png": "pickup_items",
}

SHEET_ENTITY_ALIASES: dict[str, str] = {
    "Gemini_Generated_Image_5mch205mch205mch.png": "enemy_pack_a",
    "Gemini_Generated_Image_u2yfdju2yfdju2yf.png": "enemy_pack_b",
    "Gemini_Generated_Image_hsaa5jhsaa5jhsaa.png": "enemy_snail_pack",
    "Gemini_Generated_Image_6ay7de6ay7de6ay7.png": "circuit_board",
    "Gemini_Generated_Image_d4n7wqd4n7wqd4n7.png": "electronics_item_pack",
}

SPRITE_ROW_ROLE_OVERRIDES: dict[str, list[str]] = {
    # row index order: 0..4
    "Gemini_Generated_Image_5mch205mch205mch.png": [
        "worm_idle",
        "crawler_move",
        "bat_fly",
        "snail_attack",
        "snail_turret_shoot",
    ],
    "Gemini_Generated_Image_u2yfdju2yfdju2yf.png": [
        "worm_attack",
        "crawler_attack",
        "bat_sonic",
        "snail_shock",
        "snail_turret_energy",
    ],
    "Gemini_Generated_Image_hsaa5jhsaa5jhsaa.png": [
        "snail_idle",
        "snail_transform",
        "snail_hazard_mixed",
        "snail_blue_move",
        "snail_blue_shoot",
    ],
}

SPRITE_FRAME_NAME_OVERRIDES: dict[str, dict[int, str]] = {
    "Gemini_Generated_Image_d4n7wqd4n7wqd4n7.png": {
        0: "electrolytic_capacitor_blue",
        1: "tantalum_capacitor_orange",
        2: "dip_ic_chip",
        3: "breadboard_small",
        4: "resistor_axial",
        5: "toroidal_inductor",
        6: "heatsink_aluminum",
        7: "led_red",
        8: "transistor_to220",
        9: "diode_axial",
        10: "tact_switch_blue",
        11: "audio_usb_cable",
        12: "battery_9v",
        13: "soldering_iron",
        14: "wire_stripper",
        15: "side_cutter",
        16: "relay_blue",
        17: "toolbox_metal",
    }
}


def sprite_layout_for(source_name: str) -> tuple[int, list[int]]:
    rows = int(SPRITE_ROW_COUNT_OVERRIDES.get(source_name, DEFAULT_SPRITE_ROWS))
    row_cols = SPRITE_ROW_LAYOUT_OVERRIDES.get(source_name)
    if row_cols is None:
        row_cols = [DEFAULT_SPRITE_COLS] * rows
    else:
        row_cols = list(row_cols)
        if len(row_cols) != rows:
            if len(row_cols) > rows:
                row_cols = row_cols[:rows]
            else:
                row_cols.extend([DEFAULT_SPRITE_COLS] * (rows - len(row_cols)))
    return rows, row_cols


def resolve_frame_basename(source_name: str, grid_index: int, fallback_index: int) -> str:
    name_map = SPRITE_FRAME_NAME_OVERRIDES.get(source_name, {})
    named = name_map.get(int(grid_index))
    return f"{named}.png" if named else f"{fallback_index:02d}.png"


def build_sprite_groups(source_name: str, entries: list[dict]) -> list[tuple[str, list[dict]]]:
    mode = SPRITE_GROUP_MODE_OVERRIDES.get(source_name, "rows")
    if mode == "single":
        sorted_entries = sorted(entries, key=lambda e: (int(e["grid_row"]), int(e["grid_col"]), int(e["grid_index"])))
        return [("all", sorted_entries)]
    return split_row_groups(entries)


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def grid_boxes(width: int, height: int, cols: int, rows: int) -> list[tuple[int, int, int, int]]:
    x_edges = [round(i * width / cols) for i in range(cols + 1)]
    y_edges = [round(i * height / rows) for i in range(rows + 1)]
    boxes: list[tuple[int, int, int, int]] = []
    for r in range(rows):
        for c in range(cols):
            boxes.append((x_edges[c], y_edges[r], x_edges[c + 1], y_edges[r + 1]))
    return boxes


def _signal_ranges(signal: np.ndarray, threshold: float, min_len: int) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    i = 0
    n = len(signal)
    while i < n:
        if signal[i] > threshold:
            j = i
            while j < n and signal[j] > threshold:
                j += 1
            if (j - i) >= min_len:
                ranges.append((i, j))
            i = j
        else:
            i += 1
    return ranges


def _smooth_signal(values: np.ndarray, window: int = 9) -> np.ndarray:
    if window <= 1:
        return values.astype(np.float32)
    pad = window // 2
    padded = np.pad(values.astype(np.float32), (pad, pad), mode="edge")
    kernel = np.ones(window, dtype=np.float32) / float(window)
    return np.convolve(padded, kernel, mode="valid")


def detect_layout_mask(image: Image.Image) -> np.ndarray:
    rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
    h, w, _ = rgb.shape
    b = max(24, min(h, w) // 16)
    border = np.concatenate(
        [rgb[:b, :, :].reshape(-1, 3), rgb[-b:, :, :].reshape(-1, 3), rgb[:, :b, :].reshape(-1, 3), rgb[:, -b:, :].reshape(-1, 3)],
        axis=0,
    )
    min_ch_border = border.min(axis=1)
    white_floor = int(np.percentile(min_ch_border, 28)) - 3
    white_floor = max(220, min(252, white_floor))

    mn = rgb.min(axis=2)
    spread = rgb.max(axis=2) - mn
    # Foreground if sufficiently dark or chromatic compared to white paper background.
    fg = (mn < white_floor) | (spread > 18)
    return fg


def detect_row_ranges(layout_mask: np.ndarray, expected_rows: int) -> list[tuple[int, int]]:
    row_signal = _smooth_signal(layout_mask.sum(axis=1), window=9)
    threshold = max(80.0, float(row_signal.max()) * 0.08)
    ranges = _signal_ranges(row_signal, threshold=threshold, min_len=40)
    if len(ranges) == expected_rows:
        return ranges
    return []


def detect_col_ranges(row_mask: np.ndarray) -> list[tuple[int, int]]:
    col_signal = _smooth_signal(row_mask.sum(axis=0), window=9)
    threshold = max(30.0, float(col_signal.max()) * 0.12)
    return _signal_ranges(col_signal, threshold=threshold, min_len=25)


def sprite_cell_specs(source_name: str, image: Image.Image) -> list[dict]:
    width, height = image.size
    rows, row_cols = sprite_layout_for(source_name)

    layout_mask = detect_layout_mask(image)
    row_ranges = detect_row_ranges(layout_mask, expected_rows=rows)
    if not row_ranges:
        y_edges = [round(i * height / rows) for i in range(rows + 1)]
        row_ranges = [(y_edges[i], y_edges[i + 1]) for i in range(rows)]

    specs: list[dict] = []
    grid_index = 0
    for row in range(rows):
        y0, y1 = row_ranges[row]
        expected_cols = max(1, int(row_cols[row]))
        detected_cols = detect_col_ranges(layout_mask[y0:y1, :])

        col_ranges: list[tuple[int, int]]
        if len(detected_cols) == expected_cols:
            col_ranges = detected_cols
        elif len(detected_cols) > expected_cols:
            by_width = sorted(detected_cols, key=lambda r: (r[1] - r[0]), reverse=True)
            col_ranges = sorted(by_width[:expected_cols], key=lambda r: r[0])
        else:
            x_edges = [round(i * width / expected_cols) for i in range(expected_cols + 1)]
            col_ranges = [(x_edges[i], x_edges[i + 1]) for i in range(expected_cols)]

        for col, (raw_x0, raw_x1) in enumerate(col_ranges):
            pad_x = 10
            pad_y = 8
            x0 = max(0, int(raw_x0) - pad_x)
            x1 = min(width, int(raw_x1) + pad_x)
            yy0 = max(0, int(y0) - pad_y)
            yy1 = min(height, int(y1) + pad_y)
            specs.append(
                {
                    "grid_index": grid_index,
                    "grid_row": row,
                    "grid_col": col,
                    "row_cols": expected_cols,
                    "box": (x0, yy0, x1, yy1),
                }
            )
            grid_index += 1
    return specs


def image_kind(image: Image.Image) -> str:
    rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
    h, w, _ = rgb.shape
    b = max(24, min(h, w) // 16)
    border = np.concatenate(
        [rgb[:b, :, :].reshape(-1, 3), rgb[-b:, :, :].reshape(-1, 3), rgb[:, :b, :].reshape(-1, 3), rgb[:, -b:, :].reshape(-1, 3)],
        axis=0,
    )
    luma = border.mean(axis=1)
    spread = border.max(axis=1) - border.min(axis=1)
    if float(luma.mean()) >= 210 and float(spread.mean()) <= 18:
        return "sprite_sheet"
    return "background_sheet"


def flood_background(bg_candidate: np.ndarray) -> np.ndarray:
    h, w = bg_candidate.shape
    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()

    for x in range(w):
        if bg_candidate[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if bg_candidate[h - 1, x] and not visited[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if bg_candidate[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if bg_candidate[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        y, x = q.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if ny < 0 or ny >= h or nx < 0 or nx >= w:
                continue
            if visited[ny, nx] or not bg_candidate[ny, nx]:
                continue
            visited[ny, nx] = True
            q.append((ny, nx))
    return visited


def remove_small_components(mask: np.ndarray, min_area: int) -> np.ndarray:
    h, w = mask.shape
    visited = np.zeros((h, w), dtype=bool)
    result = np.zeros((h, w), dtype=bool)
    ys, xs = np.where(mask)
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        q: deque[tuple[int, int]] = deque([(sy, sx)])
        visited[sy, sx] = True
        comp: list[tuple[int, int]] = []
        while q:
            y, x = q.popleft()
            comp.append((y, x))
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if ny < 0 or ny >= h or nx < 0 or nx >= w:
                    continue
                if visited[ny, nx] or not mask[ny, nx]:
                    continue
                visited[ny, nx] = True
                q.append((ny, nx))
        if len(comp) >= min_area:
            for y, x in comp:
                result[y, x] = True
    return result


def collect_components(mask: np.ndarray, min_area: int) -> list[dict]:
    h, w = mask.shape
    visited = np.zeros((h, w), dtype=bool)
    comps: list[dict] = []
    ys, xs = np.where(mask)
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        q: deque[tuple[int, int]] = deque([(sy, sx)])
        visited[sy, sx] = True
        pixels: list[tuple[int, int]] = []
        min_x = max_x = sx
        min_y = max_y = sy
        while q:
            y, x = q.popleft()
            pixels.append((y, x))
            if x < min_x:
                min_x = x
            if x > max_x:
                max_x = x
            if y < min_y:
                min_y = y
            if y > max_y:
                max_y = y
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if ny < 0 or ny >= h or nx < 0 or nx >= w:
                    continue
                if visited[ny, nx] or not mask[ny, nx]:
                    continue
                visited[ny, nx] = True
                q.append((ny, nx))

        area = len(pixels)
        if area < min_area:
            continue

        bw = max_x - min_x + 1
        bh = max_y - min_y + 1
        cx = (min_x + max_x) / 2.0
        cy = (min_y + max_y) / 2.0
        comps.append(
            {
                "pixels": pixels,
                "area": area,
                "bbox": (min_x, min_y, max_x + 1, max_y + 1),
                "w": bw,
                "h": bh,
                "cx": cx,
                "cy": cy,
                "touch_top": min_y == 0,
                "touch_left": min_x == 0,
                "touch_right": max_x == (w - 1),
            }
        )
    return comps


def pick_primary_component(comps: list[dict], cell_w: int, cell_h: int) -> dict | None:
    if not comps:
        return None

    ranked: list[tuple[float, dict]] = []
    for c in comps:
        score = float(c["area"])
        # Thin artifacts near cell boundaries are usually bleed from neighboring cells.
        if c["h"] <= 8 or c["w"] <= 8:
            score *= 0.2
        if c["touch_top"]:
            score *= 0.45
        if c["touch_left"] or c["touch_right"]:
            score *= 0.85

        dx = abs((c["cx"] - (cell_w * 0.5)) / max(1.0, cell_w))
        dy = abs((c["cy"] - (cell_h * 0.68)) / max(1.0, cell_h))
        score *= max(0.2, 1.0 - dx * 0.75 - dy * 0.45)
        ranked.append((score, c))

    ranked.sort(key=lambda t: t[0], reverse=True)
    return ranked[0][1]


def cut_white_bg_sprite_cell(cell: Image.Image) -> tuple[Image.Image | None, dict | None]:
    rgb = np.asarray(cell.convert("RGB"), dtype=np.uint8)
    h, w, _ = rgb.shape
    bw = max(8, min(h, w) // 10)
    border_mask = np.zeros((h, w), dtype=bool)
    border_mask[:bw, :] = True
    border_mask[-bw:, :] = True
    border_mask[:, :bw] = True
    border_mask[:, -bw:] = True

    border = rgb[border_mask].astype(np.float32)

    # Prefer bright neutral tones for white/light paper backgrounds.
    border_luma = border.mean(axis=1)
    border_spread = border.max(axis=1) - border.min(axis=1)
    bright_neutral = border[(border_luma >= np.percentile(border_luma, 72)) & (border_spread <= 24)]
    if len(bright_neutral) >= 80:
        bg_rgb = np.median(bright_neutral, axis=0)
    else:
        # Fallback: estimate from all neutral pixels in cell, biased toward brighter tones.
        flat = rgb.reshape(-1, 3).astype(np.float32)
        flat_luma = flat.mean(axis=1)
        flat_spread = flat.max(axis=1) - flat.min(axis=1)
        neutral = flat[(flat_luma >= np.percentile(flat_luma, 70)) & (flat_spread <= 26)]
        bg_rgb = np.median(neutral, axis=0) if len(neutral) >= 200 else np.median(border, axis=0)

    dist = np.sqrt(((rgb.astype(np.float32) - bg_rgb[None, None, :]) ** 2).sum(axis=2))
    border_dist = dist[border_mask]
    threshold = float(np.percentile(border_dist, 92) + 8.0)
    threshold = max(10.0, min(46.0, threshold))

    bg_candidate = dist <= threshold
    bg_connected = flood_background(bg_candidate)
    fg_mask = ~bg_connected
    fg_mask = remove_small_components(fg_mask, min_area=18)

    if int(fg_mask.sum()) < 120:
        return None, None

    comps = collect_components(fg_mask, min_area=22)
    primary = pick_primary_component(comps, w, h)
    if primary is None:
        return None, None

    selected = np.zeros((h, w), dtype=bool)
    for y, x in primary["pixels"]:
        selected[y, x] = True

    # Slightly restore edge pixels for anti-aliased outlines around the selected component only.
    edge_expand = np.asarray(Image.fromarray((selected * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0
    soft_alpha = np.clip((dist - (threshold - 5.0)) * 20.0, 0, 255).astype(np.uint8)
    alpha = np.where(edge_expand, np.maximum(soft_alpha, 170), 0).astype(np.uint8)

    ys, xs = np.where(alpha > 0)
    if len(xs) == 0:
        return None, None

    pad = 4
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(w, int(xs.max()) + 1 + pad)
    y1 = min(h, int(ys.max()) + 1 + pad)

    rgba = np.dstack([rgb, alpha])
    frame = Image.fromarray(rgba[y0:y1, x0:x1])
    meta = {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}
    return frame, meta


def make_grid_preview(
    source: Image.Image, boxes: list[tuple[int, int, int, int]], kept: set[int], out_path: Path
) -> None:
    im = source.convert("RGBA").copy()
    draw = ImageDraw.Draw(im)
    font = ImageFont.load_default()
    for i, (x0, y0, x1, y1) in enumerate(boxes):
        color = (70, 255, 90, 220) if i in kept else (255, 70, 70, 170)
        width = 4 if i in kept else 2
        draw.rectangle((x0, y0, x1, y1), outline=color, width=width)
        if i in kept:
            draw.text((x0 + 6, y0 + 6), str(i), fill=(255, 240, 80, 255), font=font)
    im.thumbnail((1024, 1024))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path)


def make_contact_sheet(frames: list[Image.Image], out_path: Path) -> None:
    if not frames:
        return
    cols = min(8, max(1, math.ceil(math.sqrt(len(frames)))))
    rows = math.ceil(len(frames) / cols)
    max_w = max(f.width for f in frames)
    max_h = max(f.height for f in frames)
    pad = 16
    w = cols * (max_w + pad)
    h = rows * (max_h + 28)

    out = Image.new("RGBA", (w, h), (22, 24, 26, 255))
    draw = ImageDraw.Draw(out)
    font = ImageFont.load_default()
    for i, frame in enumerate(frames):
        r = i // cols
        c = i % cols
        x = c * (max_w + pad)
        y = r * (max_h + 28)
        draw.rectangle((x, y, x + max_w + pad - 2, y + max_h + 26), outline=(66, 69, 72, 255), width=1)
        px = x + (max_w + pad - frame.width) // 2
        py = y + 18 + (max_h - frame.height) // 2
        out.alpha_composite(frame, (px, py))
        draw.text((x + 4, y + 3), f"{i:02d}", fill=(255, 236, 100, 255), font=font)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path)


def split_row_groups(entries: list[dict]) -> list[tuple[str, list[dict]]]:
    by_row: dict[int, list[dict]] = {}
    for e in entries:
        by_row.setdefault(int(e["grid_row"]), []).append(e)

    groups: list[tuple[str, list[dict]]] = []
    for row in sorted(by_row.keys()):
        row_entries = sorted(by_row[row], key=lambda e: (int(e["grid_col"]), int(e["grid_index"])))
        groups.append((f"row_{row:02d}", row_entries))
    return groups


def group_row_index(group_name: str) -> int:
    m = re.search(r"row_(\d+)", group_name)
    return int(m.group(1)) if m else -1


def resolve_group_role(source_name: str, group_name: str) -> str:
    if group_name == "all" and source_name in SPRITE_SINGLE_GROUP_ROLE_OVERRIDES:
        return SPRITE_SINGLE_GROUP_ROLE_OVERRIDES[source_name]
    row = group_row_index(group_name)
    roles = SPRITE_ROW_ROLE_OVERRIDES.get(source_name, [])
    if 0 <= row < len(roles):
        return roles[row]
    return group_name


def alpha_union_bbox(images: list[Image.Image]) -> tuple[int, int, int, int] | None:
    if not images:
        return None
    base_w, base_h = images[0].size
    union = np.zeros((base_h, base_w), dtype=bool)
    for im in images:
        a = np.asarray(im.convert("RGBA"))[:, :, 3] > 0
        union |= a
    ys, xs = np.where(union)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def build_aligned_group_frames(
    group_entries: list[dict], cell_w: int, cell_h: int
) -> list[tuple[dict, Image.Image]]:
    staged: list[tuple[dict, Image.Image]] = []
    for e in sorted(group_entries, key=lambda x: int(x["grid_index"])):
        frame_path = OUT_DIR / str(e["frame"])
        frame = Image.open(frame_path).convert("RGBA")
        local = e["local_rect"]
        cell = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
        cell.alpha_composite(frame, (int(local["x"]), int(local["y"])))
        staged.append((e, cell))

    bbox = alpha_union_bbox([im for _, im in staged])
    if bbox is None:
        return []
    x0, y0, x1, y1 = bbox
    pad = 2
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(cell_w, x1 + pad)
    y1 = min(cell_h, y1 + pad)
    return [(e, im.crop((x0, y0, x1, y1))) for e, im in staged]


def write_sprite_groups(
    source_name: str, sheet_key: str, groups: list[tuple[str, list[dict]]], cell_w: int, cell_h: int
) -> list[dict]:
    row_tag_map = SPRITE_GROUP_TAG_OVERRIDES.get(source_name, {})
    group_infos: list[dict] = []
    for group_name, group_entries in groups:
        aligned = build_aligned_group_frames(group_entries, cell_w, cell_h)
        if not aligned:
            continue

        row_index = int(group_entries[0]["grid_row"]) if group_entries else -1
        tag = row_tag_map.get(row_index, SPRITE_GROUP_DEFAULT_TAG_OVERRIDES.get(source_name, "character"))
        role = resolve_group_role(source_name, group_name)

        group_dir = OUT_DIR / "sprites" / sheet_key / "groups" / tag / role
        group_dir.mkdir(parents=True, exist_ok=True)
        preview_frames: list[Image.Image] = []
        written = []

        for i, (entry, frame) in enumerate(aligned):
            out_name = resolve_frame_basename(source_name, int(entry["grid_index"]), i)
            out_path = group_dir / out_name
            frame.save(out_path)
            preview_frames.append(frame)
            written.append(
                {
                    "frame": str(out_path.relative_to(OUT_DIR)).replace("\\", "/"),
                    "grid_index": int(entry["grid_index"]),
                    "grid_col": int(entry["grid_col"]),
                    "grid_row": int(entry["grid_row"]),
                    "pivot": {"x": frame.width // 2, "y": frame.height - 1},
                }
            )

        make_contact_sheet(preview_frames, PREVIEW_DIR / f"{sheet_key}_{tag}_{role}_contact.png")
        group_infos.append(
            {
                "name": group_name,
                "tag": tag,
                "role": role,
                "frame_count": len(written),
                "frames": written,
            }
        )

    return group_infos


def extract_sprite_sheet(source_path: Path, manifest: dict) -> None:
    image = Image.open(source_path).convert("RGBA")
    specs = sprite_cell_specs(source_path.name, image)
    boxes = [s["box"] for s in specs]
    sheet_key = slugify(source_path.stem)
    out_dir = OUT_DIR / "sprites" / sheet_key
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    rows, row_cols = sprite_layout_for(source_path.name)
    cell_w = max(1, max((b[2] - b[0] for b in boxes), default=image.width))
    cell_h = max(1, max((b[3] - b[1] for b in boxes), default=max(1, int(round(image.height / max(1, rows))))))

    entries = []
    preview_frames: list[Image.Image] = []
    kept: set[int] = set()
    for spec in specs:
        i = int(spec["grid_index"])
        x0, y0, x1, y1 = spec["box"]
        cell = image.crop((x0, y0, x1, y1))
        frame, local = cut_white_bg_sprite_cell(cell)
        if frame is None or local is None:
            continue
        filename = f"{i:02d}.png"
        frame_path = raw_dir / filename
        frame.save(frame_path)
        preview_frames.append(frame)
        kept.add(i)
        entries.append(
            {
                "frame": str(frame_path.relative_to(OUT_DIR)).replace("\\", "/"),
                "grid_index": i,
                "grid_col": int(spec["grid_col"]),
                "grid_row": int(spec["grid_row"]),
                "row_cols": int(spec["row_cols"]),
                "local_rect": {"x": local["x"], "y": local["y"], "w": local["w"], "h": local["h"]},
                "source_rect": {"x": x0 + local["x"], "y": y0 + local["y"], "w": local["w"], "h": local["h"]},
                "pivot": {"x": local["w"] // 2, "y": local["h"] - 1},
            }
        )

    make_grid_preview(image, boxes, kept, PREVIEW_DIR / f"{sheet_key}_grid.png")
    make_contact_sheet(preview_frames, PREVIEW_DIR / f"{sheet_key}_contact.png")
    groups = build_sprite_groups(source_path.name, entries)
    group_infos = write_sprite_groups(source_path.name, sheet_key, groups, cell_w, cell_h)
    manifest["sheets"].append(
        {
            "source": source_path.name,
            "kind": "sprite_sheet",
            "grid": {"rows": rows, "row_cols": row_cols},
            "frame_count": len(entries),
            "frames": entries,
            "groups": group_infos,
        }
    )


def extract_background_sheet(source_path: Path, manifest: dict) -> None:
    image = Image.open(source_path).convert("RGBA")
    sheet_key = slugify(source_path.stem)
    out_dir = OUT_DIR / "backgrounds" / sheet_key
    out_dir.mkdir(parents=True, exist_ok=True)

    full_path = out_dir / "full.png"
    image.save(full_path)

    boxes = grid_boxes(image.width, image.height, BG_COLS, BG_ROWS)
    tile_entries = []
    tiles: list[Image.Image] = []
    for i, (x0, y0, x1, y1) in enumerate(boxes):
        tile = image.crop((x0, y0, x1, y1))
        tile_name = f"tile_{i:02d}.png"
        tile_path = out_dir / tile_name
        tile.save(tile_path)
        tiles.append(tile)
        tile_entries.append(
            {
                "tile": str(tile_path.relative_to(OUT_DIR)).replace("\\", "/"),
                "grid_index": i,
                "grid_col": i % BG_COLS,
                "grid_row": i // BG_COLS,
                "rect": {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0},
            }
        )

    make_grid_preview(image, boxes, set(range(len(boxes))), PREVIEW_DIR / f"{sheet_key}_grid.png")
    make_contact_sheet(tiles, PREVIEW_DIR / f"{sheet_key}_contact.png")
    manifest["sheets"].append(
        {
            "source": source_path.name,
            "kind": "background_sheet",
            "alias": SHEET_ENTITY_ALIASES.get(source_path.name, slugify(source_path.stem)),
            "full": str(full_path.relative_to(OUT_DIR)).replace("\\", "/"),
            "grid": {"cols": BG_COLS, "rows": BG_ROWS},
            "tile_count": len(tile_entries),
            "tiles": tile_entries,
        }
    )


def clear_output() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for path in OUT_DIR.rglob("*"):
        if path.is_file():
            path.unlink()


def build_game_ready(manifest: dict) -> dict:
    game_ready_root = OUT_DIR / "game_ready"
    index: dict[str, object] = {"sprites": [], "backgrounds": []}

    for sheet in manifest.get("sheets", []):
        source = str(sheet.get("source", ""))
        alias = SHEET_ENTITY_ALIASES.get(source, slugify(Path(source).stem))
        kind = sheet.get("kind")

        if kind == "sprite_sheet":
            for group in sheet.get("groups", []):
                tag = str(group.get("tag", "character"))
                role = str(group.get("role", group.get("name", "row")))
                base_dir = game_ready_root / "sprites" / tag / alias / role
                base_dir.mkdir(parents=True, exist_ok=True)

                copied = []
                for i, frame in enumerate(group.get("frames", [])):
                    src = OUT_DIR / str(frame["frame"])
                    src_name = Path(str(frame["frame"])).name
                    dst_name = src_name if src_name else f"{i:02d}.png"
                    dst = base_dir / dst_name
                    shutil.copy2(src, dst)
                    copied.append(str(dst.relative_to(OUT_DIR)).replace("\\", "/"))

                index["sprites"].append(
                    {
                        "source": source,
                        "alias": alias,
                        "tag": tag,
                        "role": role,
                        "frame_count": len(copied),
                        "frames": copied,
                    }
                )

        elif kind == "background_sheet":
            bg_dir = game_ready_root / "backgrounds" / alias
            bg_dir.mkdir(parents=True, exist_ok=True)

            full_src = OUT_DIR / str(sheet.get("full"))
            full_dst = bg_dir / "full.png"
            shutil.copy2(full_src, full_dst)

            copied_tiles = []
            for tile in sheet.get("tiles", []):
                src = OUT_DIR / str(tile["tile"])
                dst = bg_dir / Path(str(tile["tile"])).name
                shutil.copy2(src, dst)
                copied_tiles.append(str(dst.relative_to(OUT_DIR)).replace("\\", "/"))

            index["backgrounds"].append(
                {
                    "source": source,
                    "alias": alias,
                    "full": str(full_dst.relative_to(OUT_DIR)).replace("\\", "/"),
                    "tile_count": len(copied_tiles),
                    "tiles": copied_tiles,
                }
            )

    return index


def main() -> None:
    pngs = sorted([p for p in ASSET_DIR.glob("*.png") if p.is_file()])
    if not pngs:
        raise SystemExit("No png files found in asset/")

    clear_output()
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, object] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tool": "scripts/extract_assets.py",
        "sheets": [],
    }

    for png in pngs:
        image = Image.open(png)
        kind = image_kind(image)
        if kind == "sprite_sheet":
            extract_sprite_sheet(png, manifest)
        else:
            extract_background_sheet(png, manifest)

    manifest["game_ready"] = build_game_ready(manifest)

    manifest_path = OUT_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Generated: {manifest_path}")


if __name__ == "__main__":
    main()
