"""Procedural SVG environment scenes and looping nature-effect previews.

These are reusable vector previews, not a final composited MP4 renderer.
"""
from __future__ import annotations

EFFECTS = {
    "day": {"label_bn": "দিনের আলো", "duration_ms": 12000, "loop": True},
    "night": {"label_bn": "রাতের আকাশ", "duration_ms": 16000, "loop": True},
    "rain": {"label_bn": "বৃষ্টি", "duration_ms": 900, "loop": True},
    "storm": {"label_bn": "ঝড় ও বিদ্যুৎ", "duration_ms": 1400, "loop": True},
    "water": {"label_bn": "পানির ঢেউ", "duration_ms": 1800, "loop": True},
    "birds": {"label_bn": "উড়ন্ত পাখি", "duration_ms": 1200, "loop": True},
    "animals": {"label_bn": "হাঁস ও গরু", "duration_ms": 2600, "loop": True},
    "trees": {"label_bn": "গাছ ও পাতার দোল", "duration_ms": 2200, "loop": True},
    "fire": {"label_bn": "আগুন ও ধোঁয়া", "duration_ms": 700, "loop": True},
    "market": {"label_bn": "গ্রামের বাজার", "duration_ms": 6000, "loop": True},
    "house": {"label_bn": "গ্রামের বাড়ি", "duration_ms": 8000, "loop": True},
    "school": {"label_bn": "গ্রামের স্কুল", "duration_ms": 8000, "loop": True},
    "field": {"label_bn": "ধানের মাঠ", "duration_ms": 9000, "loop": True},
    "road": {"label_bn": "গ্রামের রাস্তা", "duration_ms": 7000, "loop": True},
    "kitchen": {"label_bn": "গ্রামের রান্নাঘর", "duration_ms": 8000, "loop": True},
    "shop": {"label_bn": "ছোট দোকান", "duration_ms": 7000, "loop": True},
    "forest": {"label_bn": "বাঁশঝাড় ও বন", "duration_ms": 10000, "loop": True},
    "courtyard": {"label_bn": "বাড়ির উঠান", "duration_ms": 8000, "loop": True},
    "farm": {"label_bn": "ফসলের ক্ষেত", "duration_ms": 9000, "loop": True},
    "bridge": {"label_bn": "গ্রামের সেতু", "duration_ms": 9000, "loop": True},
}

CSS = """
.env-cloud{animation:cloudDrift 18s ease-in-out infinite alternate;transform-box:fill-box}
.env-cloud.c2{animation-duration:23s;animation-direction:alternate-reverse}
.env-leaf{transform-box:fill-box;transform-origin:bottom center;animation:leafSway 2.2s ease-in-out infinite alternate}
.env-bird{transform-box:fill-box;animation:birdFly 3.8s linear infinite}
.env-bird.b2{animation-delay:-1.8s;animation-duration:4.6s}
.env-water{animation:waterMove 1.8s ease-in-out infinite alternate}
.env-rain line{animation:rainFall .7s linear infinite}
.env-rain line:nth-child(3n){animation-delay:-.35s}
.env-lightning{animation:flash 1.4s steps(1,end) infinite}
.env-fire{transform-box:fill-box;transform-origin:bottom center;animation:flame 0.55s ease-in-out infinite alternate}
.env-smoke{animation:smoke 2.8s ease-out infinite}
.env-duck{animation:duckSwim 2.6s ease-in-out infinite alternate}
.env-cow{animation:cowIdle 2s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:center bottom}
@keyframes cloudDrift{from{transform:translateX(-18px)}to{transform:translateX(28px)}}
@keyframes leafSway{from{transform:rotate(-7deg)}to{transform:rotate(8deg)}}
@keyframes birdFly{0%{transform:translate(-90px,8px)}50%{transform:translate(20px,-12px)}100%{transform:translate(130px,4px)}}
@keyframes waterMove{from{transform:translateX(-10px)}to{transform:translateX(12px)}}
@keyframes rainFall{from{transform:translateY(-18px);opacity:.2}to{transform:translateY(25px);opacity:.9}}
@keyframes flash{0%,90%,100%{opacity:0}91%,94%{opacity:.95}92%,95%{opacity:.1}}
@keyframes flame{from{transform:scaleY(.88) rotate(-3deg)}to{transform:scaleY(1.12) rotate(3deg)}}
@keyframes smoke{from{transform:translateY(12px) scale(.6);opacity:.55}to{transform:translateY(-28px) scale(1.3);opacity:0}}
@keyframes duckSwim{from{transform:translateX(-8px)}to{transform:translateX(20px)}}
@keyframes cowIdle{from{transform:rotate(-1deg)}to{transform:rotate(1deg)}}
"""

