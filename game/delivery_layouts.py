"""Geometry and landmarks for the independent delivery districts."""
from collections import defaultdict
from dataclasses import dataclass

if __package__:
    from .core import Wall
else:
    from core import Wall


@dataclass
class NeighborhoodWall(Wall):
    texture: str
    height: int = 110
    oblique: bool = False
    tiled_fence: bool = False


@dataclass(frozen=True)
class InteriorRoom:
    x: int
    y: int
    width: int
    depth: int
    height: int
    door_width: int

    @property
    def door_bounds(self):
        left = self.x + (self.width - self.door_width) // 2
        return left, left + self.door_width

    def contains(self, point):
        x, y = point
        return self.x <= x < self.x + self.width and self.y <= y < self.y + self.depth

    def perimeter(self):
        thickness = 18
        east = self.x + self.width
        north = self.y + self.depth
        door_left, door_right = self.door_bounds
        return (
            NeighborhoodWall(self.x, self.y, thickness, self.depth, "interior-wall", self.height),
            NeighborhoodWall(east - thickness, self.y, thickness, self.depth, "interior-wall", self.height),
            NeighborhoodWall(self.x + thickness, north - thickness, self.width - 2 * thickness, thickness,
                             "interior-wall", self.height),
            NeighborhoodWall(self.x + thickness, self.y, door_left - self.x - thickness, thickness,
                             "interior-wall", self.height),
            NeighborhoodWall(door_right, self.y, east - thickness - door_right, thickness,
                             "interior-wall", self.height),
        )


@dataclass(frozen=True)
class DeliveryLayout:
    ground_file: str
    roads: dict
    walls: tuple[NeighborhoodWall, ...]
    road_labels: tuple[tuple[float, float, str], ...]
    detour_routes: tuple[tuple[tuple[float, float], ...], ...]
    streetlights: tuple[tuple[float, float], ...]
    bottle_pickups: tuple[tuple[float, float], ...]
    gate: NeighborhoodWall | None = None
    bus_switch: tuple[float, float] | None = None
    bus_speaker: tuple[float, float] | None = None
    world_size: tuple[int, int] = (2000, 1350)
    map_area: tuple[float, float, float, float] | None = None
    interior: InteriorRoom | None = None
    cabinet_position: tuple[float, float] | None = None
    cabinet_weapon_position: tuple[float, float] | None = None
    power_lights_switch: tuple[float, float] | None = None
    power_shutter_switch: tuple[float, float] | None = None
    power_lights: tuple[tuple[float, float], ...] = ()
    power_shutter: NeighborhoodWall | None = None

    @property
    def gate_position(self):
        gate = self.gate
        return (gate.x + gate.width / 2, gate.y + gate.depth / 2) if gate is not None else None


def _road(*points, width):
    return {"points": points, "width": width}


def perimeter_walls(world_size, *, tiled_fence=False):
    width, height = world_size
    edge = 14
    return (
        NeighborhoodWall(0, 0, width, edge, "fence", height=54, tiled_fence=tiled_fence),
        NeighborhoodWall(0, height - edge, width, edge, "fence", height=54, tiled_fence=tiled_fence),
        NeighborhoodWall(0, edge, edge, height - 2 * edge, "fence", height=54, tiled_fence=tiled_fence),
        NeighborhoodWall(width - edge, edge, edge, height - 2 * edge, "fence", height=54, tiled_fence=tiled_fence),
    )


def _corridor_fences(areas, world_size):
    """Merge exposed edges of connected road and yard rectangles into physical fences."""
    xs = sorted({x for left, _, right, _ in areas for x in (left, right)})
    ys = sorted({y for _, bottom, _, top in areas for y in (bottom, top)})
    occupied = {
        (i, j) for i, (west, east) in enumerate(zip(xs, xs[1:]))
        for j, (south, north) in enumerate(zip(ys, ys[1:]))
        if any(left <= west and east <= right and bottom <= south and north <= top
               for left, bottom, right, top in areas)
    }
    spans = defaultdict(list)
    width, height = world_size
    for i, j in occupied:
        if (i - 1, j) not in occupied and xs[i] > 0:
            spans["west", xs[i]].append((ys[j], ys[j + 1]))
        if (i + 1, j) not in occupied and xs[i + 1] < width:
            spans["east", xs[i + 1]].append((ys[j], ys[j + 1]))
        if (i, j - 1) not in occupied and ys[j] > 0:
            spans["south", ys[j]].append((xs[i], xs[i + 1]))
        if (i, j + 1) not in occupied and ys[j + 1] < height:
            spans["north", ys[j + 1]].append((xs[i], xs[i + 1]))

    thickness = 12
    for (side, edge), segments in sorted(spans.items()):
        merged = []
        for start, end in sorted(segments):
            if merged and merged[-1][1] == start:
                merged[-1] = (merged[-1][0], end)
            else:
                merged.append((start, end))
        for start, end in merged:
            if side in ("west", "east"):
                x = edge - thickness if side == "west" else edge
                yield NeighborhoodWall(x, start, thickness, end - start, "fence", height=38)
            else:
                y = edge - thickness if side == "south" else edge
                yield NeighborhoodWall(start, y, end - start, thickness, "fence", height=38)


