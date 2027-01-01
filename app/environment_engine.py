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
    water_layer = water if effect in ("water", "animals") else ""
    fire_layer = fire if effect == "fire" else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540" role="img" aria-label="Animated cartoon environment preview">
<style>{CSS}</style>
<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="{sky}"/><stop offset="1" stop-color="#e4f2cf"/></linearGradient></defs>
<rect width="960" height="540" fill="url(#sky)"/>{sky_extra}{clouds}
<rect y="365" width="960" height="175" fill="{ground}"/>
{trees}{house}{market}{water_layer}{animals}{flying}{fire_layer}{storm}{rain}
<path d="M0 365 Q180 345 360 365 T720 365 T1080 365" fill="none" stroke="#3f7845" stroke-width="8"/>
</svg>'''

def environment_catalog():
    return [{"code": code, **info} for code, info in EFFECTS.items()]
