"""Builds sets/gardner.json: the Isabella Stewart Gardner Museum palace as it stood on March 18, 1990 (docs/18).

Traced from the museum's own visitor map (refs/Isabella-Stewart-Gardner-Museum-Map-2021-p4.png first floor, -p5.png
second floor). The maps put west at the top and north on the right, so map pixel (u right, v down) becomes
x = east = (v - v0) * S and y = north = (u - u0) * S. S comes from the assumed palace size below; every room keeps
the map's proportions. Run: python videos/stories/001-gardner-heist/sets/gardner.py
"""
import json
from pathlib import Path

S = 0.06  # metres per map pixel: palace ~46 m north-south, ~33 m east-west (assumption, see "assumptions")
F1 = (607, 135)  # map pixel of the palace's south-west corner on the first-floor page (u0, v0)
F2 = (587, 183)  # same corner on the second-floor page
Z1, H1 = 0.0, 5.0
Z2, H2 = 5.3, 5.4
ZB, HB = -3.6, 3.3


def xy(u, v, o):
    return [round((v - o[1]) * S, 2), round((u - o[0]) * S, 2)]


def rect(rid, label, u1, u2, v1, v2, o, floor="marble", **kw):
    return {"id": rid, "label": label, "floor": floor,
            "poly": [xy(u1, v1, o), xy(u1, v2, o), xy(u2, v2, o), xy(u2, v1, o)], **kw}


def door(u, v, o, w=1.6):
    return {"at": xy(u, v, o), "w": w}


