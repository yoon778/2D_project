"""R1-B facing/stride atlas anchored to the ground contact point."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pico2d.pico2d as p
from locomotion import Locomotion, STRIDE_DISTANCE, select_facing


METADATA_PATH = Path(__file__).resolve().parent / "assets/player/r1b-courier-atlas-20261104.json"
PARCEL_OCCLUDED_FACINGS = {"back", "back_right"}


def load_atlas(path, canvas_size):
    if not path.is_file():
        raise FileNotFoundError(f"R1-B sprite source not found: {path}")
    image = p.load_image(str(path))
    if [image.w, image.h] != canvas_size:
        raise ValueError(f"R1-B source canvas differs from metadata: {path}")
    if p.SDL_SetTextureScaleMode(image.texture, p.SDL_ScaleModeNearest) != 0:
        raise RuntimeError(f"R1-B nearest sampling failed: {p.SDL_GetError()!r}")
    return image


def load_empty_atlas(path, canvas_size):
    return load_atlas(path.with_stem(path.stem + "-empty"), canvas_size)


def load_weapon_atlas(path, canvas_size, weapon, *, empty=False):
    suffix = f"-{weapon}-empty" if empty else f"-{weapon}"
    return load_atlas(path.with_stem(path.stem + suffix), canvas_size)


def sprite_rect(foot_x, foot_y, clip, pivot, display_height):
    """Return destination left/bottom/width/height in pico2d screen px."""
    left, top, width, height = clip
    scale = display_height / height
    return (foot_x - (pivot[0] - left) * scale,
            foot_y - (height - (pivot[1] - top)) * scale,
            width * scale, height * scale)


class PlayerVisual:
    display_scale = 1.0
    sprinting = False

    def __init__(self):
        self.images = {}
        self.empty_images = {}
        self.unarmed_images = {}
        self.crowbar_images = {}
        self.locomotion = Locomotion()
        self.metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
        sources = {"atlas": self.metadata, **self.metadata.get("sources", {})}
        active_sources = dict.fromkeys(
            frame.get("source", "atlas")
            for frames in self.metadata["frames"].values()
            for frame in frames
        )
        try:
            for source_id in active_sources:
                source = sources[source_id]
                path = METADATA_PATH.parent / source["image"]
                self.images[source_id] = load_atlas(path, source["canvas_size"])
        except Exception:
            self.close()
            raise

    def update(self, aim_angle, dx, dy, *, sprinting=False):
        use_sprint = False
        if sprinting and (dx or dy):
            previous = self.locomotion.facing if self.locomotion._initialized else None
            facing = select_facing(aim_angle, previous)
            # Use a directional sprint only when the actor moves along that facing.
            use_sprint = (f"sprint_{facing}" in self.images
                          and select_facing(math.atan2(dy, dx)) == facing)
        stride = self.metadata["sprint"]["stride_distance"] if use_sprint else STRIDE_DISTANCE
        self.locomotion.update(aim_angle, dx, dy, reverse_backstep=True, stride_distance=stride)
        self.sprinting = use_sprint and self.locomotion.moving

    def load_delivery_sprites(self):
        sources = self.metadata["sources"]
        active = dict.fromkeys(frame["source"] for facing, frames in self.metadata["frames"].items()
                               if facing not in PARCEL_OCCLUDED_FACINGS for frame in frames)
        for key in active:
            source = sources[key]
            self.empty_images[key] = load_empty_atlas(METADATA_PATH.parent / source["image"], source["canvas_size"])
        sprint = self.metadata.get("sprint")
        if sprint is not None:
            for facing, filename in sprint["images"].items():
                key = f"sprint_{facing}"
                path = METADATA_PATH.parent / filename
                self.images[key] = load_atlas(path, sprint["canvas_size"])
                if facing not in PARCEL_OCCLUDED_FACINGS:
                    self.empty_images[key] = load_empty_atlas(path, sprint["canvas_size"])

    def load_unarmed_sprites(self):
        self._load_weapon_sprites("unarmed", self.unarmed_images)

    def load_crowbar_sprites(self):
        self._load_weapon_sprites("crowbar", self.crowbar_images)

    def _load_weapon_sprites(self, weapon, images):
        if images:
            return
        sources = self.metadata["sources"]
        sprint = self.metadata["sprint"]
        loaded = {}
        for facing, frames in self.metadata["frames"].items():
            walk_keys = dict.fromkeys(frame["source"] for frame in frames)
            active = {key: sources[key] for key in walk_keys}
            active[f"sprint_{facing}"] = {"image": sprint["images"][facing], "canvas_size": sprint["canvas_size"]}
            for key, source in active.items():
                path = METADATA_PATH.parent / source["image"]
                loaded[key, False] = load_weapon_atlas(path, source["canvas_size"], weapon)
                if facing not in PARCEL_OCCLUDED_FACINGS:
                    loaded[key, True] = load_weapon_atlas(path, source["canvas_size"], weapon, empty=True)
        images.update(loaded)

    @property
    def frame_index(self):
        frames = self.metadata["frames"][self.locomotion.facing]
        return self.locomotion.walk_frame_index(len(frames) - 1)

    def draw(self, foot_x, foot_y, *, empty_handed=False, fall_angle=0.0, pose=None, opacity=1.0,
             unarmed=False, crowbar=False):
        if opacity <= 0:
            return
        facing, index = pose if pose is not None else (self.locomotion.facing, self.frame_index)
        sprinting = self.sprinting and pose is None
        frames = self.metadata["frames"][facing]
        frame = frames[index]
        key = f"sprint_{facing}" if sprinting else frame.get("source", "atlas")
        if unarmed or crowbar:
            variants = self.unarmed_images if unarmed else self.crowbar_images
            image = variants.get((key, empty_handed), variants[key, False])
        else:
            images = self.empty_images if empty_handed and key in self.empty_images else self.images
            image = images[key]
        # The crowbar fits the full cell, but extends outside some bat bounds.
        full_cell = sprinting or (crowbar and not unarmed)
        clip = frame["cell_topleft"] if full_cell else frame["clip_topleft"]
        reference_height = frame.get("scale_reference_height", frames[0]["clip_topleft"][3])
        pixel_scale = self.metadata["display_height"] / reference_height * self.display_scale
        tip_columns = 0
        if "body_clip_width" in frame and not pixel_scale.is_integer() and not full_cell and (unarmed or not fall_angle):
            # Stretching a wider crop changes SDL's nearest-neighbour sampling on the face and legs.
            x, y, total_width, h = clip
            clip = (x, y, frame["body_clip_width"], h)
            if not unarmed:
                tip_columns = total_width - clip[2]
        shown_height = clip[3] * pixel_scale
        left, bottom, width, height = sprite_rect(
            foot_x, foot_y, clip, frame["foot_pivot_topleft"], shown_height)
        src_x, src_top, src_width, src_height = clip
        center_x, center_y = left + width / 2, bottom + height / 2
        source = (src_x, image.h - src_top - src_height, src_width, src_height)
        if opacity < 1:
            image.opacify(opacity)
        try:
            if fall_angle:
                # Keep the boot pivot fixed as the final sprite falls toward the ground.
                dx, dy = center_x - foot_x, center_y - foot_y
                cosine, sine = math.cos(fall_angle), math.sin(fall_angle)
                image.clip_composite_draw(*source, fall_angle, "",
                                          foot_x + cosine * dx - sine * dy,
                                          foot_y + sine * dx + cosine * dy, width, height)
            else:
                image.clip_draw(*source, center_x, center_y, width, height)
                if tip_columns:
                    # Start precisely after the integer destination rectangle used by pico2d.
                    drawn_width = int(width)
                    tip_width = int((src_width + tip_columns) * height / src_height) - drawn_width
                    if tip_width:
                        image.clip_draw_to_origin(src_x + src_width, source[1], tip_columns, src_height,
                                                  int(center_x - width / 2) + drawn_width, center_y - height / 2,
                                                  tip_width, height)
        finally:
            if opacity < 1:
                image.opacify(1)

    def close(self):
        # Image.__del__ alone owns the texture; never destroy it twice.
        self.images.clear()
        self.empty_images.clear()
        self.unarmed_images.clear()
        self.crowbar_images.clear()
