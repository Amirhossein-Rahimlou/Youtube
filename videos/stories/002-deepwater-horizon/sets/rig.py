"""Builds sets/rig.json: the Deepwater Horizon (RBS-8D semi-submersible) at the Macondo well, April 20, 2010 (docs/18).

One continuous world for the whole film (owner rule 2026-11-25): the rig, the sea around it, the riser down to the
blowout preventer on the sea floor, and the well below it. Run: python videos/stories/002-deepwater-horizon/sets/rig.py

Axes: x runs along the rig, bow (living quarters, helideck, lifeboats) at +x; y across, port at +y; z up, sea level 0.
Published dimensions (sources below): length 121 m, beam 78 m, draft 23 m, depth to main deck 41.5 m, height 97.4 m.
Below the surface the set is compressed (see "assumptions"): the real 1,522 m of water is drawn as 160 m and the well
as 120 m under the sea floor, so a camera can follow the riser down in one move. Labels give the real depths.
"""
import json
import math
from pathlib import Path

L, B = 121.0, 78.0
KEEL = -23.0                 # draft 23 m
MAIN = KEEL + 41.5           # main deck, 18.5 m above the sea
LOWER = MAIN - 7.5           # machinery deck inside the deck box (engine rooms, workshops)
Q2 = MAIN + 3.2              # second deck of the living quarters (cabins)
BRIDGE = MAIN + 6.4          # bridge on top of the quarters
DRILL = MAIN + 10.0          # drill floor, raised over the moonpool
HELI = BRIDGE + 4.2           # helideck surface (helideck prop: lift BRIDGE + 1, deck 3 m up on its frame)
FLOOR = -160.0               # sea floor (compressed: real depth 1,522 m)
WELL = FLOOR - 120.0         # bottom of the well (compressed: real about 4,000 m below the sea floor)


def rect(rid, label, x1, x2, y1, y2, floor="tile", **kw):
    return {"id": rid, "label": label, "floor": floor, "poly": [[x1, y1], [x2, y1], [x2, y2], [x1, y2]], **kw}


def door(x, y, w=1.0):
    return {"at": [x, y], "w": w}


# ---- machinery deck (inside the deck box, aft): six diesel engine rooms, switchboard, electronics workshop
lower_rooms = [
    rect("eng1", "Engine room 1", -58, -46, -30, -14), rect("eng2", "Engine room 2", -58, -46, -14, 2),
    rect("eng3", "Engine room 3", -58, -46, 2, 18), rect("eng4", "Engine room 4", -46, -34, -30, -14),
    rect("eng5", "Engine room 5", -46, -34, -14, 2), rect("eng6", "Engine room 6", -46, -34, 2, 18),
    rect("lowercorr", "Machinery corridor", -34, -30, -30, 18),
    rect("ecr", "Engine control room", -30, -20, 6, 18),
    rect("ewshop", "Electronics workshop", -30, -20, -6, 6, "wood"),
    rect("lowerstair", "Stairs to main deck", -30, -24, -14, -6),
]
lower_doors = [door(-46, y, 1.2) for y in (-22, -6, 10)] + [door(-34, y, 1.2) for y in (-22, -6, 10)] + [
    door(-30, 12, 1.0), door(-30, 0, 1.0), door(-30, -10, 1.2)]

# ---- main deck: open working deck, mud pits and separator aft of the drill floor, quarters block at the bow
main_rooms = [
    rect("deck", "Main deck", -60, 30, -39, 39, "steel", open=True),
    rect("mudroom", "Mud pits", -20, -6, 18, 34, "steel"),
    rect("galley", "Galley and mess", 30, 46, -18, 4, "wood"),
    rect("cinema", "Cinema room", 30, 40, 4, 18, "wood"),
    rect("gym", "Gym", 40, 46, 4, 18, "wood"),
    rect("qcorr1", "Quarters corridor", 46, 50, -18, 18),
    rect("qstair1", "Quarters stairs", 50, 56, 12, 18),
    rect("muster", "Forward deck, lifeboat stations", 50, 60, -39, 12, "steel", open=True),
]
main_doors = [door(30, -8, 1.4), door(30, 10, 1.2), door(40, 12, 1.0), door(46, -8, 1.2), door(46, 10, 1.0),
              door(50, 0, 1.6), door(50, 15, 1.0), door(-13, 18, 1.4), door(-24, -10, 1.2)]