def _rain():
    drops = "".join(f'<line x1="{(i*47+13)%960}" y1="{(i*29)%250}" x2="{(i*47+2)%960}" y2="{(i*29)%250+28}" stroke="#c6eaff" stroke-width="3" opacity=".8"/>' for i in range(72))
    return f'<g class="env-rain">{drops}</g>'

def _birds():
    return ('<g class="env-bird" fill="none" stroke="#263b4d" stroke-width="5" stroke-linecap="round"><path d="M0 0 q12 -14 24 0 q12 -14 24 0"/></g>'
            '<g class="env-bird b2" transform="translate(650 115)" fill="none" stroke="#263b4d" stroke-width="4" stroke-linecap="round"><path d="M0 0 q10 -12 20 0 q10 -12 20 0"/></g>')

def _trees():
    return ('<g><path d="M120 365 L135 185 L158 185 L170 365Z" fill="#80522e"/><circle cx="148" cy="170" r="72" fill="#388b49"/>'
            '<g class="env-leaf" fill="#56a85d"><ellipse cx="110" cy="145" rx="48" ry="35"/><ellipse cx="175" cy="126" rx="48" ry="38"/><ellipse cx="155" cy="195" rx="53" ry="32"/></g>'
            '<path d="M790 370 L805 205 L827 205 L845 370Z" fill="#80522e"/><circle cx="815" cy="190" r="62" fill="#3d914c"/>'
            '<g class="env-leaf" fill="#62ae60"><ellipse cx="780" cy="172" rx="42" ry="30"/><ellipse cx="840" cy="157" rx="44" ry="32"/></g></g>')

def _house():
    return ('<g><rect x="365" y="245" width="245" height="155" rx="4" fill="#e9c28a" stroke="#704a31" stroke-width="7"/>'
            '<path d="M340 250 L485 130 L630 250Z" fill="#a94f38" stroke="#704a31" stroke-width="7"/>'
            '<rect x="455" y="305" width="62" height="95" fill="#80522e"/><circle cx="503" cy="352" r="4" fill="#f5d76e"/>'
            '<rect x="390" y="275" width="48" height="48" fill="#a9e2ef" stroke="#704a31" stroke-width="5"/>'
            '<path d="M414 275V323 M390 299H438" stroke="#704a31" stroke-width="4"/></g>')

def _animals():
    return ('<g class="env-cow"><ellipse cx="710" cy="390" rx="76" ry="42" fill="#f5f1e7" stroke="#544c45" stroke-width="5"/>'
            '<circle cx="775" cy="365" r="30" fill="#f5f1e7" stroke="#544c45" stroke-width="5"/>'
            '<path d="M755 343l-16 -19m47 18l16 -18M675 420v32m65 -32v32m45 -55v55" stroke="#544c45" stroke-width="9" stroke-linecap="round"/>'
            '<ellipse cx="690" cy="373" rx="24" ry="18" fill="#544c45"/><circle cx="785" cy="361" r="4" fill="#222"/></g>'
            '<g class="env-duck"><ellipse cx="245" cy="420" rx="32" ry="19" fill="#e5b62e"/><circle cx="270" cy="398" r="17" fill="#e5b62e"/><path d="M285 399l19 6 -18 7" fill="#e57d2c"/><circle cx="275" cy="394" r="3" fill="#222"/></g>')

