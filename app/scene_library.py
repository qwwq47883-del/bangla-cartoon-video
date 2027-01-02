"""Reusable Bengali cartoon scene library with deterministic 10k+ combinations.

The library stores reusable scene recipes, not 10,000 duplicate image files.
A recipe is resolved from story meaning and can be searched or combined at runtime.
"""
from __future__ import annotations
import hashlib
import itertools
import re
import unicodedata

BACKDROPS = [
    ("village_courtyard","গ্রামের উঠান","বাড়ির উঠান, মাটির আঙিনা, টিউবওয়েল ও বেড়া","courtyard"),
    ("village_house","গ্রামের বাড়ি","বাংলা গ্রামের টিন/মাটির বাড়ি, দরজা, জানালা ও উঠান","house"),
    ("paddy_field","ধানের ক্ষেত","সবুজ ধানক্ষেত, আইল, দূরের গাছ ও খোলা আকাশ","field"),
    ("harvest_field","পাকা ফসলের মাঠ","সোনালি ধান, ফসলের আঁটি, কৃষিজমি ও গ্রামীণ দিগন্ত","farm"),
    ("village_road","গ্রামের রাস্তা","মাটির রাস্তা, দুই পাশে গাছ, বাড়ি ও ঝোপ","road"),
    ("village_market","গ্রামের বাজার","দোকান, সবজির ঝুড়ি, মানুষের চলাচলের জায়গা","market"),
    ("small_shop","মুদি দোকান","কাঠের তাক, পণ্যের বয়াম, কাউন্টার ও দোকানের সামনের জায়গা","shop"),
    ("schoolyard","গ্রামের স্কুল","স্কুল ভবন, জানালা, খেলার মাঠ ও গাছ","school"),
    ("kitchen","গ্রামীণ রান্নাঘর","চুলা, হাঁড়ি, থালা, রান্নার জায়গা ও ধোঁয়ার চিমনি","kitchen"),
    ("pondside","পুকুরপাড়","পুকুরের পানি, ঘাট, কলাগাছ ও পাড়ের ঘাস","water"),
    ("riverbank","নদীর পাড়","প্রশস্ত জলরাশি, নদীর তীর, নৌকা রাখার জায়গা","water"),
    ("bamboo_grove","বাঁশঝাড়","ঘন বাঁশ, সরু পথ, ঝোপ ও পাতার ছায়া","forest"),
    ("orchard","ফলের বাগান","আম, কাঁঠাল ও নারকেল গাছ, ঘাস ও ফল","trees"),
    ("vegetable_garden","সবজির ক্ষেত","লাউমাচা, বেগুন, মরিচ, শাকের সারি ও মাটি","farm"),
    ("cattle_shed","গোয়ালঘর","গরুর ঘর, খড়, পানির পাত্র ও বেড়া","animals"),
    ("tea_stall","চায়ের দোকান","চায়ের কেটলি, বেঞ্চ, কাপ ও ছোট দোকান","shop"),
    ("bridge","গ্রামের সেতু","ছোট সেতু, জলধারা, দুই পাশের গাছ","bridge"),
    ("open_playground","খোলা মাঠ","ঘাস, মাটির জায়গা, দূরের গাছ ও আকাশ","day"),
    ("night_village","রাতের গ্রাম","রাতের আকাশ, চাঁদ, বাড়ির আলো ও গাছের ছায়া","night"),
    ("rainy_lane","বৃষ্টিভেজা পথ","ভেজা মাটি, বৃষ্টির ফোঁটা, মেঘ ও জমা পানি","rain"),
    ("stormy_sky","ঝড়ের পরিবেশ","কালো মেঘ, বাতাসে গাছের পাতা ও বৃষ্টি","storm"),
    ("festival_yard","গ্রামের অনুষ্ঠান","রঙিন কাগজ, সাজানো উঠান, আলো ও বসার জায়গা","courtyard"),
    ("construction_site","নির্মাণের জায়গা","ইট, বালু, কাঠ, সরঞ্জাম ও অর্ধনির্মিত দেয়াল","road"),
    ("farm_store","ফসলের গুদাম","ধানের বস্তা, মাপার দাঁড়িপাল্লা ও সংরক্ষণের ঘর","house"),
]
TIMES=[("morning","সকাল"),("noon","দুপুর"),("afternoon","বিকেল"),("sunset","সন্ধ্যা"),("night","রাত")]
WEATHERS=[("clear","পরিষ্কার আকাশ"),("cloudy","মেঘলা"),("rain","বৃষ্টি"),("windy","বাতাস"),("storm","ঝড়")]
CAMERAS=[("wide","ওয়াইড শট"),("medium","মিড শট"),("close","ক্লোজআপ"),("side","সাইড ভিউ"),("establishing","লোকেশন পরিচিতি শট")]
PROPS=[("none","সাধারণ পরিবেশ"),("bicycle","সাইকেল"),("basket","ঝুড়ি"),("tools","কৃষিকাজের সরঞ্জাম"),("bench","বেঞ্চ"),("cart","ভ্যান/ঠেলাগাড়ি"),("pots","হাঁড়ি-পাতিল"),("sacks","ফসলের বস্তা"),("animals","গৃহপালিত প্রাণী"),("birds","পাখি")]

