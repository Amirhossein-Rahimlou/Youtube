# Generates videos/stories/001-gardner-heist/shots.json (Minute Zero Files 001 edit).
# Run: python videos/stories/001-gardner-heist/edit.py videos/stories/001-gardner-heist
import json, sys
V = sys.argv[1]
G = [  # ground floor
 {"id":"spanish","label":"Spanish Cloister","x":60,"y":160,"w":400,"h":470},
 {"id":"court","label":"Courtyard","x":520,"y":160,"w":560,"h":470},
 {"id":"blue","label":"Blue Room","x":1140,"y":40,"w":400,"h":260},
 {"id":"office","label":"Security office","x":1140,"y":340,"w":400,"h":180},
 {"id":"side","label":"Palace Rd entrance","x":1140,"y":560,"w":400,"h":150},
]
F2 = [
 {"id":"dutch","label":"Dutch Room","x":60,"y":40,"w":400,"h":350},
 {"id":"short","label":"Short Gallery","x":60,"y":430,"w":400,"h":200},
 {"id":"court","label":"Courtyard (open)","x":520,"y":160,"w":560,"h":470},
 {"id":"tapestry","label":"Tapestry Room","x":1140,"y":40,"w":400,"h":590},
 {"id":"stairs","label":"Stairs","x":520,"y":40,"w":220,"h":90},
]
F3 = [
 {"id":"titian","label":"Titian Room","x":60,"y":40,"w":400,"h":350},
 {"id":"court","label":"Courtyard (open)","x":520,"y":160,"w":560,"h":470},
 {"id":"gothic","label":"Gothic Room","x":1140,"y":40,"w":400,"h":590},
]
S = []
def sh(at, kind, shows, match=None, tin=None, reveal=False, **props):
    s = {"at": at, "kind": kind, "shows": shows, "props": props}
    if match: s["match"] = match
    if tin: s["in"] = tin
    if reveal: s["reveal"] = True
    S.append(s)
def ph(at, img, shows, match="exact", style="full", tin=None, reveal=False, **kw): sh(at, "photo", shows, match, tin, reveal, img="@" + img, style=style, **kw)
def cl(at, vid, shows, match="related", tin=None, **kw): sh(at, "clip", shows, match, tin, video="@" + vid, **kw)
def kin(at, lines, shows, tin=None, reveal=False, **kw): sh(at, "kinetic", shows, None, tin, reveal, lines=lines, **kw)
def num(at, value, shows, tin=None, reveal=False, **kw): sh(at, "number", shows, None, tin, reveal, value=value, **kw)
def plan(at, rooms, shows, tin=None, **kw): sh(at, "plan", shows, None, tin, False, rooms=rooms, **kw)
SET = "sets/gardner.json"  # 3D reconstruction of the palace (sets/gardner.py, docs/18)
def s3d(at, shows, story, cam, look=None, labels=None, tin=None, reveal=False, **kw):
    """3D reconstruction shot. story = [from, to] story time shown over the shot; every cam is unique (G13c)."""
    sh(at, "scene3d", shows, "own", tin, reveal, set=SET, story=story, cam=cam, look=look or {"xray": True}, labels=labels or [], **kw)
def C(pos, at, pos2=None, at2=None, lens=30, fstop=11):
    return {"from": {"pos": pos, "at": at}, "to": {"pos": pos2 or pos, "at": at2 or at}, "lens": lens, "fstop": fstop}
def chap(at, n, title, sub=None): sh(at, "chapter", f"chapter {n}: {title}", None, "dip", False, n=n, title=title, **({"sub": sub} if sub else {}))
def dock(at, lines, shows, stamp=None, **kw): sh(at, "docket", shows, None, None, False, lines=lines, **({"stamp": stamp} if stamp else {}), **kw)