def render_environment(effect="day"):
    if effect not in EFFECTS:
        raise ValueError(f"অজানা পরিবেশের অ্যানিমেশন: {effect}")
    night = effect == "night"
    sky = "#17294d" if night or effect == "storm" else "#9bdcf5"
    ground = "#456b45" if night else "#7ab85a"
    sky_extra = '<circle cx="785" cy="82" r="32" fill="#f8efc5"/><g fill="#fff5c7">' + "".join(f'<circle cx="{(i*83+30)%950}" cy="{(i*37+20)%170}" r="2.5"/>' for i in range(26)) + '</g>' if night else '<circle cx="820" cy="88" r="42" fill="#ffd45b"/>'
    clouds = '<g class="env-cloud" fill="#fff" opacity=".88"><ellipse cx="250" cy="115" rx="68" ry="25"/><circle cx="220" cy="96" r="31"/><circle cx="270" cy="88" r="38"/></g><g class="env-cloud c2" fill="#fff" opacity=".8"><ellipse cx="650" cy="150" rx="80" ry="24"/><circle cx="620" cy="130" r="30"/><circle cx="675" cy="122" r="37"/></g>'
    water = '<path d="M0 420 Q120 398 240 420 T480 420 T720 420 T960 420 V540 H0Z" fill="#4ba7d3"/><g class="env-water" fill="none" stroke="#bdeaff" stroke-width="5"><path d="M40 450q55 -15 110 0t110 0t110 0t110 0t110 0t110 0t110 0"/><path d="M10 495q55 -15 110 0t110 0t110 0t110 0t110 0t110 0t110 0"/></g>'
    fire = '<g class="env-fire"><path d="M460 430 Q405 360 470 310 Q470 355 510 335 Q560 385 510 430Z" fill="#ed5a24"/><path d="M475 430 Q455 390 495 365 Q490 395 515 385 Q535 410 505 430Z" fill="#ffd34e"/></g><g class="env-smoke" fill="#68737c"><circle cx="475" cy="300" r="18"/><circle cx="495" cy="278" r="23"/></g>'
    storm = '<g class="env-lightning"><path d="M670 100l-42 95h38l-28 82 88 -112h-42l32 -65Z" fill="#fff7a8"/></g>'
    rain = _rain() if effect in ("rain", "storm") else ""
    flying = _birds() if effect == "birds" else ""
    animals = _animals() if effect == "animals" else ""
    trees = _trees() if effect in ("trees", "day", "night", "rain", "storm", "birds", "animals", "water", "market", "house") else ""
    house = _house() if effect in ("house", "market") else ""
    market = '<g><path d="M335 245h310l-28 -55H365Z" fill="#e3a13b" stroke="#744c2d" stroke-width="5"/><path d="M370 190v55m70 -55v55m70 -55v55m70 -55v55" stroke="#b94e3c" stroke-width="14"/></g>' if effect == "market" else ""
    places = ""
    if effect == "school":
        places = '<g><rect x="315" y="205" width="340" height="195" fill="#f1d18e" stroke="#704a31" stroke-width="7"/><path d="M285 210L485 95L685 210Z" fill="#b94f3d" stroke="#704a31" stroke-width="7"/><rect x="445" y="300" width="75" height="100" fill="#80522e"/><g fill="#a9e2ef" stroke="#704a31" stroke-width="5"><rect x="350" y="245" width="65" height="55"/><rect x="555" y="245" width="65" height="55"/></g><path d="M380 205V145H590V205" fill="none" stroke="#704a31" stroke-width="5"/></g>'
    elif effect == "field":
        places = '<g stroke="#3e873f" stroke-width="7" fill="none"><path d="M0 390Q240 330 480 390T960 390M0 435Q240 375 480 435T960 435M0 480Q240 420 480 480T960 480"/></g><g fill="#d6b84b"><path d="M90 380l-18 -45 25 32 18 -45 0 58M245 365l-15 -48 25 35 18 -42 0 56M720 370l-15 -48 25 35 18 -42 0 56M850 390l-18 -45 25 32 18 -45 0 58"/></g>'
    elif effect == "road":
        places = '<path d="M390 365L570 365L850 540H110Z" fill="#b99a6a"/><path d="M470 365L490 365L520 540H465Z" fill="#e8d5aa" opacity=".75"/>'
    elif effect == "kitchen":
        places = '<g><path d="M330 265L485 145L640 265Z" fill="#9d5439" stroke="#704a31" stroke-width="7"/><rect x="355" y="260" width="260" height="140" fill="#d9b77f" stroke="#704a31" stroke-width="6"/><rect x="420" y="320" width="105" height="80" fill="#795039"/><path d="M380 400h210" stroke="#704a31" stroke-width="9"/><path d="M430 365q55 -50 110 0" fill="#d75c2c"/><ellipse cx="485" cy="325" rx="46" ry="12" fill="#555"/><path d="M445 325v-45q40 -22 80 0v45" fill="#8b8f91" stroke="#444" stroke-width="5"/></g>'
    elif effect == "shop":
        places = '<g><rect x="315" y="220" width="350" height="180" fill="#d8b77d" stroke="#704a31" stroke-width="7"/><path d="M290 225h400l-35 -75H325Z" fill="#d75b43" stroke="#704a31" stroke-width="6"/><path d="M330 225v-50h330v50" fill="#f3d08c"/><rect x="355" y="280" width="100" height="65" fill="#9fd2dc" stroke="#704a31" stroke-width="5"/><rect x="495" y="280" width="125" height="120" fill="#8b633f"/><path d="M490 310h130M490 350h130" stroke="#e8c88e" stroke-width="6"/></g>'
    elif effect == "forest":
        places = '<g fill="#2f7540"><circle cx="180" cy="250" r="115"/><circle cx="310" cy="275" r="90"/><circle cx="700" cy="250" r="125"/><circle cx="835" cy="280" r="100"/></g><g fill="#765034"><rect x="165" y="250" width="30" height="160"/><rect x="690" y="250" width="35" height="160"/><rect x="820" y="280" width="25" height="130"/></g>'
    elif effect == "courtyard":
        places = '<g><path d="M230 390V260L370 155L510 260V390Z" fill="#e9c28a" stroke="#704a31" stroke-width="6"/><path d="M205 265L370 125L535 265" fill="#a94f38" stroke="#704a31" stroke-width="8"/><rect x="345" y="300" width="55" height="90" fill="#80522e"/><path d="M100 410h760" stroke="#d4b78d" stroke-width="20"/><path d="M80 360v100m70 -100v100m70 -100v100m610 -100v100m70 -100v100" stroke="#80522e" stroke-width="7"/></g>'
    elif effect == "farm":
        places = '<g stroke="#3b813d" stroke-width="6" fill="none"><path d="M0 390Q240 340 480 390T960 390M0 430Q240 380 480 430T960 430M0 470Q240 420 480 470T960 470M0 510Q240 460 480 510T960 510"/></g><g fill="#caa83e"><path d="M130 395l-18 -42 28 30 16 -38 2 50M360 385l-18 -42 28 30 16 -38 2 50M650 390l-18 -42 28 30 16 -38 2 50M840 405l-18 -42 28 30 16 -38 2 50"/></g>'
    elif effect == "bridge":
        places = '<path d="M0 410H960V540H0Z" fill="#4ba7d3"/><path d="M180 410Q480 185 780 410" fill="none" stroke="#98704d" stroke-width="34"/><path d="M180 410Q480 185 780 410" fill="none" stroke="#e1c08c" stroke-width="8"/><path d="M180 410V455M780 410V455" stroke="#765034" stroke-width="12"/>'
    water_layer = water if effect in ("water", "animals", "bridge") else ""
    fire_layer = fire if effect == "fire" else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540" role="img" aria-label="Animated cartoon environment preview">
<style>{CSS}</style>
<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="{sky}"/><stop offset="1" stop-color="#e4f2cf"/></linearGradient></defs>
<rect width="960" height="540" fill="url(#sky)"/>{sky_extra}{clouds}
<rect y="365" width="960" height="175" fill="{ground}"/>
{trees}{house}{market}{places}{water_layer}{animals}{flying}{fire_layer}{storm}{rain}
<path d="M0 365 Q180 345 360 365 T720 365 T1080 365" fill="none" stroke="#3f7845" stroke-width="8"/>
</svg>'''

def environment_catalog():
    return [{"code": code, **info} for code, info in EFFECTS.items()]
