"""Shelter delivery and truck return in the eastern shop district."""

if __package__:
    from .delivery import (DeliveryContract, DeliveryStop, SHOP_TOWN_ROADS, SHOP_TOWN_SIZE,
                          SHOP_TOWN_WALLS, truck_cargo_position)
    from .delivery_layouts import DeliveryLayout, InteriorRoom, NeighborhoodWall
else:
    from delivery import (DeliveryContract, DeliveryStop, SHOP_TOWN_ROADS, SHOP_TOWN_SIZE,
                         SHOP_TOWN_WALLS, truck_cargo_position)
    from delivery_layouts import DeliveryLayout, InteriorRoom, NeighborhoodWall


WARNING_START = (3680, 1720)
TIMED_SHUTTER = NeighborhoodWall(3770, 1802, 16, 96, "parking-shutter", height=66)
PRY_GATE = NeighborhoodWall(3770, 1906, 16, 80, "iron-gate", height=54)
PRY_POSITION = (3745, 1945)
RETURN_SERVICE_GATE = NeighborhoodWall(3770, 1290, 16, 80, "iron-gate", height=54)
RETURN_SERVICE_POSITION = (3778, 1330)
RETURN_POWER_POSITION = (2978, 1580)
RETURN_CLOSE_POSITION = (3744, 1330)
SHELTER_LISTEN_POINT = (4245, 1791)
HEAVY_PATROL = ((4470, 1858), (4160, 1858))
WAREHOUSE_GENERATOR_POSITION = (3970, 2052)
WAREHOUSE_FORK_SIGNAL = (3903, 2062)
WAREHOUSE_FOREGROUND_WORKSHOP = (3825, 1930)
WAREHOUSE_WATCH_POSITION = (4065, 2010)
WAREHOUSE_BUS_STOP = (3905, 2115)
# The bus stop separates the loading plates from the dirt path behind it.
WAREHOUSE_METAL_PATH = ((3885, 2075), (4150, 2075))
WAREHOUSE_DIRT_PATH = (WAREHOUSE_METAL_PATH[0], (3885, 2192), (4094, 2192),
                       (4094, 2103), (4150, 2103), WAREHOUSE_METAL_PATH[-1])
WAREHOUSE_SURFACES = (
    ("metal", (3870, 2058, 4109, 2092)),
    ("dirt", (3870, 2092, 3901, 2209)),
    ("dirt", (3901, 2177, 4078, 2209)),
    ("dirt", (4078, 2092, 4109, 2209)),
)
# Warehouse rounds before the motor, exposed main-road rounds afterward.
FORK_PATROLS = (
    (((3860, 2075), (3930, 2075)), ((3840, 1853), (3920, 1860))),
    (((4100, 2085), (4130, 2095)), ((4050, 1855), (4110, 1855))),
)
RETURN_PATROLS = (((3850, 1370), (3920, 1440)), ((4060, 1595), (4155, 1650)))
RETURN_CROSSING_ZOMBIE_POSITION = (3630, 1995)
RETURN_CROSSING_PATROL = ((3330, 1440), (3330, 1250))

_TRUCK = (2290, 917)
_PICKUP = truck_cargo_position(_TRUCK)
_RETURN_POINT = (2290, 951)
_SHELTER = InteriorRoom(4250, 1880, 150, 146, 88, 68)
_DELIVERY = DeliveryStop("대피소 보급실", (4325, 1970))
_AREA = (1730, 810, 4540, 2470)
_FORK = (3725, 1850)
_APPROACH = (_PICKUP, (2600, 951), (2600, 1330), (2900, 1330),
             (2900, 1720), (3725, 1720), _FORK)