REPAIR_DETOUR = ((980, 420), (300, 420), (300, 850), (980, 850))
REPAIR_YARD = DeliveryLayout(
    ground_file="neighborhood/repair-yard-ground.png",
    roads={
        "main": (
            _road((0, 110), (2800, 110), width=104),
            _road((980, 110), (980, 1500), (2090, 1500), (2090, 1380), width=88),
        ),
        "alleys": (
            _road((980, 750), (1370, 750), (1370, 845), (1505, 845), (1505, 1280),
                  (2090, 1280), (2090, 1380), (2135, 1380), width=62),
            _road((2090, 1280), (2090, 1170), (2560, 1170), (2560, 1500), (2090, 1500),
                  width=60),
        ),
        "main_detour": _road(*REPAIR_DETOUR, width=58),
    },
    walls=(
        NeighborhoodWall(130, 235, 180, 119, "workshop"),
        NeighborhoodWall(102, 674, 149, 172, "workshop", height=86),
        NeighborhoodWall(900, 440, 14, 181, "fence", height=38),
        NeighborhoodWall(425, 609, 510, 12, "fence", height=38),
        NeighborhoodWall(1025, 609, 1775, 12, "fence", height=38),
        NeighborhoodWall(555, 470, 242, 135, "workshop"),
        NeighborhoodWall(1115, 338, 230, 192, "workshop"),
        NeighborhoodWall(1018, 637, 145, 80, "workshop", height=72),
        NeighborhoodWall(1083, 775, 242, 140, "repair-reception", oblique=True),
        NeighborhoodWall(1410, 687, 180, 105, "workshop", height=92),
        NeighborhoodWall(1550, 960, 255, 166, "workshop"),
        NeighborhoodWall(515, 975, 268, 155, "workshop"),
        NeighborhoodWall(661, 669, 104, 43, "abandoned-car", height=36),
        NeighborhoodWall(1199, 552, 108, 42, "parked-car", height=36),
        NeighborhoodWall(1412, 1097, 61, 33, "dumpster", height=28),
        NeighborhoodWall(1468, 1060, 10, 182, "fence", height=38),
        NeighborhoodWall(1545, 1214, 319, 12, "fence", height=38),
        NeighborhoodWall(1110, 1348, 200, 110, "workshop", height=86),
        NeighborhoodWall(1595, 1320, 275, 132, "workshop", height=92),
        NeighborhoodWall(1920, 1350, 103, 40, "abandoned-car", height=36),
        NeighborhoodWall(2160, 1265, 355, 160, "workshop"),
        NeighborhoodWall(2170, 986, 210, 105, "workshop", height=84),
        NeighborhoodWall(2175, 1538, 239, 128, "workshop", height=92),
        NeighborhoodWall(2365, 1449, 64, 33, "dumpster", height=28),
        NeighborhoodWall(2605, 1235, 116, 103, "workshop", height=74),
    ),
    road_labels=((980, 356, "정비창 진입로"), (300, 655, "서쪽 우회로"), (1520, 1530, "북쪽 작업로"),
                 (1770, 1244, "정비동 연결로"), (2360, 1410, "부품 보관동")),
    detour_routes=(REPAIR_DETOUR,),
    streetlights=((960, 153), (941, 565), (335, 722), (1320, 732), (1485, 955), (1510, 1260),
                  (1910, 1280), (2090, 1420), (2280, 1160), (1840, 1510)),
    bottle_pickups=((924, 155), (353, 445), (1520, 1240)),
    gate=NeighborhoodWall(935, 609, 90, 12, "iron-gate", height=38),
    world_size=(2800, 1750),
    map_area=(180, 100, 2530, 1570),
)