# ---------------- Cold open ----------------
cl("At one twenty", "v-night-street", "Boston street at night, 1:24 AM", kicker="Boston")
cl("a security guard", "v-intercom", "a finger presses a door buzzer")
cl("let two police officers", "v-police-lights", "police lights at night")
ph("into a museum", "gardner-palace-road", "the Isabella Stewart Gardner Museum")
kin("They were not police", ["They were *not*", "police officers."], "they were not police")
ph("Eighty one minutes later", "dutch-room", "empty frames in the Dutch Room", tin="flash")
num("thirteen works of art", 13, "13 works", label="works of art", tone="text")
num("worth around five hundred", 500, "about $500 million", prefix="$", suffix="M", label="estimated value", reveal=True, tin="zoom")
ph("A Rembrandt.", "storm-galilee", "Rembrandt, The Storm on the Sea of Galilee", style="print", title="Rembrandt")
ph("A Vermeer.", "concert", "Vermeer, The Concert", style="print", title="Vermeer", rot=2)
ph("A Manet.", "chez-tortoni", "Manet, Chez Tortoni", style="print", title="Manet")
ph("Five drawings by Degas", "degas", "Degas works on paper", style="print", title="Degas", rot=2)
num("Thirty five years later", 35, "35 years", suffix=" years", label="since the theft", tone="text")
kin("not one of them", ["Not *one*", "has been found."], "none recovered")
num("The reward is ten", 10, "$10 million reward", prefix="$", suffix="M", label="reward", tone="marker")
ph("And the empty frames", "frames-empty", "empty frames still on the walls", focus=[0.5, 0.45], move="out")
ph("exactly where the paintings", "dutch-hist", "the Dutch Room when the paintings still hung", focus=[0.32, 0.4], move="in")
s3d("This is the night", "3D establishing orbit of the palace at night", ["00:20:00", "00:30:00"], {"orbit": {"center": [16, 23, 4], "radius": 70, "height": 42, "deg": [-120, -75]}, "lens": 30, "fstop": 11}, {"xray": True, "ghost_exterior": True}, [{"text": "Isabella Stewart Gardner Museum", "sub": "Boston · March 18, 1990", "at": [16, 23, 23]}])
kin("minute by minute", ["_Minute_", "by minute."], "minute by minute", tin="push")
kin("three things about that", ["3 things", "that still make", "*no sense.*"], "three open questions")
# ---------------- Ch1 ----------------
chap("To understand why", 1, "The museum that could not change")
ph("meet the woman who", "isabella-portrait", "Isabella Stewart Gardner", tag="Isabella Stewart Gardner")
ph("Isabella Stewart Gardner was", "isabella-photo", "Isabella Stewart Gardner, photographed", style="print", focus=[0.5, 0.3])
cl("lot of money", "v-paint-detail", "old master painting detail", match="generic")
sh("In eighteen ninety two", "timeline", "1892 Paris auction to 1903 opening", None, None, False, title="Fenway Court",
   events=[{"year": "1892", "label": "Buys The Concert, Paris"}, {"year": "1903", "label": "Museum opens"}, {"year": "1924", "label": "Isabella dies"}])
