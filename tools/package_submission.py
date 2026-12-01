"""Build a submission ZIP from the game modules and their runtime assets."""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
ASSETS = GAME / "assets"
CREDITS = {
    "sources/courier-imagegen-prompts.json":
        "art/player/style-studies/eight-direction-consistency/generation-prompts.json",
    "sources/zombie-imagegen-prompt.md": "art/zombie/studies/imagegen-prompt.md",
    "sources/cutscene-imagegen-prompts.txt": "art/cutscenes/imagegen-prompts.txt",
}


def metadata_assets(relative_path):
    path = ASSETS / relative_path
    return path, json.loads(path.read_text(encoding="utf-8"))


def add_sprite(files, directory, source, *, empty=False, unarmed=False, crowbar=False):
    image = directory / source["image"]
    files.add(image)
    if empty:
        files.add(image.with_stem(image.stem + "-empty"))
    for weapon, enabled in (("unarmed", unarmed), ("crowbar", crowbar)):
        if enabled:
            files.add(image.with_stem(f"{image.stem}-{weapon}"))
            if empty:
                files.add(image.with_stem(f"{image.stem}-{weapon}-empty"))


def runtime_files():
    files = set(GAME.glob("*.py"))
    files.update((ROOT / "PRD.md", ROOT / "run_game.cmd", GAME / "requirements.txt", ASSETS / "props/alley-trash-can.png"))
    files.update(ASSETS / "ui" / name for name in ("NotoSansKR-Regular.ttf", "OFL-NotoSansKR.txt", "town-map-icons.png"))
    files.update(ASSETS / "contract_previews" / name
                 for name in ("01-repair-yard.png", "02-warehouse.png", "03-shelter.png", "04-bridge.png"))
    files.update(ASSETS / "vehicles" / name for name in ("delivery-truck.png", "courier-pickup.png"))
    files.update(ASSETS / "cutscenes" / name for name in ("waybill.png", "alley.png", "delivered.png"))
    files.update(ASSETS / "neighborhood" / name
                 for name in ("ground.png", "repair-yard-ground.png", "warehouse-ground.png",
                              "shelter-ground.png", "shelter-shelf.png", "shop-ground.png", "shop-roads.json",
                              "west-house.png", "east-house.png", "fence.png", "iron-gate.png",
                              "shop.png", "bus-stop.png", "streetlamp.png", "workshop.png",
                              "repair-reception.png", "repair-reception-side.png",
                              "shipping-office.png", "shipping-office-side.png",
                              "shelter-checkpoint.png", "shelter-checkpoint-side.png",
                              "west-house-side.png", "east-house-side.png", "roads.json",
                              "parked-car.png", "abandoned-car.png", "dumpster.png", "mailbox.png", "planter.png",
                              "bicycle.png", "trash-bags.png", "metal-bin.png", "recycling-bin.png", "empty-bottle.png"))
    files.update(ASSETS / "audio" / name for name in ("last-delivery.mp3", "night-delivery-loop.ogg",
                                                     "night-threat-layer.ogg", "night-chase-layer.ogg",
                                                     "zombie_step.wav", "zombie_step_heavy.wav", "zombie_groan.wav",
                                                     "zombie_groan_heavy.wav", "bat_swing.wav",
                                                     "bat_hit.wav", "bat_hit_heavy.wav", "bat_break.wav",
                                                     "fist_hit.wav", "cabinet_open.wav",
                                                     "zombie_hit.wav", "zombie_hit_heavy.wav", "bottle_throw.wav",
                                                     "bottle_break.wav", "gate_open.wav", "shutter_close.wav", "bridge_motor.wav",
                                                     "bus_broadcast.wav", "vehicle_hit.wav",
                                                     "truck_arrive.wav", "truck_stop.wav", "truck_cab.wav",
                                                     "truck_cargo.wav", "truck_depart.wav",
                                                     "vehicle_alarm.wav", "player_walk.wav", "player_run.wav",
                                                     "player_step_metal.wav", "player_step_dirt.wav",
                                                     "player_sneak.wav", "player_hit.wav", "cutscene-delivered.wav",
                                                     "parcel_pickup.wav", "parcel_drop.wav", "bottle_pickup.wav",
                                                     "map_rustle.wav", "warehouse_generator.wav"))

    player_path, player = metadata_assets("player/r1b-courier-atlas-20261104.json")
    files.add(player_path)
    for facing, frames in player["frames"].items():
        for key in {frame["source"] for frame in frames}:
            add_sprite(files, player_path.parent, player["sources"][key],
                       empty=facing not in ("back", "back_right"), unarmed=True, crowbar=True)

    for facing, filename in player.get("sprint", {}).get("images", {}).items():
        add_sprite(files, player_path.parent, {"image": filename},
                   empty=facing not in ("back", "back_right"), unarmed=True, crowbar=True)

    combat_path, combat = metadata_assets("combat/r2a-combat-20261106.json")
    files.add(combat_path)
    for name, source in combat.items():
        if name.startswith("attack"):
            add_sprite(files, combat_path.parent, source, empty=source["facing"] not in ("back", "back_right"),
                       unarmed=name.startswith("attack_stationary_"), crowbar=True)

    for name in ("r2z-zombie-20261106.json", "r2za-zombie-attack-20261106.json"):
        path, source = metadata_assets(f"zombie/{name}")
        files.add(path)
        add_sprite(files, path.parent, source)
    files.update(ASSETS / "zombie" / f"{appearance}-{atlas}.png"
                 for appearance in ("maintenance", "resident") for atlas in ("base", "attack"))
    files.update(ASSETS / "zombie" / f"{appearance}-silhouette.json"
                 for appearance in ("maintenance", "resident"))
    for atlas in ("base", "attack"):
        path, source = metadata_assets(f"zombie/heavy-{atlas}.json")
        files.add(path)
        add_sprite(files, path.parent, source)
    return files


def main():
    files = runtime_files()
    guide = ROOT / "SUBMISSION.md"
    for path in sorted(files | {guide} | {ROOT / source for source in CREDITS.values()}):
        if not path.is_file():
            raise FileNotFoundError(path)

    destination = ROOT / "output/submit/Dead_Route.zip"
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".tmp")
    with ZipFile(temporary, "w", ZIP_DEFLATED) as archive:
        archive.write(guide, "Dead_Route/README.md")
        for target, source in CREDITS.items():
            archive.write(ROOT / source, f"Dead_Route/{target}")
        for path in sorted(files):
            archive.write(path, f"Dead_Route/{path.relative_to(ROOT).as_posix()}")
    with ZipFile(temporary) as archive:
        corrupt = archive.testzip()
        if corrupt is not None:
            raise ValueError(f"Corrupt ZIP entry: {corrupt}")
    temporary.replace(destination)
    print(f"{destination} ({len(files) + 1 + len(CREDITS)} files)")


if __name__ == "__main__":
    main()