f1_rooms = [
    rect("lobby112", "Worthington St lobby", 730, 808, 135, 205, F1, "tile"),
    rect("service", "Service rooms", 607, 730, 135, 462, F1, "tile"),
    rect("westcloister", "West Cloister", 808, 1175, 135, 205, F1, "tile", open=True),
    rect("courtyard", "Courtyard", 808, 1175, 205, 462, F1, "tile", open=True),
    rect("northcloister", "North Cloister", 1175, 1235, 135, 528, F1, "tile", open=True),
    rect("eastcloister", "East Cloister", 808, 1175, 462, 528, F1, "tile", open=True),
    rect("deskhall", "Security desk", 607, 808, 462, 528, F1, "tile"),
    rect("macknight", "Macknight Room", 1235, 1377, 135, 240, F1, "wood"),
    rect("vatichino", "Vatichino", 1235, 1377, 240, 312, F1, "wood"),
    rect("passage110", "Passage", 1235, 1377, 312, 366, F1, "tile"),
    rect("blueroom", "Blue Room", 1235, 1377, 366, 528, F1, "wood"),
    rect("fenway109", "Fenway Gallery", 1235, 1377, 528, 600, F1, "wood"),
    rect("yellowroom", "Yellow Room", 1235, 1377, 600, 678, F1, "wood"),
    rect("spanishcloister", "Spanish Cloister", 808, 1170, 528, 618, F1, "tile"),
    rect("chineseloggia", "Chinese Loggia", 808, 1170, 618, 678, F1, "tile"),
    rect("spanishchapel", "Spanish Chapel", 1170, 1235, 618, 678, F1, "tile"),
    rect("secoffice", "Security director's office", 607, 808, 528, 678, F1, "wood"),
]
f1_doors = [
    door(607, 495, F1, 1.4),                     # Palace Road side door (south wall)
    door(808, 495, F1, 2.0),                     # desk hall -> East Cloister
    door(700, 528, F1, 1.0),                     # desk hall -> security director's office
    door(1235, 505, F1, 1.4),                    # North Cloister -> Blue Room
    door(1235, 339, F1, 1.4),                    # North Cloister -> passage
    door(1235, 185, F1, 1.4),                    # North Cloister -> Macknight Room
    door(1306, 366, F1, 1.2), door(1306, 528, F1, 1.2), door(1306, 600, F1, 1.2), door(1306, 240, F1, 1.0),
    door(989, 528, F1, 1.8), door(989, 618, F1, 1.8),  # East Cloister -> Spanish Cloister -> Chinese Loggia
    door(1200, 618, F1, 1.2),                    # Spanish Chapel
    door(770, 205, F1, 1.4), door(808, 170, F1, 1.6),  # Worthington lobby -> West Cloister
]
f2_rooms = [
    rect("dutchroom", "Dutch Room", 587, 790, 183, 447, F2, "wood"),
    rect("room208", "208", 666, 735, 447, 508, F2, "wood"),
    rect("stairhall207", "Stair hall", 790, 1153, 183, 262, F2, "tile"),
    rect("earlyitalian", "Early Italian Room", 1153, 1357, 183, 310, F2, "wood"),
    rect("raphaelroom", "Raphael Room", 1153, 1357, 310, 508, F2, "wood"),
    rect("shortgallery", "Short Gallery", 1153, 1357, 508, 584, F2, "wood"),
    rect("littlesalon", "Little Salon", 1153, 1357, 584, 724, F2, "wood"),
    rect("tapestryroom", "Tapestry Room", 587, 1153, 508, 724, F2, "wood"),
    rect("courtyardvoid", "Courtyard (open to the glass roof)", 790, 1153, 262, 508, F2, "tile", open=True, nofloor=True),
]
f2_doors = [
    door(790, 232, F2, 1.6),     # Dutch Room -> stair hall
    door(741, 447, F2, 1.2),     # Dutch Room -> landing by the lift
    door(1153, 225, F2, 1.6),    # stair hall -> Early Italian Room
    door(1250, 310, F2, 1.6),    # Early Italian -> Raphael (the "red-walled gallery")
    door(1260, 508, F2, 1.6),    # Raphael -> Short Gallery
    door(1260, 584, F2, 1.6),    # Short Gallery -> Little Salon
    door(1153, 543, F2, 1.8),    # Short Gallery -> Tapestry Room
    door(1153, 688, F2, 1.4),    # Tapestry Room -> Little Salon
    door(716, 508, F2, 1.6),     # Tapestry Room -> landing
]
basement = [
    {"id": "bpipe", "label": "Basement, steam pipe", "floor": "tile", "poly": [[17.0, -0.0], [27.0, -0.0], [27.0, 7.0], [17.0, 7.0]]},
    {"id": "bshop", "label": "Basement, workshop", "floor": "tile", "poly": [[17.0, 7.0], [27.0, 7.0], [27.0, 13.0], [17.0, 13.0]]},
    {"id": "bstair", "label": "Basement stairs", "floor": "tile", "poly": [[14.0, 0.0], [17.0, 0.0], [17.0, 5.0], [14.0, 5.0]]},
]


def p1(u, v):
    return xy(u, v, F1)


def p2(u, v):
    return xy(u, v, F2)