ph("bought a small Vermeer", "concert-detail", "The Concert, detail", focus=[0.5, 0.5])
cl("Boston's gossip pages", "v-newspaper", "newspaper printing", match="generic")
kin("walked a lion cub", ["A lion cub", "on a _leash._"], "the lion cub story (anecdote)")
ph("She spent most", "storm-detail", "a Rembrandt she bought, detail", focus=[0.4, 0.5])
ph("Her agent in Europe", "berenson", "Bernard Berenson", tag="Bernard Berenson")
ph("Together they bought", "titian-europa", "Titian, The Rape of Europa", style="print")
ph("works almost nobody", "lady-gentleman", "Rembrandt, A Lady and Gentleman in Black", style="print", rot=2)
ph("She built a Venetian", "gardner-courtyard", "the museum courtyard", tag="Fenway Court")
ph("It opened in nineteen", "gardner-exterior", "the museum building")
ph("She arranged every painting", "dutch-1900", "the Dutch Room as she arranged it", focus=[0.3, 0.5])
dock("When she died in", ["LAST WILL OF ISABELLA STEWART GARDNER", "The collection shall be kept", "as I arranged it.", "If changed: sell everything,", "proceeds to Harvard College."], "the will's rule (paraphrased)", stamp="NOTHING CHANGES")
kin("If the trustees changed", ["Change it,", "and *Harvard* gets it all."], "the Harvard clause")
kin("Hold on to that", ["Hold on to", "_that rule._"], "open loop")
ph("It is why, today", "dutch-today", "the Dutch Room today", tin="whip")
kin("By nineteen ninety", ["Two guards.", "One _alarm button._"], "1990 night security")
cl("young part time staff", "v-museum-dark", "a dark museum gallery at night")
num("the overnight shift had", 2, "two guards", label="guards on the night shift", tone="text")
kin("One of them was", ["Rick Abath,", "23."], "the guard, Rick Abath")
cl("a musician working nights", "v-flashlight", "a flashlight in a dark corridor")
s3d("There was one alarm", "3D detail: the security desk and its alarm button", ["00:40:00", "00:41:00"], C([27, -6, 7], [20.5, 5.6, 1.0], [25, -3, 5.5], [20.5, 5.4, 1.0], lens=55, fstop=4), {"xray": True, "exterior": False, "levels": ["f1"], "cut": 2.4, "highlight": ["deskhall"]}, [{"text": "Alarm button", "sub": "the only line to police", "at": [21.4, 6.0, 1.3]}])
# ---------------- Ch2 ----------------
chap("It was Saint Patrick's", 2, "The night")
cl("The streets were full", "v-night-street", "Boston streets at night")
s3d("Around twelve thirty", "3D high wide: the hatchback rolls up Palace Road and stops", ["00:24:30", "00:30:00"], C([-60, -45, 34], [-20, -8, 0], [-48, -50, 30], [-12, -8, 0], lens=35), {"xray": False}, [{"text": "Palace Road", "sub": "12:30 AM", "at": [-30, -9, 0.2]}])
s3d("noticed a hatchback parked", "3D street level: hatchback parked on Palace Road", ["00:29:00", "00:33:00"], C([-26, -22, 2.2], [-9, -7.5, 1.0], [-20, -22, 2.0], [-9, -7.5, 1.0], lens=40, fstop=4), {"xray": False}, [{"text": "Hatchback", "sub": "about 100 ft from the side door", "at": [-8.9, -7.5, 1.6]}])
kin("Two men sat inside", ["Two men.", "Police *uniforms.*"], "two men in uniform")
s3d("Inside, Abath made", "3D cutaway: a guard on rounds through the dark first floor", ["01:00:00", "01:12:00"], C([-14, 58, 30], [16, 30, 0], [-8, 62, 26], [18, 28, 0], lens=30), {"xray": True, "exterior": False, "levels": ["f1"], "cut": 2.8}, [{"text": "Guard on patrol", "actor": "hestand"}])
s3d("he opened the museum's", "3D: the guard walks to the side door and back", ["00:54:30", "00:56:30"], C([14, -9, 5], [21.6, 1.5, 1.2], [17, -7, 4], [21.6, 1.0, 1.2], lens=45, fstop=5.6), {"xray": True, "ghost_exterior": True, "highlight": ["deskhall"]}, [{"text": "Side door", "sub": "opened, then shut", "at": [21.6, 0, 2.4]}])
cl("He later said", "v-door-night", "a door opening at night")
kin("Remember that door", ["Remember", "_that door._"], "open loop two")
cl("At one twenty four", "v-intercom", "the buzzer at 1:24 AM", reveal=True)
s3d("Two men in police", "3D: two men at the side entrance, 1:24 AM", ["01:21:00", "01:24:00"], C([30, -16, 3.0], [21.6, -1.5, 1.4], [27, -11, 2.4], [21.6, -1, 1.4], lens=35, fstop=4), {"xray": False}, [{"text": "Two \"officers\"", "actor": "thiefA"}])
cl("Through the intercom", "v-police-lights", "police lights, a claimed disturbance")
kin("The rule was clear", ["Nobody gets in", "_at night._"], "the night rule")
kin("Not even the police", ["Not even", "the *police.*"], "not even police")
cl("Abath pressed the button", "v-intercom", "a finger presses the buzzer")
s3d("The door opened", "3D from the desk: the side door opens", ["01:23:40", "01:24:20"], C([22.9, 10.5, 1.75], [21.6, 0.2, 1.2], [22.8, 9.6, 1.7], [21.6, 0.2, 1.2], lens=30, fstop=2.8), {"xray": False, "exterior": False, "levels": ["f1"]}, [], tin="flash", reveal=True)
# ---------------- Ch3 ----------------
chap("The two officers walked", 3, "Gentlemen, this is a robbery")
s3d("walked up to the", "3D cutaway: they walk in to the security desk", ["01:24:00", "01:25:30"], C([4, -14, 14], [20, 4, 0.5], [8, -12, 11], [20, 5, 0.5], lens=32), {"xray": True, "exterior": False, "levels": ["f1"], "cut": 2.6, "highlight": ["deskhall"]}, [{"text": "Guard at the desk", "actor": "abath"}])
kin("he seemed familiar", ["\"You look", "*familiar.*\""], "the warrant pretext")
kin("There might be a", ["A _warrant_", "for your arrest."], "the warrant line")
s3d("Could he step out", "3D top-down: the guard steps away from the alarm", ["01:25:30", "01:28:00"], C([20.5, 2, 16], [20.5, 5.5, 0], [20.5, 3, 13], [20.5, 5.5, 0], lens=35, fstop=8), {"xray": True, "exterior": False, "levels": ["f1"], "cut": 2.2, "highlight": ["deskhall"]}, [{"text": "Away from the button", "actor": "abath"}])
kin("Away from the only", ["Away from the", "_only_ alarm."], "away from the alarm", reveal=True)
s3d("They pushed him against", "3D close: the guard pushed to the wall beside the desk", ["01:25:50", "01:27:00"], C([22.8, 8.5, 3.4], [20.1, 2.6, 1.0], [22.6, 7.6, 3.0], [20.1, 2.6, 1.0], lens=28, fstop=4), {"xray": True, "exterior": False, "levels": ["f1"], "cut": 2.4, "highlight": ["deskhall"]}, [{"text": "Rick Abath", "sub": "guard, 23", "actor": "abath"}])
cl("Then they asked him", "v-flashlight", "the second guard is called")
s3d("When Randy Hestand walked", "3D cutaway: the second guard walks to the desk", ["01:20:00", "01:28:30"], C([44, 16, 18], [18, 8, 0], [40, 6, 15], [19, 6, 0], lens=32), {"xray": True, "exterior": False, "levels": ["f1"], "cut": 2.4, "highlight": ["eastcloister", "deskhall"]}, [{"text": "Second guard", "actor": "hestand"}])
cl("they handcuffed him too", "v-basement", "the basement where both guards were cuffed")
kin("According to the guards", ["One of them", "said a _line._"], "the line is coming")
kin("Gentlemen, this is a", ["\"Gentlemen,", "this is a", "_robbery._\""], "the line, as the guards recalled it", reveal=True, every=6)
cl("They wrapped duct tape", "v-basement", "basement pipes the guards were cuffed to")
s3d("They walked them down", "3D: guards taken to two places in the basement", ["01:28:00", "01:36:00"], C([40, -14, 6], [22, 6, -3.0], [36, -6, 3], [22, 7, -3.0], lens=30, fstop=8), {"xray": True, "exterior": False, "levels": ["b", "f1"], "cut": 1.2, "highlight": ["bpipe", "bshop"]}, [{"text": "Steam pipe", "room": "bpipe"}, {"text": "Workbench", "room": "bshop"}])
s3d("chained them to pipes", "3D detail: the steam pipe in the basement", ["01:33:00", "01:34:00"], C([27.5, 10.5, 0.6], [22, 3.4, -2.7], [26.5, 10.0, 0.3], [22, 3.4, -2.7], lens=32, fstop=4), {"xray": True, "cut": 2.0, "exterior": False, "levels": ["b"], "highlight": ["bpipe"]}, [{"text": "Steam pipe", "sub": "first guard", "at": [22, 3.0, -2.6]}])
num("Now the thieves had", 0, "zero alarms", label="alarms triggered", tone="red")
kin("Nobody outside knew", ["Nobody outside", "_knew._"], "no one knew")
plan("The museum did have", F2, "motion sensors in every gallery", marks=[{"x": 400, "y": 100, "label": "SENSOR"}, {"x": 400, "y": 470, "label": "SENSOR"}, {"x": 1480, "y": 100, "label": "SENSOR"}], floor="2nd floor", sensor="SENSORS")
kin("But they did record", ["They could not call.", "They could _record._"], "the log")
num("Every room the thieves", 1990, "every room, every minute", label="motion log, March 18", tone="text", year=True)
# ---------------- Ch4 ----------------
chap("At one forty eight", 4, "The Dutch Room")
s3d("a sensor on the", "3D cutaway: motion in the Dutch Room at 1:48", ["01:45:00", "01:49:00"], C([38, -14, 36], [11, 10, 5], [30, -18, 30], [9, 8, 5], lens=28), {"xray": True, "exterior": False, "levels": ["f2"], "cut": 2.6, "highlight": ["dutchroom"]}, [{"text": "Dutch Room", "sub": "motion 1:48 AM", "room": "dutchroom"}])
ph("On the wall hung", "storm-galilee", "The Storm on the Sea of Galilee", tag="Rembrandt, 1633")
ph("painted by Rembrandt in", "rembrandt-face", "Rembrandt, self-portrait", style="print")
ph("It is the only", "storm-wave", "the wave, detail", focus=[0.35, 0.3], move="in")
ph("A tiny boat, a", "storm-detail", "the boat and the crew, detail", focus=[0.4, 0.35], move="out")
kin("and Rembrandt himself looking", ["Rembrandt painted", "_himself_ into the boat."], "Rembrandt's self-portrait in the boat")
s3d("The thieves pulled it", "3D detail: the Rembrandt frame on the Dutch Room wall", ["01:52:00", "01:58:00"], C([6, 5, 7.4], [0.2, 6.8, 7.3], [5, 6.2, 7.3], [0.2, 6.8, 7.3], lens=50, fstop=2.8), {"xray": False, "exterior": False, "levels": ["f2"], "highlight": ["dutchroom"]}, [{"text": "The Storm on the Sea of Galilee", "sub": "cut from its frame", "at": [0.2, 6.8, 8.3]}], reveal=True)
cl("instead of carrying the", "v-knife-cut", "a blade cutting")
ph("Next to it, they", "dutch-room", "the second Rembrandt's frame", focus=[0.7, 0.45], move="in")
ph("A Lady and Gentleman in", "lady-gentleman", "A Lady and Gentleman in Black", tag="Rembrandt, 1633")
ph("Then they took The", "concert", "The Concert, Vermeer", tag="Vermeer")
ph("The Vermeer that Isabella", "concert-frame", "the empty frame of The Concert", focus=[0.5, 0.5], move="in")
ph("There are fewer than", "vermeer-other", "another Vermeer, for scale of rarity", match="related", style="print")
num("This one alone may", 1, "most valuable stolen painting", prefix="#", label="most valuable stolen painting", tone="marker", reveal=True)
ph("They also took a", "flinck", "Flinck, Landscape with an Obelisk", style="print")
ph("A Rembrandt self portrait", "rembrandt-etching", "the stamp-sized Rembrandt etching", style="print", rot=2)
ph("And a bronze Chinese", "gu", "Shang bronze gu", style="print")
# ---------------- Ch5 ----------------
chap("Then the sensors tracked", 5, "The Short Gallery")
s3d("down the hall to", "3D: one man crosses to the Short Gallery at 1:51", ["01:49:30", "01:51:30"], C([-12, 30, 26], [18, 34, 5], [-10, 38, 22], [20, 38, 5], lens=30), {"xray": True, "exterior": False, "levels": ["f2"], "cut": 2.4, "highlight": ["shortgallery", "dutchroom"]}, [{"text": "Short Gallery", "sub": "motion 1:51 AM", "room": "shortgallery"}, {"text": "Thief 2", "actor": "thiefB"}])
ph("Here, they took five", "degas", "Degas works on paper", tag="Edgar Degas")
kin("Pencil and ink", ["Pencil.", "Ink.", "Wash."], "small works on paper", every=6)
kin("Worth far less", ["Worth far less", "than the *Rembrandts.*"], "lesser value")
ph("And then they tried", "eagle-finial", "Napoleonic flag eagle finial", match="related", tin="whip")
s3d("They worked at the", "3D detail: the flag case in the Short Gallery", ["01:58:00", "02:04:00"], C([27, 39, 7.6], [19.6, 35.6, 7.0], [26, 41, 7.4], [19.6, 35.6, 7.0], lens=60, fstop=3.5), {"xray": True, "exterior": False, "levels": ["f2"], "highlight": ["shortgallery"]}, [{"text": "Flag case", "sub": "screws left in a sand bucket", "at": [19.6, 35.6, 7.6]}])
ph("So they took the", "eagle-2", "a Napoleonic flag eagle", match="related", style="print")
kin("Think about that", ["Think about _that._"], "pause")
kin("They had already cut", ["Two Rembrandts down.", "Time for a _flagpole?_"], "the odd choice", reveal=True)
ph("And they spent their", "eagle-3", "the bronze eagle finial, close", style="print")
plan("Upstairs, on the third", F3, "third floor, Titian Room", active=["titian"], floor="3rd floor", title="Titian Room", sensor="NO MOTION")
ph("Many experts call it", "titian-europa", "Titian, The Rape of Europa", tag="Titian")
kin("The thieves never went", ["They never", "went *up.*"], "never went upstairs")
# ---------------- Ch6 ----------------
chap("There is one more", 6, "Two trips to the car")
s3d("Downstairs in the Blue", "3D: the Blue Room on the first floor", ["02:20:00", "02:21:00"], C([44, 30, 10], [18, 42, 1.5], [42, 34, 8], [18, 42, 1.5], lens=40, fstop=5.6), {"xray": True, "exterior": False, "levels": ["f1"], "cut": 3.0, "highlight": ["blueroom"]}, [{"text": "Blue Room", "sub": "Manet, Chez Tortoni", "room": "blueroom"}])
ph("A man in a", "chez-tortoni", "Manet, Chez Tortoni", tag="Manet")
s3d("It was taken that", "3D detail: the Manet's empty place on the Blue Room wall", ["02:30:00", "02:31:00"], C([16.4, 41, 2.0], [18.9, 46.0, 1.55], [17.8, 41.6, 1.9], [18.9, 46.0, 1.55], lens=60, fstop=2.8), {"xray": False, "exterior": False, "levels": ["f1"], "highlight": ["blueroom"]}, [{"text": "Chez Tortoni", "sub": "Manet · taken", "at": [18.9, 46.0, 1.9]}])
plan("But the motion sensor", G, "Blue Room, no motion logged", floor="Ground floor", title="Blue Room", sensor="NO MOTION LOGGED", marks=[{"x": 1340, "y": 170, "label": "0 ENTRIES"}])
kin("The only footsteps it", ["Only the", "_guard's_ footsteps."], "only the guard's rounds", reveal=True)
s3d("And Manet's empty frame", "3D detail: the empty Manet frame in the security director's office", ["02:38:00", "02:41:00"], C([35.5, 9.5, 3.6], [30.3, 5.6, 0.6], [34.5, 10.5, 3.2], [30.3, 5.6, 0.6], lens=70, fstop=2.8), {"xray": True, "exterior": False, "levels": ["f1"], "cut": 2.4, "highlight": ["secoffice"]}, [{"text": "Empty frame", "sub": "Manet's, far from its room", "at": [30.3, 5.6, 0.9]}])
ph("It turned up in", "frames-empty", "an empty frame", match="related")
s3d("The thieves also went", "3D: the security office, tape recorder and printer", ["02:37:00", "02:40:00"], C([36, 10, 12], [27.9, 2, 0.5], [34, 4, 10], [27.9, 2, 0.5], lens=35), {"xray": True, "exterior": False, "levels": ["f1"], "cut": 2.4, "highlight": ["secoffice"]}, [{"text": "Tape recorder", "sub": "tape taken", "at": [27.9, 2.0, 1.4]}, {"text": "Thief 2", "actor": "thiefB"}])
kin("They took the printouts", ["They took", "the _printouts._"], "motion log printouts")
kin("They did not know", ["The data was", "still on the *computer.*"], "the log survived", reveal=True)
s3d("At two forty, the", "3D: first trip out the side door, 2:40", ["02:38:30", "02:41:00"], C([6, -30, 12], [21.6, -2, 1], [10, -28, 9], [19, -5, 1], lens=35), {"xray": True, "ghost_exterior": True}, [{"text": "2:40 AM", "sub": "door opens", "at": [21.6, 0, 2.6]}])
s3d("At two forty five", "3D: second trip, then the car leaves", ["02:43:00", "02:47:00"], C([60, -40, 30], [20, -6, 0], [40, -50, 22], [30, -8, 0], lens=26), {"xray": True, "ghost_exterior": True}, [{"text": "2:45 AM", "sub": "door opens again", "at": [21.6, 0, 2.6]}, {"text": "Hatchback", "at": [18.1, -7.5, 1.5]}])
cl("Two trips to the", "v-car-night", "car at night")
num("Eighty one minutes after", 81, "81 minutes", suffix=" min", label="inside the museum", tone="marker", reveal=True)
s3d("the two men drove", "3D street level: the hatchback drives away", ["02:46:00", "02:47:10"], C([44, -16, 1.3], [24, -7.5, 1.0], [44, -16, 1.3], [80, -7.5, 1.0], lens=35, fstop=4), {"xray": False}, [])
s3d("Behind them, two guards", "3D: car gone, the guards still chained in the basement", ["02:47:00", "02:58:00"], C([50, 50, 40], [22, 8, -3], [56, 30, 30], [22, 6, -3], lens=30), {"xray": True, "exterior": False, "levels": ["b", "f1"], "cut": 1.0, "highlight": ["bpipe", "bshop"]}, [{"text": "Guard 1", "actor": "abath"}, {"text": "Guard 2", "actor": "hestand"}])
# ---------------- Ch7 ----------------
chap("The guards sat there", 7, "The morning")
cl("In the morning, the", "v-morning-boston", "morning in the city")
ph("Nobody answered the door", "gardner-palace-road", "the Palace Road entrance")
cl("When police finally went", "v-police-lights", "police arrive")
ph("Then they found the", "dutch-today", "the empty frames", tin="flash", reveal=True)
num("Thirteen works were gone", 13, "13 works", label="works gone", tone="red")
num("The value was put", 500, "$500 million", prefix="$", suffix="M", label="estimated value", tone="marker")
kin("It is still called", ["The largest theft", "of _private property._"], "largest property theft")
ph("The FBI took the", "fbi-seal", "FBI seal", match="exact", style="full")
sh("Agents chased tips across", "map", "tips across the US", None, None, False, focus=["MA", "CT", "PA", "NY"], label="Tips", pins=[{"lon": -71.06, "lat": 42.36, "label": "BOSTON"}])
cl("They looked at Boston", "v-flashlight", "searching")
ph("and at the guard", "gardner-door", "the museum door", match="exact")
kin("Abath was questioned for", ["\"A terrible mistake,", "not a *deal.*\""], "Abath's position")
kin("He was never charged", ["Never", "_charged._"], "never charged")
# 1994 letter
dock("In nineteen ninety four", ["TO: MUSEUM DIRECTOR, 1994", "Offer: return of the art", "Price: $2,600,000", "Condition: immunity", "Signal: a coded line in the Boston Globe"], "the 1994 anonymous letter (our summary)", stamp="ANONYMOUS")
cl("The writer offered to", "v-letter", "an anonymous letter")
cl("asked the Boston Globe", "v-newspaper", "newspaper presses")
kin("The Globe printed it", ["The Globe", "_printed it._"], "the code was printed")
cl("Then a second letter", "v-letter", "a second letter: the writer backs out")
kin("He was never heard", ["Never heard", "from _again._"], "silence")
cl("In nineteen ninety seven", "v-warehouse", "warehouse at night")
cl("Someone showed him a", "v-flashlight", "a canvas by flashlight")
ph("said it was the", "storm-galilee", "the Storm, as claimed", match="exact", style="print")
kin("Paint chips were tested", ["Paint chips:", "_not_ Rembrandt."], "the test")
num("In twenty seventeen, the", 10, "reward doubled to $10M", prefix="$", suffix="M", from_=5, label="reward, 2017", tone="marker")
cl("The phones rang", "v-phone-ring", "a phone ringing")
kin("The paintings did not", ["The paintings", "did not *come back.*"], "nothing returned")
# ---------------- Ch8 ----------------
chap("On the twenty third", 8, "What the FBI says now")
ph("the FBI made a", "fbi-poster", "the FBI reward poster")
kin("It said it believed", ["\"A high degree", "of _confidence.\"_"], "FBI 2013 statement")
sh("It said the thieves", "map", "New England and Mid-Atlantic", None, None, False, focus=["MA", "CT", "RI", "PA", "NJ", "NY"], label="New England / Mid-Atlantic")
sh("It said the art", "map", "Connecticut to Philadelphia", None, None, False, route=[{"lon": -71.06, "lat": 42.36}, {"lon": -72.68, "lat": 41.76}, {"lon": -75.16, "lat": 39.95}],
   pins=[{"lon": -71.06, "lat": 42.36, "label": "BOSTON"}, {"lon": -72.68, "lat": 41.76, "label": "CONNECTICUT"}, {"lon": -75.16, "lat": 39.95, "label": "PHILADELPHIA"}], routeLabel="The art's path (FBI)")