WAREHOUSE_DETOUR = ((790, 398), (495, 398), (495, 850), (790, 850))
_WAREHOUSE_SIZE = (2420, 1850)
_WAREHOUSE_YARDS = (
    (0, 52, _WAREHOUSE_SIZE[0], 184),      # Truck access road.
    (892, 152, 1028, 465),
    (440, 341, 1028, 471), (440, 398, 549, 910),
    (390, 820, 549, 955),                # Covered west loading pocket.
    (440, 809, 1280, 907), (749, 394, 936, 875),
    (749, 722, 1226, 828), (1118, 579, 1315, 808),
    (1205, 808, 1684, 877), (1018, 864, 1170, 1055),
    (1168, 823, 1280, 1125), (1168, 1050, 1390, 1125),
    (1280, 1079, 1390, 1580),
    (1280, 1159, 1935, 1257), (1720, 1159, 1828, 1648),
    (1510, 1379, 1828, 1457),            # East unloading pocket.
    (1280, 1488, 1514, 1648), (1418, 1569, 1828, 1648),
)
WAREHOUSE = DeliveryLayout(
    ground_file="neighborhood/warehouse-ground.png",
    roads={
        "main": (
            _road((0, 110), (2420, 110), width=104),
            _road((960, 110), (960, 398), (790, 398), (790, 850), (1220, 850), width=92),
            _road((1220, 1080), (1320, 1080), (1320, 1530), (1480, 1530), width=78),
        ),
        "alleys": (
            _road((1220, 850), (1220, 1080), width=62),
            _road((790, 595), (790, 755), (1165, 755), (1165, 614), width=58),
            _road((1165, 755), (1165, 850), width=62),
            _road((1320, 1205), (1770, 1205), (1770, 1608), (1480, 1608), (1480, 1530), width=66),
            _road((1550, 1420), (1770, 1420), width=63),
        ),
        "main_detour": _road(*WAREHOUSE_DETOUR, width=62),
    },
    walls=(
        NeighborhoodWall(320, 235, 215, 130, "workshop"),
        NeighborhoodWall(222, 610, 151, 205, "workshop", height=84),
        NeighborhoodWall(570, 535, 140, 202, "workshop", height=92),
        NeighborhoodWall(945, 512, 150, 208, "workshop"),
        NeighborhoodWall(824, 788, 309, 14, "fence", height=38),
        NeighborhoodWall(1197, 788, 130, 14, "fence", height=38),
        NeighborhoodWall(1190, 395, 316, 125, "workshop"),
        NeighborhoodWall(1525, 595, 215, 142, "workshop"),
        NeighborhoodWall(700, 895, 298, 170, "shipping-office", oblique=True),
        NeighborhoodWall(1250, 880, 300, 170, "workshop"),
        NeighborhoodWall(1010, 1110, 258, 144, "workshop"),
        NeighborhoodWall(1176, 936, 18, 130, "fence", height=38),
        NeighborhoodWall(1060, 1300, 196, 173, "workshop", height=92),
        NeighborhoodWall(1414, 1260, 250, 106, "workshop", height=86),
        NeighborhoodWall(1515, 1468, 177, 107, "workshop"),
        NeighborhoodWall(1840, 1465, 245, 153, "workshop", height=92),
        NeighborhoodWall(1260, 1685, 232, 106, "workshop"),
        NeighborhoodWall(1532, 1140, 104, 38, "parked-car", height=36),
        NeighborhoodWall(1745, 1650, 60, 32, "dumpster", height=28),
        NeighborhoodWall(350, 744, 60, 32, "dumpster", height=28),
        NeighborhoodWall(1492, 157, 104, 38, "parked-car", height=36),
        NeighborhoodWall(1350, 771, 108, 40, "abandoned-car", height=36),
        *_corridor_fences(_WAREHOUSE_YARDS, _WAREHOUSE_SIZE),
    ),
    road_labels=((790, 548, "적재장 진입로"), (495, 653, "조용한 우회로"),
                 (1320, 1330, "북쪽 하역로"), (1815, 1290, "동쪽 연결로")),
    detour_routes=(WAREHOUSE_DETOUR,),
    streetlights=((960, 153), (755, 462), (825, 732), (1165, 740), (1190, 867),
                  (1348, 1126), (1300, 1420), (1472, 1558), (1800, 1515)),
    bottle_pickups=((924, 155), (497, 443), (1349, 1370)),
    bus_switch=(790, 478),
    bus_speaker=(1165, 614),
    world_size=_WAREHOUSE_SIZE,
    map_area=(225, 110, 2120, 1730),
    power_lights_switch=(1096, 755),
    power_shutter_switch=(1165, 755),
    power_lights=((840, 846), (1018, 837), (1232, 920), (1290, 1090)),
    power_shutter=NeighborhoodWall(1133, 788, 64, 14, "parking-shutter", height=66),
)


