বাংলা 2D কার্টুন মেকার
=======================

চালানো
------
Python 3.11 ব্যবহার করুন:

    pip install -r requirements.txt
    uvicorn app.main:app --host 0.0.0.0 --port 8000

তারপর ব্রাউজারে http://127.0.0.1:8000 খুলুন।

পরীক্ষা
------
    python -m unittest discover -s tests -v

GitHub Actions-এ push ও pull request হলে একই টেস্টগুলো স্বয়ংক্রিয়ভাবে চলে।

মূল API
-------
- GET  /api/health — অ্যাপের অবস্থা, ফিচার ও প্রকৃত রেন্ডার-সীমা
- GET  /api/characters — চরিত্র রেজিস্ট্রি
- POST /api/parse — গল্পের সংলাপ/বক্তা পার্স
- POST /api/plan — দৃশ্য ও চরিত্র পরিকল্পনা
- POST /api/motion-plan — অ্যাকশন টাইমলাইন
- POST /api/sprites/segment-library — শিট থেকে foreground sprite crop
- GET  /api/sprites/manifest — তৈরি sprite manifest
- GET  /api/sprites/download — sprite ZIP
- GET  /api/rigs/status — skeletal rig validation
- POST /api/rigs/solve — নির্দিষ্ট pose-এর joint/bone হিসাব
- GET  /api/animation/catalog — ১৯টি skeletal motion clip
- POST /api/animation/sample — animation-এর নির্দিষ্ট সময়ের pose
- GET  /api/environment/catalog — পরিবেশের effect তালিকা
- GET  /api/environment/preview/{effect} — SVG environment preview
- POST /api/speech/plan — বক্তা, emotion ও আনুমানিক বাংলা mouth cue
- POST /api/speech/generate — Fish Audio দিয়ে multi-voice WAV
- GET  /api/speech/audio/{audio_id} — তৈরি WAV
- POST /api/video/render — MP4 storyboard/animatic
- GET  /api/video/download/{video_id} — তৈরি MP4

Fish Audio
----------
Fish Audio ব্যবহার করতে UI-তে API key এবং প্রতিটি voice slot-এর Voice ID দিতে হবে।
অথবা সার্ভারে FISH_API_KEY environment variable সেট করতে হবে। Voice slot:
yamin, faisal, sharmin, friend। ডিফল্ট মডেল s2.1-pro-free।
প্রতি অনুরোধে সর্বোচ্চ ৫০০টি utterance; প্রতি utterance সর্বোচ্চ ৬৫,৫৩৬ UTF-8 byte।

সীমা ও গুরুত্বপূর্ণ বাস্তব অবস্থা
-------------------------------
- গল্পের সর্বোচ্চ দৈর্ঘ্য: ১২০,০০০ অক্ষর।
- MP4-এর সর্বোচ্চ দৈর্ঘ্য: ৩০০ সেকেন্ড (৫ মিনিট)।
- রেন্ডার করা ফাইল /tmp-এ থাকে। Render-এর মতো ephemeral filesystem-এ instance restart বা redeploy হলে পুরোনো audio/video ফাইল হারিয়ে যেতে পারে।
- MP4-তে রেফারেন্স শিট থেকে কাটা পূর্ণদেহ pose-sprite দিয়ে হাঁটা/দৌড়ের cycle, শরীরের bounce ও scene position movement হয়; আলাদা অঙ্গের skeletal mesh deformation নয়।
- আসল চরিত্রের মাথা/হাত/পা/শরীরের artwork-এ bone deformation বা হাঁটা/বসা/দাঁড়ানো প্রয়োগ এখনো যুক্ত হয়নি।
- Fish Audio-র তৈরি অডিওর speaker timeline ব্যবহার করে চরিত্রের আসল pose-sprite-এর মুখে সময়মতো open/round/closed/narrow/mid mouth overlay বসে। বাংলা অক্ষরভিত্তিক cue অনুমাননির্ভর; phoneme-accurate lip-sync নয়।
- sprite extraction এখন foreground/connected-region crop করে; semantic head/arm/leg separation নয়।
- skeletal rig-এর joint/anchor এখনো মূল character artwork-এর pixel অনুযায়ী calibrated নয়।
- ভিডিও রেন্ডারের সময় sprite manifest না থাকলে অ্যাপ স্বয়ংক্রিয়ভাবে character sheet থেকে sprite তৈরি করে।\n- মুখের overlay সঠিক speaker-এর `visual_character`-এর সঙ্গে যুক্ত হয়; narration/unknown speaker-এ নির্দিষ্ট চরিত্রের মুখ নড়ে না।\n- Fish Audio API key ও Voice ID ছাড়া cloud speech generation হবে না; অডিও তৈরি না করলে ভিডিওতে কথা অনুযায়ী মুখ নড়বে না।
- environment SVG preview-তে CSS animation আছে; MP4 renderer সব SVG animation স্বয়ংক্রিয়ভাবে capture করে না। MP4-তে নির্দিষ্ট rain/storm/water/birds/fire effect আলাদা frame drawing দিয়ে যোগ করা হয়।

ডিপ্লয়
------
Render-এ repository connect করে Python web service চালান। Start command:
    uvicorn app.main:app --host 0.0.0.0 --port $PORT

স্বাস্থ্য পরীক্ষা:
    /api/health

এই README-তে কোনো feature-কে সম্পূর্ণ চরিত্র-অ্যানিমেশন বা lip-sync বলে দাবি করা হয়নি, যতক্ষণ না আসল character artwork renderer-এ যুক্ত হয়।