kin("But the FBI named", ["They named", "_no one._"], "no names", reveal=True)
kin("And it said the", ["The suspects?", "*Dead.*"], "suspects dead")
dock("One name did come", ["UNITED STATES v. ROBERT GENTILE", "D. Conn., 2012-2015", "Search of home, Manchester CT", "Found: list of stolen Gardner works", "with prices next to them"], "court-record summary", stamp="NO ART FOUND")
ph("Agents searched his house", "fbi-poster2", "FBI poster of the stolen works", style="print")
kin("He denied knowing anything", ["He denied", "_everything._"], "denial")
num("He died in twenty", 2021, "Gentile died 2021", label="Gentile dies", tone="text", from_=1990, year=True)
kin("That is a lead", ["A lead.", "Not an _answer._"], "lead not answer")
num("Nobody has ever been", 0, "zero charged", label="people charged with the theft", tone="text", reveal=True)
# ---------------- Ch9 ----------------
chap("So where does", 9, "The empty frames")
ph("leave us", "dutch-room", "the Dutch Room today")
kin("Three questions from that", ["3 questions.", "_No answers._"], "the three questions")
kin("One. Why did professional", ["1.", "Degas and a flagpole.", "*Not the Titian.*"], "question one", every=5)
ph("spend their time on Degas", "degas", "the Degas sketches", style="print")
ph("walk past a Titian", "titian-europa", "the Titian they skipped")
kin("Two. How did a", ["2.", "A painting left a room", "*nobody entered.*"], "question two", every=5)
s3d("how did its frame", "3D: from the Blue Room to the security office, the open question", ["02:20:00", "02:40:00"], {"orbit": {"center": [20, 24, 0], "radius": 34, "height": 26, "deg": [20, 70]}, "lens": 30, "fstop": 11}, {"xray": True, "exterior": False, "levels": ["f1"], "cut": 2.6, "highlight": ["blueroom", "secoffice"]}, [{"text": "Blue Room", "sub": "no motion logged", "room": "blueroom"}, {"text": "Security office", "sub": "the empty frame", "room": "secoffice"}])
kin("Three. Why did the", ["3.", "Why was the side door", "*opened earlier?*"], "question three", every=5)
s3d("earlier that same night", "3D low orbit: the side door before 1:24 AM", ["00:54:00", "00:57:00"], {"orbit": {"center": [21.6, 0, 1.2], "radius": 11, "height": 2.4, "deg": [-150, -100]}, "lens": 28, "fstop": 4}, {"xray": False, "highlight": ["deskhall"]}, [{"text": "Side door", "sub": "about 1:00 AM", "at": [21.6, 0, 2.5]}])
num("The museum's reward is", 10, "$10 million reward", prefix="$", suffix="M", label="reward, still open", tone="marker")
ph("for information that leads", "gardner-courtyard", "the museum courtyard")
ph("And because of Isabella's", "isabella-portrait", "Isabella", style="print")
ph("Her collection still stands", "dutch-1900", "the arranged Dutch Room", focus=[0.5, 0.5], move="out")
ph("exactly as she arranged", "isabella-photo", "Isabella Stewart Gardner", focus=[0.5, 0.3], move="in")
ph("Only now, in the", "frames-empty", "empty frames in the middle of it", focus=[0.5, 0.45], move="in")
kin("They are not a", ["Not a", "_memorial._"], "not a memorial")
kin("They are waiting", ["They are", "*waiting.*"], "they are waiting", reveal=True)