_SHELTER_ROUTE = ((4150, 1850), (4325, 1850), _DELIVERY.position)
MAIN_ROUTE = (*_APPROACH, *_SHELTER_ROUTE)
DETOUR_ROUTE = (*_APPROACH, (3725, 2075), *WAREHOUSE_METAL_PATH, *_SHELTER_ROUTE)
PRY_ROUTE = (*_APPROACH, (3690, 1918), PRY_POSITION, (3805, 1945), (3805, 1850), *_SHELTER_ROUTE)
RETURN_CONNECTOR = ((4185, 1760), (3830, 1330), (3750, 1330))
RETURN_ROUTE = (_DELIVERY.position, (4325, 1850), (4185, 1850), *RETURN_CONNECTOR,
                (2600, 1330), (2600, 951), _RETURN_POINT)

_west, _south, _east, _north = _AREA
_BOUNDARY = (
    NeighborhoodWall(_west, _south, _east - _west, 16, "fence", height=54, tiled_fence=True),
    NeighborhoodWall(_west, _north - 16, _east - _west, 16, "fence", height=54, tiled_fence=True),
    NeighborhoodWall(_west, _south + 16, 16, _north - _south - 32, "fence", height=54, tiled_fence=True),
    NeighborhoodWall(_east - 16, _south + 16, 16, _north - _south - 32, "fence", height=54, tiled_fence=True),
)
_DIVIDER = tuple(NeighborhoodWall(3770, low, 16, high - low, "fence", height=54)
                 for low, high in ((_south + 16, RETURN_SERVICE_GATE.y),
                                   (RETURN_SERVICE_GATE.y + RETURN_SERVICE_GATE.depth, TIMED_SHUTTER.y),
                                   (1898, PRY_GATE.y),
                                   (1986, 2035), (2115, _north - 16)))

_EXISTING_WALLS = tuple(
    wall for wall in SHOP_TOWN_WALLS
    if wall.x + wall.width > _west and wall.x < _east and wall.y + wall.depth > _south and wall.y < _north
    and (wall.x, wall.y) != (_SHELTER.x, _SHELTER.y)
)
_WALLS = (
    *_EXISTING_WALLS,
    *_BOUNDARY,
    *_DIVIDER,
    NeighborhoodWall(2054, 903, 112, 44, "abandoned-car", height=36),
    NeighborhoodWall(3665, 1990, 40, 48, "dumpster", height=38),
    NeighborhoodWall(4090, 2036, 32, 20, "dumpster", height=34),
    NeighborhoodWall(4218, 1808, 124, 23, "parked-car", height=36),
    *_SHELTER.perimeter(),
    NeighborhoodWall(4279, 1968, 24, 37, "interior-shelf", height=38),
)

ONE_WAY_CONTRACT = DeliveryContract(
    "막힌 도로", "대피소 보급실에 택배를 전달하고 출발 트럭으로 복귀", "보통",
    _DELIVERY.position, ((2660, 1050), (2840, 1520), (3220, 1780), RETURN_CROSSING_ZOMBIE_POSITION,
                         WAREHOUSE_WATCH_POSITION),
    (_DELIVERY,), player_start=(2315, 951), pickup=_PICKUP, return_point=_RETURN_POINT, truck_position=_TRUCK, number=1,
    weapon_pickup=(3690, 1918),
    layout=DeliveryLayout(
        "neighborhood/shop-ground.png", SHOP_TOWN_ROADS, _WALLS,
        road_labels=((2410, 920, "막힌 도로"), (3580, 1720, "큰길"),
                     (3640, 2075, "창고 우회로"), (*WAREHOUSE_GENERATOR_POSITION, "창고 발전기"),
                     (3950, 2085, "철판길"), (3985, 2200, "흙길"),
                     (4315, 1940, "대피소"),
                     (*SHELTER_LISTEN_POINT, "주차 차량")),
        detour_routes=(DETOUR_ROUTE[len(_APPROACH) - 1:], WAREHOUSE_DIRT_PATH),
        streetlights=((2345, 978), (2610, 1308), (2910, 1710), (3396, 1748),
                      (3688, 1735), (3788, 1850), (3955, 1821), (4160, 1855), (4396, 1870)),
        bottle_pickups=((2350, 955), (3380, 1715), (3685, 1868), (4230, 1780)),
        world_size=SHOP_TOWN_SIZE, map_area=_AREA, interior=_SHELTER,
    ),
)