# ---- second quarters deck: cabins either side of a corridor
q2_rooms = [rect(f"cabin{k}", f"Cabin {k + 1}", 30 + (k % 5) * 4, 34 + (k % 5) * 4, -18 if k < 5 else 2, -2 if k < 5 else 18, "wood")
            for k in range(10)]
q2_rooms += [rect("qcorr2", "Cabin corridor", 30, 50, -2, 2), rect("qstair2", "Quarters stairs", 50, 56, 12, 18)]
q2_doors = [door(32 + (k % 5) * 4, -2 if k < 5 else 2, 1.1) for k in range(10)] + [door(50, 0, 1.2), door(53, 12, 1.0)]

# ---- bridge on top of the quarters, facing the bow
bridge_rooms = [rect("bridge", "Bridge", 38, 56, -14, 14, "steel"), rect("radio", "Radio desk", 34, 38, -6, 6, "steel")]
bridge_doors = [door(38, 0, 1.2), door(56, 10, 1.0)]

# ---- drill floor: open floor around the rotary, the driller's cabin ("drill shack") on its port side
drill_rooms = [
    rect("drillfloor", "Drill floor", -18, 4, -11, 11, "steel", open=True),
    rect("shack", "Drill shack", -14, -4, 11, 17, "steel"),
]
drill_doors = [door(-9, 11, 1.2)]

