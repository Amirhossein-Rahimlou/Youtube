# Generates videos/stories/002-deepwater-horizon/shots.json (Minute Zero Files 002, film mode).
# Run: python videos/stories/002-deepwater-horizon/edit.py videos/stories/002-deepwater-horizon
#
# Film mode (channels/stories/channel.yaml edit, docs/23): the whole story plays inside one 3D world, sets/rig.json.
# Shot grammar per scene: establish wide, medium on the action, close on the person or the clue. The camera always
# moves. Each place keeps one side of the action (screen direction). Story time runs at about real time whenever
# people are in frame (G13f), so a 5 s shot of the drill shack shows 5 s of that evening.
import json
import math
import sys

V = sys.argv[1]
SET = "sets/rig.json"
MAIN, LOWER, Q2, BRIDGE, DRILL, HELI = 18.5, 11.0, 21.7, 24.9, 28.5, 29.1
FLOOR, WELL = -160.0, -280.0

# place: target point, the side the camera keeps (base yaw, degrees from +x), the look
IN = lambda lv, cut: {"xray": True, "exterior": False, "levels": [lv], "cut": cut}
OUT = {"xray": False}
SEA = {"xray": False, "underwater": True}
PLACES = {
    "rig": ([0, 0, 25], -135, OUT),
    "rigside": ([10, -20, 22], -100, OUT),
    "derrick": ([-7, 0, 50], -150, OUT),
    "blowout": ([-7, 0, DRILL + 16], -150, OUT, 4),  # from the deck edge looking up the derrick
    "deck": ([-10, -10, MAIN + 1], -120, OUT),
    "mudpits": ([-13, 26, MAIN + 1], 150, OUT),
    "separator": ([-3, 16, MAIN + 2], -60, OUT),
    "floor": ([-7, 0, DRILL + 1], -110, OUT),
    "shack": ([-9, 14.6, DRILL + 1.1], -70, IN("drill", 3.0)),
    "screen": ([-5, 16.4, DRILL + 1.3], -80, IN("drill", 3.0)),
    "bridge": ([48, 0, BRIDGE + 1.2], 160, IN("bridge", 2.8)),
    "alarm": ([53, 6, BRIDGE + 1.2], 180, IN("bridge", 2.8)),
    "radio": ([36.8, 0, BRIDGE + 1.1], 20, IN("bridge", 2.8)),
    "esd": ([42, -11.5, BRIDGE + 1.1], 100, IN("bridge", 2.8)),
    "engine": ([-46, -6, LOWER + 2.0], -40, IN("lower", 5.0)),
    "workshop": ([-25.5, 2.5, LOWER + 1.1], 30, IN("lower", 3.0)),
    "corridor2": ([38, 0.5, Q2 + 1.0], -10, IN("q2", 2.6)),
    "cabin": ([33, 10.4, Q2 + 1.0], -30, IN("q2", 2.6)),
    "galley": ([38, -10, MAIN + 1.0], -45, IN("main", 2.6)),
    "cinema": ([35, 10, MAIN + 1.0], -20, IN("main", 2.6)),
    "muster": ([55, -30, MAIN + 1.0], 40, OUT),
    "lifeboat": ([55, -36, MAIN + 1.5], 20, OUT),
    "rail": ([59.6, -24, MAIN + 1.2], 10, OUT),
    "sea": ([75, -40, 0.5], -160, OUT),
    "heli": ([61, 0, HELI + 1.0], -140, OUT),
    "riser": ([-7, 0, -60], -60, SEA),
    "bop": ([-7, 0, FLOOR + 8], -30, SEA),
    "well": ([-7, 0, WELL + 6], 10, SEA),
}
DIST = {"close": 4.2, "medium": 12.0, "wide": 40.0, "aerial": 175.0}
ELEV = {"close": 8, "medium": 28, "wide": 38, "aerial": 20}
LENS = {"close": [55, 65, 50, 70], "medium": [35, 32, 40], "wide": [24, 28, 26], "aerial": [35, 40]}
OFFS = [-35, 20, -10, 40, -50, 5, 30, -25, 50, -5]
uses = {}