for s in S:  # from_ -> from (python keyword)
    if "from_" in s["props"]: s["props"]["from"] = s["props"].pop("from_")
clock = [
 {"at": "At one twenty", "label": "1:24 AM", "sub": "March 18, 1990 · Boston"},
 {"at": "Thirty five years later", "label": "TODAY", "sub": "35 years later"},
 {"at": "In eighteen ninety two", "label": "1892", "sub": "Paris"},
 {"at": "She built a Venetian", "label": "1903", "sub": "Fenway Court, Boston"},
 {"at": "By nineteen ninety", "label": "MARCH 17, 1990", "sub": "Night shift"},
 {"at": "Around twelve thirty", "label": "12:30 AM", "sub": "Palace Road"},
 {"at": "Inside, Abath made", "label": "~1:00 AM", "sub": "Guard's rounds"},
 {"at": "At one twenty four", "label": "1:24 AM", "sub": "Side entrance"},
 {"at": "walked up to the", "label": "1:25 AM", "sub": "Security desk"},
 {"at": "Now the thieves had", "label": "~1:30 AM", "sub": "Museum unguarded"},
 {"at": "a sensor on the", "label": "1:48 AM", "sub": "Dutch Room · 2nd floor"},
 {"at": "down the hall to", "label": "~1:51 AM", "sub": "Short Gallery"},
 {"at": "Downstairs in the Blue", "label": "~2:00 AM", "sub": "Blue Room · ground floor"},
 {"at": "At two forty, the", "label": "2:40 AM", "sub": "Side door opens"},
 {"at": "At two forty five", "label": "2:45 AM", "sub": "Side door opens again"},
 {"at": "In the morning, the", "label": "~8:00 AM", "sub": "Day shift arrives"},
 {"at": "In nineteen ninety four", "label": "1994", "sub": "Anonymous letter"},
 {"at": "In nineteen ninety seven", "label": "1997", "sub": "A warehouse, at night"},
 {"at": "In twenty seventeen, the", "label": "2017", "sub": "Reward doubled"},
 {"at": "the FBI made a", "label": "MARCH 18, 2013", "sub": "FBI announcement"},
 {"at": "So where does that", "label": "TODAY", "sub": "Dutch Room"},
]
music = [
 {"at": "At one twenty", "track": "tension", "gain": 0.45},
 {"at": "To understand why", "track": "warm", "gain": 0.4},
 {"at": "It was Saint Patrick's", "track": "pulse", "gain": 0.45},
 {"at": "The two officers walked", "track": "dark", "gain": 0.45},
 {"at": "At one forty eight", "track": "tension", "gain": 0.45},
 {"at": "There is one more", "track": "dark", "gain": 0.45},
 {"at": "The guards sat there", "track": "pulse", "gain": 0.4},
 {"at": "On the twenty third", "track": "rise", "gain": 0.4},
 {"at": "So where does that", "track": "resolve", "gain": 0.45},
]
S[0].pop("at")
uses = {}
for s in S:  # every clip use gets its own asset id (own start offset in assets.json)
    if s["kind"] == "clip":
        b = s["props"]["video"][1:]
        uses[b] = uses.get(b, 0) + 1
        s["props"]["video"] = f"@{b}-{uses[b]}"
json.dump(uses, open(V + "/build/clip-uses.json", "w")) if __import__("os").path.isdir(V + "/build") else None
SRC = {"number": "sources.md", "docket": "sources.md", "timeline": "sources.md", "map": "sources.md (FBI 2013)", "headline": "sources.md", "ledger": "sources.md", "bars": "sources.md", "line": "sources.md"}
for s in S:
    if s["kind"] in SRC: s["src"] = SRC[s["kind"]]
# Motivated transitions on ~20% of shots: reveals get zoom, kinetic gets push, the rest rotate whip/flash.
cyc = ["whip", "push", "whipL", "zoom"]
k = 0
for i, s in enumerate(S):
    if "in" in s or i == 0: continue
    if s.get("reveal") and s["kind"] in ("number", "photo"): s["in"] = "zoom"
    elif i % 5 == 0: s["in"] = cyc[k % 4]; k += 1
for i, s in enumerate(S): s["id"] = f"s{i + 1:03d}"; S[i] = {"id": s.pop("id"), **s}
json.dump({"endcard": {"line": "Another case, minute by minute."}, "clock": clock, "music": music, "shots": S}, open(V + "/shots.json", "w"), indent=1)
print(len(S), "shots")