def _norm(s):
    return unicodedata.normalize("NFC", str(s or "")).casefold()

def scene_count():
    return len(BACKDROPS)*len(TIMES)*len(WEATHERS)*len(CAMERAS)*len(PROPS)

def scene_recipe(scene_id):
    try: n=int(str(scene_id).rsplit("-",1)[1])
    except Exception: return None
    total=scene_count()
    if n<0 or n>=total: return None
    # Mixed-radix stable index; all recipes generated lazily.
    p=n
    values=[]
    for arr in (PROPS,CAMERAS,WEATHERS,TIMES,BACKDROPS):
        values.append(arr[p%len(arr)]); p//=len(arr)
    prop,camera,weather,time,backdrop=values
    return {"id":f"scene-{n:05d}","backdrop_code":backdrop[0],"backdrop_bn":backdrop[1],
      "environment_code":backdrop[3],"description":backdrop[2],
      "time_code":time[0],"time_bn":time[1],"weather_code":weather[0],"weather_bn":weather[1],
      "camera_code":camera[0],"camera_bn":camera[1],"prop_code":prop[0],"prop_bn":prop[1]}

def search_scenes(query="",limit=30):
    q=_norm(query)
    results=[]
    for i in range(scene_count()):
        r=scene_recipe(f"scene-{i}")
        hay=_norm(" ".join(str(v) for v in r.values()))
        if not q or q in hay:
            results.append(r)
            if len(results)>=max(1,min(100,limit)): break
    return results

def infer_scene(text, environment_codes=None):
    t=_norm(text)
    explicit=[]
    # Detect user-authored shot/scene direction labels and preserve their text.
    for line in str(text or "").splitlines():
        m=re.match(r"^\s*(দৃশ্যের ধরন|দৃশ্য|লোকেশন|স্থান|পরিবেশ|ক্যামেরা|ব্যাকগ্রাউন্ড|আশেপাশে|চারপাশে)\s*[:：-]\s*(.+)$",line,re.I)
        if m: explicit.append({"label":m.group(1),"value":m.group(2).strip()})
    ranked=[]
    for item in BACKDROPS:
        score=sum(1 for token in _norm(item[1]+" "+item[2]).split() if len(token)>2 and token in t)
        if score: ranked.append((score,item))
    ranked.sort(key=lambda x:x[0],reverse=True)
    chosen=ranked[0][1] if ranked else BACKDROPS[0]
    # If existing environment keyword detection found a known location, prefer it.
    if environment_codes:
        for item in BACKDROPS:
            if item[3] in environment_codes:
                chosen=item; break
    seed=int(hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()[:8],16)%scene_count()
    recipe=scene_recipe(f"scene-{seed}")
    recipe.update({"backdrop_code":chosen[0],"backdrop_bn":chosen[1],
       "environment_code":chosen[3],"description":chosen[2],"explicit_directions":explicit,
       "selection_mode":"user_guided" if explicit else "automatic"})
    # Preserve scene semantics while choosing safe defaults for unrelated weather/time.
    if "রাত" in t: recipe.update({"time_code":"night","time_bn":"রাত"})
    elif "সকাল" in t or "ভোর" in t: recipe.update({"time_code":"morning","time_bn":"সকাল"})
    if "বৃষ্টি" in t: recipe.update({"weather_code":"rain","weather_bn":"বৃষ্টি"})
    elif "ঝড়" in t or "ঝড়" in t: recipe.update({"weather_code":"storm","weather_bn":"ঝড়"})
    return recipe

def catalog_summary():
    return {"recipe_count":scene_count(),"backdrop_count":len(BACKDROPS),
      "time_variants":len(TIMES),"weather_variants":len(WEATHERS),
      "camera_variants":len(CAMERAS),"prop_variants":len(PROPS),
      "backdrops":[{"code":x[0],"label_bn":x[1],"environment_code":x[3]} for x in BACKDROPS]}