def cam(place, scale, move="push"):
    """A moving camera on the place's side of the action, never the same move twice (G13c, G16a-d)."""
    t, base, _ = PLACES[place][:3]
    k = uses.get(place, 0)
    uses[place] = k + 1
    yaw = math.radians(base + OFFS[k % len(OFFS)] + 3 * (k // len(OFFS)))
    el = math.radians((PLACES[place][3] if len(PLACES[place]) > 3 else ELEV[scale]) + (k % 3) * 4)
    d = DIST[scale] * (1 + 0.06 * (k % 4))
    if PLACES[place][2] is SEA and scale != "close":
        el = math.radians(-6 + (k % 3) * 6)  # underwater: look across, not down into black
    pos = [t[0] + d * math.cos(yaw) * math.cos(el), t[1] + d * math.sin(yaw) * math.cos(el), t[2] + d * math.sin(el)]
    lens = LENS[scale][k % len(LENS[scale])]
    if move == "push":
        pos2 = [t[i] + (pos[i] - t[i]) * 0.86 for i in range(3)]
    elif move == "pull":
        pos2 = [t[i] + (pos[i] - t[i]) * 1.15 for i in range(3)]
    elif move == "crane":
        pos2 = [pos[0], pos[1], pos[2] + d * 0.25]
    else:  # drift: slide sideways around the target
        y2 = yaw + math.radians(10)
        pos2 = [t[0] + d * math.cos(y2) * math.cos(el), t[1] + d * math.sin(y2) * math.cos(el), pos[2]]
    r = lambda v: [round(x, 2) for x in v]
    c = {"from": {"pos": r(pos), "at": r(t)}, "to": {"pos": r(pos2), "at": r(t)}, "lens": lens,
         "fstop": 2.8 if scale == "close" else 5.6 if scale == "medium" else 11}
    if scale == "aerial":
        c["dof"] = False
    return c


S = []


def sh(at, kind, shows, match=None, tin=None, reveal=False, **props):
    s = {"at": at, "kind": kind, "shows": shows, "props": props}
    if match:
        s["match"] = match
    if tin:
        s["in"] = tin
    if reveal:
        s["reveal"] = True
    S.append(s)


def hms(t, add):
    h, m, s = (int(x) for x in t.split(":"))
    x = h * 3600 + m * 60 + s + add
    return f"{x // 3600:02d}:{x % 3600 // 60:02d}:{x % 60:02d}"


def s3d(at, shows, place, scale, t, move="push", dur=6, labels=None, fx=None, tin=None, reveal=False, sfx=None, **kw):
    look = dict(PLACES[place][2])
    if fx:
        look["fx"] = fx  # fire, mud, gas, alarm, dark, flood, slick (scene effects, docs/18)
    sh(at, "scene3d", shows, "own", tin, reveal, set=SET, story=[t, hms(t, dur)], cam=cam(place, scale, move),
       look=look, labels=labels or [], **kw)
    if sfx:
        S[-1]["sfx"] = sfx  # [[effect id, seconds after the cut, volume]]


def chap(at, n, title, sub=None):
    sh(at, "chapter", f"chapter {n}: {title}", None, "dip", False, n=n, title=title, **({"sub": sub} if sub else {}))


# ---------------- Cold open (9:47 PM) ----------------
s3d("At nine forty seven", "aerial: the rig lit on a black sea, supply ship alongside", "rig", "aerial", "21:47:00", "drift", sfx=[["waves", 0.0, 0.3]])
s3d("a gas alarm went", "close: the first gas alarm lamp on the bridge panel turns red", "alarm", "close", "21:47:05", fx="alarm")
s3d("Eleven men on board", "medium: the drill floor under floodlights, figures at work", "floor", "medium", "21:47:10", reveal=True)
s3d("The gas came from", "underwater: down the riser into the dark", "riser", "medium", "21:47:15", "crane", fx="gas")
s3d("It came up a", "medium: the gas shimmer rolls over the main deck", "deck", "medium", "21:47:20", fx="gas")
s3d("The engines.", "close: a diesel engine, air intake breathing the shimmer", "engine", "close", "21:47:25", fx="gas", reveal=True, sfx=[["engine", 0.0, 0.4]])
s3d("The engines began to", "medium: engine room, the engines racing", "engine", "medium", "21:47:30", "drift", fx="gas", sfx=[["engine", 0.2, 0.45]])
s3d("The lights grew brighter", "close: corridor lights flare too bright", "corridor2", "close", "21:49:00", fx="alarm")
s3d("And then the lights", "wide: the rig goes dark", "rigside", "wide", "21:49:10", fx="dark", reveal=True)
s3d("What happened next started", "aerial: the rig now a column of fire", "rig", "aerial", "21:55:00", "pull", fx="fire")
s3d("This is the night", "aerial title: the burning rig, title over it", "derrick", "aerial", "21:55:10", "crane", fx="fire",
    labels=[{"text": "THE LAST HOUR OF DEEPWATER HORIZON", "sub": "April 20, 2010 · Gulf of Mexico", "at": [-7, 0, 80]}])
s3d("And by the end", "close: the pressure screen in the drill shack, one number climbing", "screen", "close", "21:01:00")
s3d("So why did nobody", "medium: the drill shack, two men watching other screens", "shack", "medium", "21:05:00", "drift")

# ---------------- The rig (morning) ----------------
s3d("The Deepwater Horizon was", "aerial: the rig at dawn, whole", "rig", "aerial", "07:00:00", "drift")
s3d("It was something in", "wide: the hull, columns and pontoons at the waterline", "rigside", "wide", "07:00:10", "crane")
s3d("A floating drilling rig", "wide: up the derrick to its crown", "derrick", "wide", "07:00:20", "crane")
s3d("Transocean owned it.", "medium: the main deck, cranes and pipe racks", "deck", "medium", "07:00:30")
s3d("On this day, one", "wide: crew across the deck at morning", "muster", "wide", "07:00:40", "drift")
s3d("Life on the rig", "medium: the galley, crew at breakfast", "galley", "medium", "07:01:00")
s3d("There was a galley", "medium: the little cinema room", "cinema", "medium", "07:01:10", "drift")
s3d("For most of the", "close: a crewman eating, hard hat on the table", "galley", "close", "07:01:20")
s3d("One of them was", "medium: Mike Williams at his workbench", "workshop", "medium", "07:02:00",
    labels=[{"text": "Mike Williams", "sub": "chief electronics technician", "actor": "williams"}])
s3d("His workshop sat close", "wide: the workshop and the engine rooms beside it", "engine", "wide", "07:02:10", "pull")
s3d("He knew every sound", "close: Williams listening, tools in hand", "workshop", "close", "07:02:20")
s3d("Later he would say", "close: the workshop door, still", "workshop", "close", "07:02:30", "drift")
s3d("Below the rig, a", "underwater: the riser descending into black water", "riser", "wide", "07:03:00", "crane")
s3d("There it met a", "underwater: the blowout preventer on the sea floor", "bop", "medium", "07:03:10",
    labels=[{"text": "Blowout preventer", "sub": "5,000 ft down", "at": [-7, 0, FLOOR + 17]}])
s3d("And below that, the", "cross-section: the well below the sea floor", "well", "wide", "07:03:20", "crane")
s3d("It went down more", "cross-section: the pocket of oil and gas at the bottom", "well", "medium", "07:03:30")
s3d("The well had been", "medium: the drill floor, men at the rotary", "floor", "medium", "07:04:00")
s3d("The rig was weeks", "close: a schedule board in the shack, the shape of a plan running late", "shack", "close", "07:04:10")
s3d("The plan was simple", "medium: down the well, a pale band of cement at the bottom", "well", "close", "07:04:20")
s3d("Another rig would come", "aerial: the rig, calm, ordinary", "rig", "aerial", "07:04:30", "pull")

# ---------------- Late morning: the skipped test ----------------
chap("That morning, a team", 1, "The test that was skipped", "11:15 AM")
s3d("They had been flown", "wide: the Schlumberger team with equipment cases on the helideck", "heli", "wide", "11:13:00", sfx=[["helicopter", 0.5, 0.35]])
s3d("It checks whether the", "close: down the well to the cement band", "well", "close", "11:13:10", "push")
s3d("BP decided the test", "medium: the helideck, the team waits", "heli", "medium", "11:14:00", "drift")
s3d("The cement job had", "close: the cement band, tiny bubbles inside it", "well", "close", "11:14:10", fx="gas")
s3d("So the team went", "wide: the helideck empty after the helicopter leaves", "heli", "wide", "11:15:30", "pull", sfx=[["helicopter", 0.0, 0.3]])
s3d("Investigators would later find", "close: foamed cement, bubbles", "well", "close", "11:16:00", "drift", fx="gas")
s3d("Lab tests before the", "medium: the cement band in the dark rock", "well", "medium", "11:16:10", "push")
s3d("Nobody on the rig", "aerial: the rig at midday", "rig", "aerial", "12:00:00", "drift", reveal=True)

# ---------------- 5:00 PM: the number ----------------
chap("In the afternoon, the", 2, "The number that did not make sense", "5:00 PM")
s3d("The negative pressure test", "medium: drill shack, driller and assistant at the consoles", "shack", "medium", "17:00:00")
s3d("The idea is simple", "close: the pressure screen, two gauges", "screen", "close", "17:00:10")
s3d("If the cement holds", "close: the cement band at the bottom of the well, still", "well", "close", "17:00:20")
s3d("It did not stay", "close: the drill pipe gauge climbs to 1,400", "screen", "close", "17:01:00", reveal=True, sfx=[["beep", 0.5, 0.3]],
    labels=[{"text": "Drill pipe 1,400 psi", "sub": "kill line 0", "at": [-5, 16.6, DRILL + 1.6]}])
s3d("On a second line", "close: the kill line gauge holds at 0", "screen", "close", "17:01:10", "drift")
s3d("The men argued about", "medium: figures around the screen, one points, one shakes his head", "shack", "medium", "17:30:00", "drift")
s3d("A senior toolpusher offered", "close: the toolpusher explains", "shack", "close", "17:30:10")
s3d("It would explain everything", "medium: the drill shack, nods", "shack", "medium", "17:30:20", "pull")
s3d("Investigators later found no", "close: the 1,400 still glowing on the screen", "screen", "close", "19:55:00")
s3d("The well, everyone agreed", "wide: the drill floor at dusk", "floor", "wide", "19:56:00", "crane")
s3d("It was not.", "close: at the bottom, oil and gas pressing against the cement", "well", "close", "19:56:10", fx="gas", reveal=True)
s3d("This was one of", "medium: the crew on the drill floor, confident", "floor", "medium", "19:57:00", "drift")
s3d("So how did they", "close: the driller's face lit by screens", "shack", "close", "19:58:00")
s3d("The answer, investigators found", "medium: the shack from outside, men turned toward each other", "shack", "medium", "19:58:10", "pull")

# ---------------- 8:00 PM: celebration ----------------
chap("That evening there were", 3, "Guests on board", "8:00 PM")
s3d("Senior managers from BP", "medium: the visitors in clean coveralls cross the deck", "deck", "medium", "20:04:00")
s3d("One reason: the rig", "close: a visitor laughing", "deck", "close", "20:04:10")
s3d("They toured the drill", "medium: the visitors on the drill floor", "floor", "medium", "20:30:00", "drift")
s3d("They visited the bridge", "medium: the visitors on the bridge", "bridge", "medium", "21:10:00")
s3d("Down below, the crew", "wide: the mud pits, pumps starting", "mudpits", "wide", "20:02:00", "crane")
s3d("They began pumping seawater", "underwater: seawater replacing mud in the riser", "riser", "medium", "20:02:10")
s3d("Every barrel of mud", "close: the well column getting lighter", "well", "close", "20:30:00", "drift")
s3d("A little less able", "close: the cement band, a first bubble slips through", "well", "close", "20:50:00", fx="gas", reveal=True)

# ---------------- 9:01 PM: warnings ----------------
chap("At one minute past", 4, "The warnings", "9:01 PM")
s3d("the pressure on the", "close: the drill pipe gauge starts to climb", "screen", "close", "21:01:00", sfx=[["beep", 0.4, 0.3]])
s3d("That should not happen", "close: the drill pipe pressure rising on the screen", "screen", "close", "21:01:00")
s3d("It is one of", "medium: the shack, the screen in a corner of the shot", "shack", "medium", "21:01:10", "drift")
s3d("Nobody reacted.", "close: the driller looking at another screen", "shack", "close", "21:01:20")
s3d("The numbers were on", "close: many screens", "screen", "close", "21:01:30", "drift")
s3d("At nine oh eight", "medium: the mud returns sent over the side", "separator", "medium", "21:08:00")
s3d("That meant the gauges", "close: the mud pit gauges flat", "mudpits", "close", "21:08:10")
s3d("For several minutes, nobody", "wide: the rig's side at night, returns pouring overboard", "rigside", "wide", "21:10:00", "drift")
s3d("Three miles down, oil", "cross-section: gas rising past the cement", "well", "medium", "21:12:00", "crane", fx="gas")
s3d("At nine thirty, the", "medium: the shack, the men stop the pumps and lean in", "shack", "medium", "21:30:00")
s3d("They talked.", "close: two men at the screen", "shack", "close", "21:31:00")
s3d("They were still trying", "medium: the shack from the drill floor", "floor", "medium", "21:39:00", "drift")
s3d("By then, the gas", "underwater: the gas rising up the riser, faster", "riser", "medium", "21:39:10", "crane", fx="gas")
s3d("And as it rose", "close: the shimmer swelling inside the riser", "riser", "close", "21:39:20", fx="gas", reveal=True)

# ---------------- 9:40 PM: blowout ----------------
chap("At around nine forty", 5, "Blowout", "9:40 PM")
s3d("Then it shot up", "wide: mud bursts out of the floor and up the derrick", "blowout", "wide", "21:40:20", "pull", fx="mud")
s3d("Out of the floor", "medium: mud raining on the deck, workers run", "floor", "medium", "21:40:25", fx="mud")
s3d("The crew tried to", "close: hands on the driller's controls", "shack", "close", "21:41:00", fx="alarm")
s3d("They closed valves in", "underwater: rams in the blowout preventer start to close", "bop", "medium", "21:41:10")
s3d("They sent the flow", "medium: the mud-gas separator shaking", "separator", "medium", "21:42:00", fx="mud")
s3d("It could not handle", "close: the separator vent overflowing", "separator", "close", "21:42:10", fx="gas")
s3d("The gas spilled out", "wide: the shimmer spreads low across the deck", "deck", "wide", "21:43:00", "drift", fx="gas")
s3d("At nine forty five", "medium: a cabin, the senior toolpusher answers the phone", "cabin", "medium", "21:45:00", sfx=[["phone", 0.2, 0.45]],
    labels=[{"text": "Randy Ezell", "sub": "senior toolpusher", "actor": "ezell"}])
s3d("The well, he said", "close: Ezell on the phone", "cabin", "close", "21:45:10")
s3d("On the bridge, gas", "medium: the bridge, alarm panel lighting up", "bridge", "medium", "21:47:00", fx="alarm")
s3d("Then so many that", "close: the whole panel red", "alarm", "close", "21:47:30", "drift", fx="alarm", reveal=True)
s3d("And the gas reached", "medium: the engine room, shimmer pouring through the intake", "engine", "medium", "21:48:00", "push", fx="gas")

# ---------------- 9:49 PM: explosion ----------------
chap("The engines began to", 6, "The explosion", "9:49 PM")
s3d("Lights flared and burst", "close: bulbs bursting down the cabin corridor", "corridor2", "close", "21:48:50", "drift", fx="alarm")
s3d("At about nine forty", "aerial: the first explosion, a flash, then fire on the drill floor", "rig", "aerial", "21:49:00", "pull", fx="fire", tin="flash", reveal=True, sfx=[["explosion", 0.0, 0.6]])
s3d("Then it exploded again", "wide: the second blast", "derrick", "wide", "21:49:10", "pull", fx="fire", sfx=[["explosion", 0.3, 0.5]])
s3d("Walls came down.", "medium: the cabin corridor, ceiling panels fallen", "corridor2", "medium", "21:49:20", fx="dark")
s3d("The power failed, and", "wide: the rig dark except for the fire", "rigside", "wide", "21:49:30", "drift", fx="fire")
s3d("In his workshop, Mike", "medium: the workshop door blasts in; Williams thrown to the floor", "workshop", "medium", "21:49:03", fx="dark", sfx=[["door", 0.3, 0.5]],
    labels=[{"text": "Mike Williams", "actor": "williams"}])
s3d("He crawled out into", "close: a flashlight beam through smoke", "workshop", "close", "21:53:30", "drift", fx="dark")
s3d("He would later say", "medium: the machinery corridor, smoke, engines still screaming", "engine", "medium", "21:53:40", fx="fire")
s3d("The senior toolpusher, Randy", "medium: Ezell under debris in his corridor", "corridor2", "medium", "21:50:00", fx="dark")
s3d("Two crewmates found him", "close: two flashlights, a panel lifted", "corridor2", "close", "21:57:00", fx="dark")
s3d("Eleven men were on", "wide: the drill floor in flames, the camera stays far and still", "floor", "wide", "21:51:00", "pull", fx="fire")
s3d("None of them survived", "aerial: the burning derrick, silent", "derrick", "wide", "21:51:10", "drift", fx="fire")
s3d("For the hundred and", "medium: figures moving forward along the deck", "deck", "medium", "21:51:30", fx="fire")
s3d("How do you get", "wide: the forward deck, lifeboats, orange light", "muster", "wide", "21:54:00", "crane", fx="fire", reveal=True)

# ---------------- 9:52 PM: Mayday ----------------
chap("On the bridge, a", 7, "Mayday", "9:52 PM")
s3d("picked up the radio", "medium: Andrea Fleytas at the radio desk", "radio", "medium", "21:52:00", fx="alarm", sfx=[["radio", 0.5, 0.4]],
    labels=[{"text": "Andrea Fleytas", "sub": "bridge officer, 23", "actor": "fleytas"}])
s3d("She did it without", "close: Fleytas on the radio", "radio", "close", "21:52:10", fx="alarm")
s3d("She was later criticized", "medium: the bridge in red light", "bridge", "medium", "21:52:20", "drift", fx="alarm")
s3d("Many think she was", "close: Fleytas, the handset at her ear", "radio", "close", "21:52:30", fx="alarm")
s3d("At around nine fifty", "close: a hand lifts a cover and presses the disconnect button", "esd", "close", "21:56:00", fx="alarm", sfx=[["click", 1.2, 0.45]])
s3d("It was meant to", "underwater: down the riser to the blowout preventer", "riser", "wide", "21:56:05", "crane", fx="gas")
s3d("Nothing happened.", "underwater: the blowout preventer, flow still pouring through", "bop", "medium", "21:56:10", fx="gas", reveal=True)
s3d("The blowout preventer, the", "close: the shear rams stall", "bop", "close", "21:56:20", fx="gas")
s3d("Investigators later found the", "close: the bent drill pipe off center between the blades", "bop", "close", "21:56:30", "drift")

# ---------------- 10:00 PM: off the rig ----------------
chap("On the deck, people", 8, "Off the rig", "10:00 PM")
s3d("Some were injured.", "medium: the crowd at the lifeboats in life vests", "muster", "medium", "21:58:00", fx="fire")
s3d("The lifeboats were lowered", "wide: a lifeboat swaying down toward the black water", "lifeboat", "wide", "22:00:00", "crane", fx="fire", sfx=[["creak", 0.5, 0.35]])
s3d("Others did not wait", "medium: the rail, a man looks down", "rail", "medium", "22:07:00", fx="fire")
s3d("Some fell sixty feet", "wide: the burning sea below the rig", "sea", "wide", "22:07:10", "drift", fx="fire")
s3d("Mike Williams was one", "medium: Williams at the rail", "rail", "medium", "22:08:00", fx="fire",
    labels=[{"text": "Mike Williams", "actor": "williams"}])
s3d("He reached the edge", "close: Williams looks down at the water", "rail", "close", "22:08:30", fx="fire", sfx=[["splash", 3.0, 0.45]])
s3d("He swam away from", "close: Williams swimming between burning patches", "sea", "close", "22:12:00", fx="fire")
s3d("The supply ship next", "aerial: the supply ship turns toward the fire", "rig", "aerial", "22:15:00", "drift", fx="fire")
s3d("Its crew pulled people", "medium: hands pull a man from the water", "sea", "medium", "22:20:00", "pull", fx="fire")
s3d("One hundred and fifteen", "aerial: the rig burning, the ship standing off", "rig", "aerial", "22:40:00", "pull", fx="fire")
sh("The Coast Guard arrived", "photo", "real US Coast Guard photo of the burning rig at night", "exact", None, False,
   img="@uscg-fire", style="full", credit="US Coast Guard (public domain)")
s3d("By then, the whole", "medium: fire across the whole deck", "deck", "medium", "22:45:00", "drift", fx="fire")

# ---------------- April 22: the sinking ----------------
s3d("The Deepwater Horizon burned", "aerial: grey dawn, fireboats spraying the rig", "rig", "aerial", "23:59:00", "drift", fx="fire")
s3d("On the morning of", "wide: the rig lists and slips under", "rigside", "wide", "23:59:30", "pull", fx="fire")
s3d("The well kept flowing", "underwater: the broken riser on the sea floor, oil pouring out", "bop", "wide", "23:59:40", "crane", fx="gas", reveal=True)
s3d("For eighty seven days", "underwater: the plume; the story clock runs from day 1 to day 87", "bop", "medium", "23:59:50", "drift", fx="gas")
s3d("Around four million barrels", "aerial: a dark slick spreading on the 3D sea", "sea", "wide", "23:59:55", "pull", fx="slick")
s3d("It reached the coasts", "aerial: the slick reaching the edge of the world", "rig", "aerial", "23:59:58", "pull", fx="slick")

# ---------------- What the well was saying ----------------
chap("So, what went wrong", 9, "What the well was saying")
s3d("Investigators from the government", "wide: the rig as a dark model, the investigation begins", "rigside", "wide", "21:00:00", "drift", fx="dark")
s3d("It was not one", "aerial: the rig rebuilt as a dark model floating in empty space", "rig", "aerial", "21:00:00", "drift", fx="dark")
s3d("The cement at the", "close: the cement band lights up, then dims", "well", "close", "21:00:05", fx="dark")
s3d("The test that might", "medium: the empty helideck lights up, then dims", "heli", "medium", "21:00:10", fx="dark")
s3d("The pressure test that", "close: the 1,400 on the screen lights up", "screen", "close", "21:00:15", fx="dark")
s3d("For forty minutes, the", "medium: the drill shack, screens glowing, chairs empty", "shack", "medium", "23:00:00", "drift", fx="dark")
s3d("And when the moment", "medium: the blowout preventer lights up, then dims", "bop", "medium", "21:00:25", fx="dark")
s3d("The well did not", "wide: up from the well to the rig in one line", "well", "wide", "21:00:30", "crane", fx="dark")
s3d("It warned them.", "close: the drill pipe gauge, still 1,400", "screen", "close", "21:00:35", "drift", fx="dark", reveal=True)
s3d("BP later pleaded guilty", "medium: the empty drill shack, the dial dims", "shack", "medium", "23:00:10", fx="dark")
s3d("In the end, the", "close: a single figure sits down at the console, seen from behind", "shack", "close", "21:00:40", "drift", fx="dark")

# ---------------- The eleven ----------------
s3d("Eleven men died on", "aerial: night, calm sea, the empty spot where the rig was, one light on the water", "sea", "wide", "23:59:59", "pull", fx="dark")
s3d("Jason Anderson, Aaron Dale", "aerial: the camera rises slowly over the empty water", "rig", "aerial", "23:59:59", "crane", fx="dark")
s3d("Their bodies were never", "aerial: hold on the water", "rig", "aerial", "23:59:59", "pull", fx="dark")

clock = [
    {"at": "At nine forty seven", "label": "9:47 PM", "sub": "April 20, 2010 · Gulf of Mexico"},
    {"at": "The Deepwater Horizon was", "label": "7:00 AM", "sub": "Mississippi Canyon 252"},
    {"at": "That morning, a team", "label": "11:15 AM", "sub": "Helideck"},
    {"at": "In the afternoon, the", "label": "5:00 PM", "sub": "Drill shack"},
    {"at": "But at around eight", "label": "~8:00 PM", "sub": "Test accepted"},
    {"at": "That evening there were", "label": "8:00 PM", "sub": "Visitors on board"},
    {"at": "At one minute past", "label": "9:01 PM", "sub": "Drill pipe pressure rising"},
    {"at": "At nine oh eight", "label": "9:08 PM", "sub": "Returns over the side"},
    {"at": "At nine thirty, the", "label": "9:30 PM", "sub": "Pumps stopped"},
    {"at": "At around nine forty", "label": "9:40 PM", "sub": "Mud on the drill floor"},
    {"at": "At nine forty five", "label": "9:45 PM", "sub": "Call to the toolpusher"},
    {"at": "At about nine forty", "label": "9:49 PM", "sub": "Explosion"},
    {"at": "On the bridge, a", "label": "9:52 PM", "sub": "Mayday"},
    {"at": "At around nine fifty", "label": "9:56 PM", "sub": "Emergency disconnect"},
    {"at": "On the deck, people", "label": "~10:00 PM", "sub": "Lifeboats"},
    {"at": "On the morning of", "label": "APRIL 22", "sub": "10:22 AM"},
    {"at": "For eighty seven days", "label": "DAY 87", "sub": "July 15, 2010 · well capped"},
    {"at": "Eleven men died on", "label": "TODAY", "sub": "Mississippi Canyon 252"},
]
music = [
    {"at": "At nine forty seven", "track": "tension"},
    {"at": "The Deepwater Horizon was", "track": "warm"},
    {"at": "That morning, a team", "track": "pulse"},
    {"at": "In the afternoon, the", "track": "dark"},
    {"at": "That evening there were", "track": "warm"},
    {"at": "At one minute past", "track": "tension"},
    {"at": "At around nine forty", "track": "rise"},
    {"at": "On the bridge, a", "track": "pulse"},
    {"at": "On the deck, people", "track": "dark"},
    {"at": "So, what went wrong", "track": "resolve"},
]
# This video's look (G12: >= 50% of slots differ from 001's)
look = {"accent": "orange", "paper": "slate", "chapter": "band", "ledger": "stamps", "number": "tag", "kinetic": "focus",
        "photo": "plate", "grade": "cool"}

S[0].pop("at")
cyc = ["whip", "push", "whipL", "zoom"]
k = 0
for i, s in enumerate(S):  # motivated transitions on about one shot in six, never on the first
    if "in" in s or i == 0:
        continue
    if i % 6 == 0:
        s["in"] = cyc[k % 4]
        k += 1
for i, s in enumerate(S):
    S[i] = {"id": f"s{i + 1:03d}", **s}
json.dump({"endcard": {"line": "Another disaster, minute by minute."}, "clock": clock, "music": music, "look": look, "shots": S},
          open(V + "/shots.json", "w"), indent=1)
print(len(S), "shots", sum(1 for s in S if s["kind"] == "scene3d"), "in 3D")