_SHELTER_ROOM = InteriorRoom(760, 1120, 480, 380, 88, 100)
_SHELTER_DETOUR = ((1000, 345), (605, 345), (605, 820), (735, 820), (735, 1050), (1000, 1050))
INTERIOR_DELIVERY = DeliveryLayout(
    ground_file="neighborhood/shelter-ground.png",
    world_size=(2700, 1900),
    map_area=(350, 90, 1750, 1540),
    roads={
        "main": (
            _road((0, 110), (2700, 110), width=104),
            _road((980, 110), (980, 185), (1000, 185), (1000, 1120), width=100),
        ),
        "alleys": (
            _road((1000, 460), (1650, 460), (1650, 1210), (1270, 1210), (1270, 1050), (1000, 1050), width=67),
            _road((1650, 460), (2020, 460), (2020, 1460), (1650, 1460), (1650, 1210), width=74),
            _road((2020, 920), (2500, 920), (2500, 1460), (2020, 1460), width=72),
        ),
        "main_detour": _road(*_SHELTER_DETOUR, width=64),
    },
    walls=(
        NeighborhoodWall(325, 275, 215, 166, "workshop", height=88),
        NeighborhoodWall(665, 390, 160, 75, "workshop", height=60),
        NeighborhoodWall(1315, 260, 250, 135, "workshop", height=88),
        NeighborhoodWall(1325, 550, 110, 166, "workshop", height=88),
        NeighborhoodWall(526, 492, 16, 205, "fence", height=38),
        NeighborhoodWall(520, 924, 158, 140, "workshop", height=92),
        NeighborhoodWall(1310, 1010, 285, 164, "workshop"),
        NeighborhoodWall(817, 796, 126, 181, "shelter-checkpoint", height=80, oblique=True),
        NeighborhoodWall(1080, 833, 205, 142, "workshop", height=84),
        NeighborhoodWall(1765, 620, 190, 192, "workshop", height=92),
        NeighborhoodWall(1730, 1010, 210, 175, "workshop"),
        NeighborhoodWall(2125, 575, 245, 155, "workshop", height=90),
        NeighborhoodWall(2160, 1110, 264, 170, "workshop", height=94),
        NeighborhoodWall(1715, 1510, 205, 145, "workshop", height=90),
        NeighborhoodWall(1070, 1585, 246, 160, "workshop"),
        NeighborhoodWall(1150, 317, 105, 40, "abandoned-car", height=36),
        NeighborhoodWall(710, 215, 100, 42, "parked-car", height=36),
        NeighborhoodWall(1264, 855, 60, 34, "dumpster", height=28),
        NeighborhoodWall(1828, 1354, 112, 40, "abandoned-car", height=36),
        NeighborhoodWall(2110, 968, 66, 34, "dumpster", height=28),
        *_SHELTER_ROOM.perimeter(),
        NeighborhoodWall(805, 1260, 90, 34, "interior-shelf", height=40),
        NeighborhoodWall(1110, 1350, 90, 34, "interior-shelf", height=40),
    ),
    road_labels=((1000, 610, "대피소 진입로"), (605, 650, "서쪽 우회로"),
                 (1000, 1070, "대피소 입구"), (2020, 1375, "동쪽 작업장")),
    detour_routes=(_SHELTER_DETOUR,),
    streetlights=((935, 160), (1036, 508), (650, 487), (1455, 478), (1028, 780),
                  (716, 1000), (1050, 1080), (1680, 1095), (2048, 905), (2478, 1432)),
    bottle_pickups=((922, 155), (652, 346), (1670, 1190)),
    interior=_SHELTER_ROOM,
    cabinet_position=(1138.0, 1334.0),
    cabinet_weapon_position=(1108.0, 1320.0),
)