props = [
    # hull: two pontoons, eight columns with cross-braces, deck box (RBS-8D: twin pontoons, 8 columns)
    {"type": "pontoon", "at": [0, 27], "lift": KEEL, "len": 114, "w": 16, "h": 9},
    {"type": "pontoon", "at": [0, -27], "lift": KEEL, "len": 114, "w": 16, "h": 9},
    *[{"type": "legcol", "at": [x, y], "lift": KEEL + 9, "w": 12 if abs(x) > 30 else 9, "h": LOWER - 2 - (KEEL + 9),
       "waterline": -(KEEL + 9)} for x in (-45, -15, 15, 45) for y in (27, -27)],
    *[{"type": "brace", "at": [x, 0], "lift": KEEL + 12, "a": [0, -21, 0], "b": [0, 21, 0], "r": 1.1} for x in (-30, 0, 30)],
    {"type": "deckbox", "at": [0, 0], "lift": LOWER - 2, "len": L - 6, "w": B, "h": MAIN - (LOWER - 2)},
    # drill floor, derrick, moonpool riser, separator, cranes
    {"type": "deckbox", "at": [-7, 0], "lift": MAIN, "len": 22, "w": 22, "h": DRILL - MAIN},
    {"type": "derrick", "at": [-7, 0], "lift": DRILL, "base": 12, "top": 4, "h": 74.4 - DRILL, "id": "derrick"},
    {"type": "riser", "at": [-7, 0], "z0": FLOOR + 15 - 0.0, "z1": DRILL, "id": "riser"},
    {"type": "bop", "at": [-7, 0], "lift": FLOOR, "id": "bop"},
    {"type": "wellbore", "at": [-7, 0], "lift": FLOOR, "z0": WELL - FLOOR, "id": "well"},
    {"type": "separator", "level": "main", "at": [-3, 16], "id": "separator"},
    {"type": "crane", "level": "main", "at": [-50, 34], "rot": 20, "boom": 38, "angle": 25},
    {"type": "crane", "level": "main", "at": [20, -34], "rot": 200, "boom": 38, "angle": 30},
    {"type": "crate", "level": "main", "at": [-35, -25], "s": 2.4}, {"type": "crate", "level": "main", "at": [-38, -21], "s": 2.4},
    {"type": "rack", "level": "main", "at": [-35, 20], "rot": 0, "w": 14, "h": 3.0, "d": 3.0},
    {"type": "stairs", "level": "lower", "at": [-27, -10], "rot": 0, "w": 2.0, "run": 7.0, "rise": MAIN - LOWER},
    {"type": "stairs", "level": "main", "at": [6, -6], "rot": 180, "w": 2.0, "run": 9.0, "rise": DRILL - MAIN},
    {"type": "stairs", "level": "main", "at": [53, 15], "rot": 0, "w": 1.6, "run": 5.0, "rise": Q2 - MAIN},
    {"type": "stairs", "level": "q2", "at": [53, 15], "rot": 180, "w": 1.6, "run": 5.0, "rise": BRIDGE - Q2},
    # lifeboats (forward, both sides) and life rafts, deck rails
    {"type": "lifeboat", "level": "main", "at": [55, -36], "rot": 0, "id": "lifeboat1"},
    {"type": "lifeboat", "level": "main", "at": [55, 36], "rot": 180, "id": "lifeboat2"},
    *[{"type": "railing", "level": "main", "at": [x, y], "len": 30, "rot": 0} for x in (-45, -15, 15) for y in (-38.8, 38.8)],
    {"type": "railing", "level": "main", "at": [60.3, 0], "len": 76, "rot": 90, "id": "bowrail"},
    # helideck over the bow, above the bridge
    {"type": "helideck", "at": [62, 0], "lift": BRIDGE + 1, "r": 13, "z": 3.0, "id": "helideck"},
    # engine rooms: one generator set per room
    *[{"type": "engine", "level": "lower", "at": [x, y], "rot": 90, "id": f"engine{k + 1}"}
      for k, (x, y) in enumerate([(-52, -22), (-52, -6), (-52, 10), (-40, -22), (-40, -6), (-40, 10)])],
    {"type": "console", "level": "lower", "at": [-25, 15], "rot": 180, "screens": 4, "id": "ecrconsole"},
    {"type": "workbench", "level": "lower", "at": [-25, 4], "rot": 180, "id": "williamsbench"},
    {"type": "chair", "level": "lower", "at": [-25, 2.8], "rot": 0},
    {"type": "rack", "level": "lower", "at": [-21, -3], "rot": 90, "w": 2.0},
    {"type": "door", "level": "lower", "at": [-30, 0], "rot": 90, "w": 1.0, "id": "workshopdoor"},
    # galley, cinema, gym
    *[{"type": "table", "level": "main", "at": [36 + 4 * (k % 2), -14 + 5 * (k // 2)], "rot": 0} for k in range(6)],
    *[{"type": "chair", "level": "main", "at": [36 + 4 * (k % 2), -15 + 5 * (k // 2)], "rot": 0} for k in range(6)],
    *[{"type": "bench", "level": "main", "at": [35, 6 + 2.2 * k], "rot": 0} for k in range(5)],
    {"type": "monitor", "level": "main", "at": [35, 17.5], "rot": 0, "w": 3.0, "id": "cinemascreen"},
    {"type": "rack", "level": "main", "at": [43, 10], "rot": 90, "w": 2.0},
    # cabins: two bunks each
    *[{"type": "bunk", "level": "q2", "at": [32 + (k % 5) * 4, -15 if k < 5 else 15], "rot": 90} for k in range(10)],
    {"type": "desk", "level": "q2", "at": [33, 9.5], "rot": 180, "id": "ezelldesk"},
    # bridge: dynamic positioning desk, alarm panel, radio
    {"type": "console", "level": "bridge", "at": [53, -6], "rot": -90, "screens": 4, "id": "dpdesk"},
    {"type": "console", "level": "bridge", "at": [53, 6], "rot": -90, "screens": 3, "id": "firegas", "alarm": True},
    {"type": "chair", "level": "bridge", "at": [51.5, -6], "rot": -90}, {"type": "chair", "level": "bridge", "at": [51.5, 6], "rot": -90},
    {"type": "console", "level": "bridge", "at": [42, -12], "rot": 0, "screens": 2, "id": "esdpanel"},
    {"type": "console", "level": "bridge", "at": [36, 0], "rot": 90, "screens": 1, "id": "radiodesk"},
    {"type": "chair", "level": "bridge", "at": [37.2, 0], "rot": 90},
    # drill shack: driller's chairs with joystick consoles, pressure screens
    {"type": "console", "level": "drill", "at": [-11, 15.5], "rot": 180, "screens": 3, "id": "drillerconsole"},
    {"type": "console", "level": "drill", "at": [-7, 15.5], "rot": 180, "screens": 3, "id": "assistconsole"},
    {"type": "chair", "level": "drill", "at": [-11, 14.3], "rot": 0}, {"type": "chair", "level": "drill", "at": [-7, 14.3], "rot": 0},
    {"type": "monitor", "level": "drill", "at": [-5, 16.6], "rot": 0, "w": 1.2, "id": "pressurescreen"},
    {"type": "pipe", "level": "drill", "at": [-7, 0], "len": 1.0, "z": 0.5, "id": "rotary"},
]

# ---- people. Times are local (CDT) on April 20, 2010, from the Commission timeline and survivor testimony
# (sources.md). Positions are where testimony puts each person; walks between keys are routed around furniture.
driller = [{"t": "16:30:00", "level": "drill", "at": [-11, 14.3], "do": "sit"}, {"t": "21:49:30", "level": "drill", "at": [-11, 14.3], "do": "sit"},
           {"t": "21:49:40", "level": "drill", "at": [-11, 14.3], "do": "fall", "hide": False}]
assistant = [{"t": "16:30:00", "level": "drill", "at": [-7, 14.3], "do": "sit"}, {"t": "21:30:00", "level": "drill", "at": [-7, 14.3], "do": "sit"},
             {"t": "21:31:00", "level": "drill", "at": [-5.6, 14.6], "do": "point"}, {"t": "21:49:30", "level": "drill", "at": [-5.6, 14.6], "do": "point"},
             {"t": "21:49:40", "level": "drill", "at": [-5.6, 14.6], "do": "fall"}]
floorhand = [{"t": "20:30:00", "level": "drill", "at": [-12, -6]}, {"t": "21:40:00", "level": "drill", "at": [-12, -6]},
             {"t": "21:40:20", "level": "drill", "at": [-2, -9]}, {"t": "21:49:40", "level": "drill", "at": [-2, -9], "do": "crouch"}]
williams = [{"t": "21:00:00", "level": "lower", "at": [-25, 2.8], "do": "type"}, {"t": "21:49:00", "level": "lower", "at": [-25, 2.8], "do": "type"},
            {"t": "21:49:05", "level": "lower", "at": [-28.5, 0.5], "do": "lie"}, {"t": "21:53:00", "level": "lower", "at": [-28.5, 0.5], "do": "lie"},
            {"t": "21:54:00", "level": "lower", "at": [-27, -8]}, {"t": "21:56:00", "level": "main", "at": [-24, -12]},
            {"t": "22:02:00", "level": "main", "at": [58, -20]}, {"t": "22:08:00", "level": "main", "at": [59.6, -24], "do": "look"},
            {"t": "22:09:00", "level": "main", "at": [59.6, -24], "do": "climb"}]
fleytas = [{"t": "21:00:00", "level": "bridge", "at": [51.5, -6], "do": "sit"}, {"t": "21:47:00", "level": "bridge", "at": [51.5, -6], "do": "sit"},
           {"t": "21:47:20", "level": "bridge", "at": [51.5, 6], "do": "look"}, {"t": "21:51:30", "level": "bridge", "at": [51.5, 6], "do": "look"},
           {"t": "21:52:00", "level": "bridge", "at": [37.2, 0], "do": "phone"}, {"t": "22:00:00", "level": "bridge", "at": [37.2, 0], "do": "phone"}]
captain = [{"t": "21:30:00", "level": "bridge", "at": [44, 10], "do": "idle"}, {"t": "21:48:00", "level": "bridge", "at": [44, 10]},
           {"t": "21:49:00", "level": "bridge", "at": [51.5, 6], "do": "look"}, {"t": "21:56:00", "level": "bridge", "at": [42, -10.8], "do": "push"}]
ezell = [{"t": "21:20:00", "level": "q2", "at": [33, 10.4], "do": "sit"}, {"t": "21:45:00", "level": "q2", "at": [33, 10.4], "do": "phone"},
         {"t": "21:47:00", "level": "q2", "at": [33, 1.0]}, {"t": "21:49:05", "level": "q2", "at": [40, 0.5], "do": "lie"},
         {"t": "21:56:00", "level": "q2", "at": [40, 0.5], "do": "lie"}, {"t": "21:58:00", "level": "q2", "at": [48, 0]},
         {"t": "22:00:00", "level": "main", "at": [56, -30]}]
visitors = [[{"t": "19:55:00", "level": "main", "at": [48, 4 + k]}, {"t": "20:05:00", "level": "main", "at": [5, -14 + k], "do": "talk"},
             {"t": "20:20:00", "level": "drill", "at": [-9, 9 - k], "do": "look"}, {"t": "20:40:00", "level": "drill", "at": [-9, 9 - k], "do": "talk"},
             {"t": "21:00:00", "level": "bridge", "at": [46, -4 + 2 * k], "do": "talk"}, {"t": "21:49:00", "level": "bridge", "at": [46, -4 + 2 * k], "do": "talk"},
             {"t": "21:58:00", "level": "main", "at": [56, -30 + 2 * k]}] for k in range(4)]
crew = [[{"t": "21:30:00", "level": "main", "at": [-40 + 6 * k, -10 - 3 * k], "do": "idle"}, {"t": "21:50:00", "level": "main", "at": [-40 + 6 * k, -10 - 3 * k]},
         {"t": "21:51:30", "level": "main", "at": [20, -20 + 2 * k]}, {"t": "21:54:00", "level": "main", "at": [56, -32 + 1.5 * k], "do": "idle"}] for k in range(6)]

schlumberger = [[{"t": "10:40:00", "level": "main", "at": [48, -4 + 2 * k], "do": "talk"}, {"t": "11:00:00", "level": "main", "at": [48, -4 + 2 * k]},
                 {"t": "11:05:00", "level": "heli", "at": [58, -3 + 2.5 * k]}, {"t": "11:14:00", "level": "heli", "at": [61, -2 + 2 * k], "do": "idle"},
                 {"t": "11:15:00", "level": "heli", "at": [61, -2 + 2 * k], "hide": True}] for k in range(3)]
mess = [[{"t": "06:00:00", "level": "main", "at": [36 + 4 * (k % 2), -15 + 5 * (k // 2)], "do": "sit"},
         {"t": "21:49:00", "level": "main", "at": [36 + 4 * (k % 2), -15 + 5 * (k // 2)], "do": "sit"},
         {"t": "21:49:05", "level": "main", "at": [36 + 4 * (k % 2), -15 + 5 * (k // 2)], "do": "crouch"},
         {"t": "21:53:00", "level": "main", "at": [48, -6 + k]}, {"t": "21:58:00", "level": "main", "at": [56, -28 + 1.5 * k], "do": "idle"}] for k in range(3)]
for v in visitors:  # the visitors flew in at the end of the afternoon
    v.insert(0, {"t": "17:30:00", "level": "main", "at": v[0]["at"], "hide": True})
    v.insert(1, {"t": "19:54:00", "level": "main", "at": v[1]["at"], "hide": True})

actors = [
    *[{"id": f"slb{k + 1}", "role": "visitor", "label": "Schlumberger crew", "keys": v} for k, v in enumerate(schlumberger)],
    *[{"id": f"mess{k + 1}", "role": "crew", "label": "Crew", "keys": v} for k, v in enumerate(mess)],
    {"id": "driller", "role": "crew", "label": "Driller", "keys": driller},
    {"id": "assistant", "role": "crew", "label": "Assistant driller", "keys": assistant},
    {"id": "floorhand", "role": "driller", "label": "Floorhand", "keys": floorhand},
    {"id": "williams", "role": "crew", "label": "Mike Williams", "keys": williams},
    {"id": "fleytas", "role": "officer", "label": "Andrea Fleytas", "keys": fleytas},
    {"id": "captain", "role": "officer", "label": "Captain", "keys": captain},
    {"id": "ezell", "role": "crew", "label": "Senior toolpusher", "keys": ezell},
    *[{"id": f"visitor{k + 1}", "role": "visitor", "label": "Visitor", "keys": v} for k, v in enumerate(visitors)],
    *[{"id": f"crew{k + 1}", "role": "crew", "label": "Crew", "keys": c} for k, c in enumerate(crew)],
]

# Motivated lights: every light has a source you could point to on the real rig (floodlights on the derrick and deck
# corners, fluorescent tubes inside, console screens). Warm sodium outside, cold fluorescent inside, red alarm panel.
SODIUM, TUBE, SCREEN = (1.0, 0.68, 0.35), (0.85, 0.95, 1.0), (0.45, 0.75, 1.0)
practicals = [
    *[{"kind": "SPOT", "at": [-7 + dx, dy, 30], "level": "drill", "aim": [-7, 0, DRILL], "color": SODIUM, "energy": 60000, "cone": 80}
      for dx, dy in ((5, 5), (-5, -5))],
    *[{"kind": "SPOT", "at": [x, y, 14], "level": "main", "aim": [x * 0.6, y * 0.6, MAIN], "color": SODIUM, "energy": 90000, "cone": 95}
      for x, y in ((-55, 34), (-55, -34), (25, 34), (25, -34))],
    *[{"kind": "AREA", "at": [x, y, 6.0], "level": "lower", "color": TUBE, "energy": 900, "size": 4.0, "bulb": False}
      for x, y in ((-52, -22), (-52, -6), (-52, 10), (-40, -22), (-40, -6), (-40, 10), (-25, 0), (-25, 12))],
    {"kind": "AREA", "at": [-9, 14, 3.2], "level": "drill", "color": TUBE, "energy": 500, "size": 3.0, "bulb": False},
    {"kind": "POINT", "at": [-9, 15.0, 1.3], "level": "drill", "color": SCREEN, "energy": 60, "bulb": False},
    *[{"kind": "AREA", "at": [x, 0, 2.8], "level": "main", "color": TUBE, "energy": 700, "size": 4.0, "bulb": False} for x in (34, 42)],
    *[{"kind": "AREA", "at": [x, 0, 2.8], "level": "q2", "color": TUBE, "energy": 250, "size": 2.0, "bulb": False} for x in (32, 40, 48)],
    {"kind": "AREA", "at": [47, 0, 3.0], "level": "bridge", "color": TUBE, "energy": 400, "size": 6.0, "bulb": False},
    {"kind": "POINT", "at": [53, 6, 1.4], "level": "bridge", "color": (1.0, 0.15, 0.08), "energy": 80, "bulb": False, "id": "alarmglow"},
    {"kind": "POINT", "at": [53, -6, 1.4], "level": "bridge", "color": SCREEN, "energy": 60, "bulb": False},
    {"kind": "SPOT", "at": [56, -8, 7.0], "level": "heli", "aim": [61, 0, HELI], "color": SODIUM, "energy": 20000, "cone": 90},
    *[{"kind": "POINT", "at": [62 + 13 * math.cos(k * 0.785), 13 * math.sin(k * 0.785), BRIDGE + 4.3 - MAIN],
       "level": "main", "color": (0.3, 1.0, 0.4), "energy": 40, "soft": 0.1} for k in range(8)],
]

setj = {
    "name": "Deepwater Horizon at the Macondo well, April 20, 2010",
    "people": "rig",
    "sea": {"z": 0.0, "floor": FLOOR, "size": [2400, 2400]},
    "practicals": practicals,
    # where each story effect happens (scene.apply_fx): fire on the drill floor and the derrick, then forward along the
    # deck; the gas cloud over the deck and in the engine rooms; mud out of the rotary; the slick around the wreck
    "fx": {
        "fire": [{"at": [-7, 0, 0.5], "level": "drill", "r": 6, "h": 30, "smoke": 60, "energy": 900000},
                 {"at": [-7, 0, 30], "level": "drill", "r": 4, "h": 18, "smoke": 40},
                 {"at": [-25, -10, 0.5], "level": "main", "r": 5, "h": 12},
                 {"at": [10, 12, 0.5], "level": "main", "r": 4, "h": 10}],
        "alarm": [{"at": [53, 6, 2.6], "level": "bridge"}, {"at": [40, 0, 2.6], "level": "q2"}, {"at": [-9, 14, 3.0], "level": "drill"},
                  {"at": [-46, -6, 5.5], "level": "lower"}],
        "gas": [{"at": [-10, 0, 1.0], "level": "main", "size": [60, 50, 2.5]}, {"at": [-46, -6, 2.0], "level": "lower", "size": [24, 48, 4]},
                {"at": [-7, 0, -80], "size": [2, 2, 140]}, {"at": [-7, 0, -210], "size": [3, 3, 120]}],
        "mud": [{"at": [-7, 0, 0.3], "level": "drill", "h": 61}],
        "slick": [{"at": [0, 0, 0]}],
    },
    "haze": {"density": 0.0015, "color": [0.55, 0.62, 0.75]},
    "levels": [
        {"id": "lower", "z": LOWER, "h": 6.5, "slab": 0.3, "rooms": lower_rooms, "doors": lower_doors},
        {"id": "main", "z": MAIN, "h": 3.0, "slab": 0.3, "rooms": main_rooms, "doors": main_doors},
        {"id": "q2", "z": Q2, "h": 3.0, "slab": 0.25, "rooms": q2_rooms, "doors": q2_doors},
        {"id": "bridge", "z": BRIDGE, "h": 3.2, "slab": 0.25, "rooms": bridge_rooms, "doors": bridge_doors},
        {"id": "heli", "z": HELI, "h": 3.0, "slab": 0.0, "rooms": [rect("helipad", "Helideck", 51, 73, -10, 10, "steel", open=True, nofloor=True)], "doors": []},
        {"id": "drill", "z": DRILL, "h": 3.5, "slab": 0.3, "rooms": drill_rooms, "doors": drill_doors},
    ],
    "props": props,
    "actors": actors,
    "vehicles": [],
    "sources": [
        {"url": "https://en.wikipedia.org/wiki/Deepwater_Horizon", "what": "RBS-8D design, length 121 m, beam 78 m, draft 23 m, depth 41.5 m, height 97.4 m, 126 people aboard"},
        {"url": "https://www.govinfo.gov/content/pkg/GPO-OILCOMMISSION/pdf/GPO-OILCOMMISSION.pdf", "what": "Commission report ch. 4: drill shack, bridge, timeline of the evening, water depth 5,000 ft"},
        {"url": "https://www.csb.gov/macondo-blowout-and-explosion/", "what": "CSB: rig layout drawings, engine rooms aft, mud-gas separator, BOP stack"},
        {"url": "https://www.nytimes.com/2010/12/26/us/26spill.html", "what": "where survivors were: Williams in the electronics shop by the engine rooms, Fleytas on the bridge, Ezell in his cabin, lifeboats forward"},
    ],
    "assumptions": [
        "Below the surface the scene is compressed: 1,522 m of water drawn as 160 m, the well as 120 m below the sea floor; labels state real depths.",
        "Eight columns on twin pontoons follow the RBS-8D type; exact column spacing and brace layout are approximate.",
        "Deck heights (machinery deck 7.5 m under the main deck, drill floor 10 m above it, quarters two decks plus bridge) are estimates.",
        "Room sizes in the quarters, engine rooms and drill shack are approximate; their positions (quarters and lifeboats forward, engines aft) follow the reports.",
        "People's exact spots inside rooms are unknown; the rooms they were in come from testimony. Crew and visitors are representative figures.",
    ],
}

out = Path(__file__).with_suffix(".json")
out.write_text(json.dumps(setj, indent=1), encoding="utf-8")
print("wrote", out, len(props), "props", len(actors), "people")