# Props: positions inside each room follow photographs of the galleries where they exist; exact wall spots
# are assumptions. Rotation: a wall prop faces -y at rot 0, +x at 90, +y at 180, -x at -90.
props = [
    # security desk area, first floor
    {"type": "console", "level": "f1", "at": p1(700, 470), "rot": 180, "screens": 3, "alarm": False, "id": "desk"},
    {"type": "chair", "level": "f1", "at": p1(700, 462), "rot": 0},
    {"type": "door", "level": "f1", "at": p1(607, 495), "rot": 0, "w": 1.4, "glow": True, "id": "sidedoor"},
    {"type": "desk", "level": "f1", "at": p1(720, 610), "rot": 90, "id": "directordesk"},
    {"type": "chair", "level": "f1", "at": p1(745, 610), "rot": 90},
    {"type": "frame", "level": "f1", "at": p1(700, 640), "rot": 90, "w": 0.65, "h": 0.55, "y0": 0.5, "lean": True, "id": "manetframe"},
    {"type": "rack", "level": "f1", "at": p1(640, 600), "rot": 0, "w": 1.2},
    {"type": "tape", "level": "f1", "at": p1(640, 600), "lift": 1.0},
    {"type": "camera", "level": "f1", "at": p1(612, 470), "rot": 0},
    # courtyard: arcade columns along the cloister edge, fountain, plants
    *[{"type": "column", "level": "f1", "at": p1(808 + k * (367 / 7), 205), "h": 4.6} for k in range(8)],
    *[{"type": "column", "level": "f1", "at": p1(808 + k * (367 / 7), 462), "h": 4.6} for k in range(8)],
    *[{"type": "column", "level": "f1", "at": p1(1175, 205 + k * (257 / 5)), "h": 4.6} for k in range(1, 5)],
    {"type": "fountain", "level": "f1", "at": p1(990, 333), "r": 1.6},
    {"type": "tree", "level": "f1", "at": p1(880, 260), "h": 4.0}, {"type": "tree", "level": "f1", "at": p1(1100, 410), "h": 4.0},
    # Blue Room: Manet, Chez Tortoni (taken; no motion recorded in the room)
    {"type": "painting", "level": "f1", "at": p1(1373, 450), "rot": 0, "w": 0.26, "h": 0.34, "y0": 1.4, "cut": True, "id": "manet"},
    {"type": "sensor", "level": "f1", "at": p1(1373, 390), "rot": 0},
    # Dutch Room (2nd floor): the room most of the 40 minutes were spent in
    {"type": "painting", "level": "f2", "at": p2(700, 186), "rot": 90, "w": 1.28, "h": 1.6, "y0": 1.2, "cut": True, "id": "storm"},
    {"type": "painting", "level": "f2", "at": p2(620, 186), "rot": 90, "w": 1.3, "h": 1.31, "y0": 1.3, "cut": True, "id": "ladygent"},
    {"type": "painting", "level": "f2", "at": p2(784, 300), "rot": 0, "w": 0.65, "h": 0.73, "y0": 1.3, "cut": True, "id": "vermeer"},
    {"type": "painting", "level": "f2", "at": p2(784, 360), "rot": 0, "w": 0.71, "h": 0.54, "y0": 1.4, "cut": True, "id": "flinck"},
    {"type": "painting", "level": "f2", "at": p2(593, 300), "rot": 180, "w": 0.6, "h": 0.73, "y0": 0.25, "lean": True, "tone": (0.2, 0.12, 0.05), "id": "selfportrait"},
    {"type": "chest", "level": "f2", "at": p2(600, 300), "rot": 0},
    {"type": "cabinet", "level": "f2", "at": p2(680, 440), "rot": 180, "w": 1.0, "h": 1.0, "id": "gutable"},
    {"type": "sensor", "level": "f2", "at": p2(786, 205), "rot": 0, "smashed": True, "tripped": True, "id": "dutchsensor"},
    {"type": "chair", "level": "f2", "at": p2(650, 330), "rot": 30}, {"type": "chair", "level": "f2", "at": p2(720, 260), "rot": -20},
    # stair hall and stairs between floors (map: stairs to first- and third-floor galleries)
    {"type": "stairs", "level": "f1", "at": p1(1005, 155), "rot": 0, "w": 2.0, "run": 6.5, "rise": 5.3},
    # Short Gallery: five Degas works in a cabinet, the Napoleonic flag's eagle finial
    {"type": "cabinet", "level": "f2", "at": p2(1345, 546), "rot": 0, "w": 1.1, "h": 1.7, "open": True, "id": "degascab"},
    {"type": "flagcase", "level": "f2", "at": p2(1180, 510), "rot": 180, "gone": True, "id": "flag"},
    {"type": "sensor", "level": "f2", "at": p2(1353, 520), "rot": 0, "tripped": True},
    {"type": "bucket", "level": "f2", "at": p2(1340, 575), "id": "sandbucket"},
    # Early Italian and Raphael rooms (passed through, nothing taken)
    {"type": "painting", "level": "f2", "at": p2(1353, 240), "rot": 0, "w": 1.0, "h": 1.3, "y0": 1.2, "tone": (0.35, 0.25, 0.1)},
    {"type": "painting", "level": "f2", "at": p2(1353, 420), "rot": 0, "w": 1.1, "h": 1.4, "y0": 1.2, "tone": (0.4, 0.08, 0.06)},
    # basement: where the guards were handcuffed
    {"type": "pipe", "level": "b", "at": [22.0, 3.0], "len": 9.0, "z": 0.9, "id": "steampipe"},
    {"type": "workbench", "level": "b", "at": [22.0, 11.5], "id": "workbench"},
    {"type": "crate", "level": "b", "at": [25.5, 8.0]}, {"type": "rack", "level": "b", "at": [18.5, 10.0], "rot": 90},
    # Palace Road
    {"type": "tree", "at": [-6, -12]}, {"type": "tree", "at": [10, -12]}, {"type": "tree", "at": [34, -12]},
    {"type": "car", "at": [-20, -9.5], "rot": 0, "color": (0.1, 0.12, 0.2)},
    {"type": "sign", "at": [21.6, -0.4], "rot": 0, "z": 2.8, "w": 0.6, "h": 0.25, "glow": 0.8},
]

# Story keys. Times from the museum's motion-detector log and police timeline (sources.md); positions are where
# the log puts each person. Between rooms people walk straight, so each doorway they pass has its own key.
side_out = [21.6, -2.0]
side_in = p1(620, 495)
desk = p1(700, 485)
car_park = [21.6 - 30.5, -8.5]  # ~100 ft from the side door on Palace Road
dutch_c = p2(690, 320)
dutch_door = p2(800, 232)
early_door = p2(1150, 225)
raph_door = p2(1250, 315)
short_c = p2(1290, 545)
stair2 = p2(1000, 225)
blue_c = p1(1300, 450)
office = p1(720, 625)
bstair = [15.5, 2.0]
bpipe = [22.0, 3.6]
bshop = [22.0, 10.8]

thief_a = [
    {"t": "00:30:00", "at": car_park, "hide": True}, {"t": "01:20:00", "at": [side_out[0] - 3.5, -7.5], "hide": True},
    {"t": "01:20:30", "at": [side_out[0] - 2.2, -8.5]},
    {"t": "01:23:00", "at": side_out}, {"t": "01:24:00", "level": "f1", "at": side_in},
    {"t": "01:25:00", "level": "f1", "at": desk},
    {"t": "01:28:00", "level": "f1", "at": desk},
    {"t": "01:31:00", "level": "b", "at": bstair}, {"t": "01:33:00", "level": "b", "at": bpipe},
    {"t": "01:36:00", "level": "b", "at": bstair}, {"t": "01:40:00", "level": "f1", "at": p1(800, 495)},
    {"t": "01:44:00", "level": "f1", "at": p1(1000, 180)}, {"t": "01:46:00", "level": "f2", "at": stair2},
    {"t": "01:47:30", "level": "f2", "at": dutch_door}, {"t": "01:48:00", "level": "f2", "at": dutch_c},
    {"t": "02:25:00", "level": "f2", "at": p2(700, 230)},
    {"t": "02:28:00", "level": "f2", "at": dutch_door}, {"t": "02:30:00", "level": "f2", "at": stair2},
    {"t": "02:32:00", "level": "f1", "at": p1(1000, 180)}, {"t": "02:35:00", "level": "f1", "at": p1(800, 495)},
    {"t": "02:37:00", "level": "f1", "at": desk}, {"t": "02:39:30", "level": "f1", "at": side_in},
    {"t": "02:40:00", "at": side_out}, {"t": "02:41:00", "at": [side_out[0] - 2.2, -8.5]},
    {"t": "02:43:00", "at": side_out}, {"t": "02:44:30", "level": "f1", "at": side_in},
    {"t": "02:45:00", "at": side_out}, {"t": "02:45:50", "at": [side_out[0] - 2.2, -8.5]},
    {"t": "02:46:00", "at": [side_out[0] - 3.5, -7.5], "hide": True}, {"t": "02:47:00", "at": [90, -7.5], "hide": True},
]
thief_b = [
    {"t": "00:30:00", "at": [car_park[0] + 0.6, -7.5], "hide": True}, {"t": "01:20:00", "at": [side_out[0] - 3.5, -7.5], "hide": True},
    {"t": "01:20:30", "at": [side_out[0] - 1.6, -9.2]},
    {"t": "01:23:00", "at": [side_out[0] + 0.8, -2.2]}, {"t": "01:24:00", "level": "f1", "at": p1(625, 505)},
    {"t": "01:25:00", "level": "f1", "at": p1(690, 470)}, {"t": "01:28:00", "level": "f1", "at": p1(690, 470)},
    {"t": "01:31:00", "level": "b", "at": bstair}, {"t": "01:35:00", "level": "b", "at": bshop},
    {"t": "01:38:00", "level": "b", "at": bstair}, {"t": "01:41:00", "level": "f1", "at": p1(800, 500)},
    {"t": "01:45:00", "level": "f1", "at": p1(1000, 175)}, {"t": "01:47:00", "level": "f2", "at": stair2},
    {"t": "01:48:30", "level": "f2", "at": p2(650, 260)},
    {"t": "01:50:00", "level": "f2", "at": early_door}, {"t": "01:50:40", "level": "f2", "at": raph_door},
    {"t": "01:51:00", "level": "f2", "at": short_c}, {"t": "02:05:00", "level": "f2", "at": short_c},
    {"t": "02:06:00", "level": "f2", "at": raph_door}, {"t": "02:07:00", "level": "f2", "at": early_door},
    {"t": "02:08:00", "level": "f2", "at": stair2}, {"t": "02:10:00", "level": "f2", "at": p2(700, 300)},
    {"t": "02:28:00", "level": "f2", "at": p2(710, 300)}, {"t": "02:29:00", "level": "f2", "at": dutch_door},
    {"t": "02:31:00", "level": "f2", "at": stair2}, {"t": "02:33:00", "level": "f1", "at": p1(1000, 175)},
    {"t": "02:36:00", "level": "f1", "at": p1(800, 500)}, {"t": "02:38:00", "level": "f1", "at": office},
    {"t": "02:41:00", "level": "f1", "at": office}, {"t": "02:43:00", "level": "f1", "at": desk},
    {"t": "02:44:30", "level": "f1", "at": p1(625, 500)}, {"t": "02:45:00", "at": [side_out[0] + 0.8, -2.2]},
    {"t": "02:45:50", "at": [side_out[0] - 1.6, -9.2]},
    {"t": "02:46:00", "at": [side_out[0] - 3.5, -7.5], "hide": True}, {"t": "02:47:00", "at": [90, -7.5], "hide": True},
]
abath = [
    {"t": "00:30:00", "level": "f1", "at": desk}, {"t": "00:55:00", "level": "f1", "at": side_in},
    {"t": "00:56:00", "level": "f1", "at": desk}, {"t": "01:24:00", "level": "f1", "at": desk},
    {"t": "01:26:00", "level": "f1", "at": p1(650, 470)}, {"t": "01:28:00", "level": "f1", "at": p1(650, 470)},
    {"t": "01:31:00", "level": "b", "at": bstair}, {"t": "01:33:00", "level": "b", "at": [22.0, 3.1]},
    {"t": "03:00:00", "level": "b", "at": [22.0, 3.1]},
]
hestand = [
    {"t": "01:00:00", "level": "f1", "at": desk}, {"t": "01:10:00", "level": "f1", "at": blue_c},
    {"t": "01:20:00", "level": "f1", "at": p1(1000, 495)}, {"t": "01:27:00", "level": "f1", "at": p1(790, 495)},
    {"t": "01:28:00", "level": "f1", "at": p1(660, 480)},
    {"t": "01:31:00", "level": "b", "at": bstair}, {"t": "01:35:00", "level": "b", "at": [22.0, 11.2]},
    {"t": "03:00:00", "level": "b", "at": [22.0, 11.2]},
]

setj = {
    "name": "Isabella Stewart Gardner Museum palace, night of March 17-18, 1990",
    "ground": {"size": [900, 900], "grid": 5.0},
    "streets": [{"name": "Palace Road", "path": [[-70, -9], [90, -9]], "width": 10}],
    "streetlights": [[-30, -15, 90], [0, -15, 90], [30, -15, 90], [60, -15, 90]],
    "exterior": [{"id": "palace", "footprint": [[0, 0], [32.6, 0], [32.6, 46.2], [0, 46.2]], "height": 21.0, "color": "stucco",
                  "doors": [{"at": [21.6, 0.0], "w": 1.4}],  # Palace Road side door
                  "skylight": [xy(808, 205, F1), xy(808, 462, F1), xy(1175, 462, F1), xy(1175, 205, F1)],
                  "windows": {"every": 4.6, "w": 1.2, "h": 2.2, "rows": [7.6, 12.6, 17.4], "lit": 3}}],
    "levels": [
        {"id": "b", "z": ZB, "h": HB, "slab": 0.2, "rooms": basement, "doors": [{"at": [17.0, 2.5], "w": 1.2}, {"at": [22.0, 7.0], "w": 1.4}]},
        {"id": "f1", "z": Z1, "h": H1, "slab": 0.3, "rooms": f1_rooms, "doors": f1_doors},
        {"id": "f2", "z": Z2, "h": H2, "slab": 0.3, "rooms": f2_rooms, "doors": f2_doors},
    ],
    "props": props,
    "actors": [
        {"id": "thiefA", "role": "thief", "label": "Thief 1", "keys": thief_a},
        {"id": "thiefB", "role": "thief", "label": "Thief 2", "keys": thief_b},
        {"id": "abath", "role": "guard", "label": "Guard at the desk", "keys": abath},
        {"id": "hestand", "role": "guard", "label": "Guard on patrol", "keys": hestand},
    ],
    "vehicles": [{"id": "hatchback", "type": "hatchback", "keys": [
        {"t": "00:25:00", "at": [-70, -7.5], "rot": 0}, {"t": "00:30:00", "at": [car_park[0], -7.5], "rot": 0},
        {"t": "01:19:00", "at": [car_park[0], -7.5], "rot": 0}, {"t": "01:20:00", "at": [side_out[0] - 3.5, -7.5], "rot": 0},
        {"t": "02:46:00", "at": [side_out[0] - 3.5, -7.5], "rot": 0}, {"t": "02:47:00", "at": [90, -7.5], "rot": 0}]}],
    "sources": [
        {"ref": "refs/Isabella-Stewart-Gardner-Museum-Map-2021-p4.png", "what": "palace first floor plan (room layout)"},
        {"ref": "refs/Isabella-Stewart-Gardner-Museum-Map-2021-p5.png", "what": "palace second floor plan (Dutch Room, Short Gallery, stairs)"},
        {"ref": "refs/ISGM_Map_English-9.30.26-p1.png", "what": "current visitor map, cross-check"},
        {"url": "https://www.gardnermuseum.org/about/theft", "what": "times, entry at the Palace Road side entrance, works taken"},
        {"url": "https://www.fbi.gov/news/stories/fbi-seeks-publics-help-in-gardner-museum-heist", "what": "timeline, motion detector log"},
        {"url": "https://en.wikipedia.org/wiki/Isabella_Stewart_Gardner_Museum_theft", "what": "car on Palace Road ~100 ft from the side door, basement, exits 2:40 and 2:45"},
    ],
    "assumptions": [
        "Scale: palace taken as ~46 m north-south and ~33 m east-west; room proportions follow the museum map exactly.",
        "Security desk and side door placed where today's corridor from the new wing enters the palace on the Palace Road (south) side.",
        "Security director's office placed in the staff block next to the desk; the map does not show staff rooms.",
        "Basement rooms (steam pipe, workshop) placed under the south side; the sources say only 'basement, two places'.",
        "Positions of individual paintings on the walls are approximate; which room each work hung in follows the museum.",
        "Paths between motion-log entries are straight lines through the doorways; exact steps are unknown.",
    ],
}

out = Path(__file__).with_suffix(".json")
out.write_text(json.dumps(setj, indent=1), encoding="utf-8")
print("wrote", out, len(props), "props")
