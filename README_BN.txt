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
- রেন্ডার করা ফাইল /tmp-এ থাকে; instance restart বা redeploy হলে পুরোনো ফাইল হারাতে পারে।
- প্রধান চরিত্র ইয়ামিন, ফয়সাল মামা ও শারমিনের জন্য ১৩-বোনের skeleton topology ও normalized joint landmarks রাখা হয়েছে।
- MP4 renderer-এ মাথা, ধড়, upper/lower arms, palms, thighs, shins ও feet-এর cutout layer joint pivot ধরে rotate করে আবার character frame-এ composite হয়।
- rig landmarks এখন প্রাথমিক normalized calibration; প্রতিটি reference image-এ pixel-perfect pivot refinement প্রয়োজন।
- বসা/দাঁড়ানো/মুখ ঘোরানো/হাতের gesture-এ cutout rig pose delta প্রয়োগ হয়; walk/run-এ joint swing-এর সঙ্গে pose-sprite cycle-ও থাকে।
- Fish Audio speaker timeline দিয়ে নির্দিষ্ট চরিত্রের mouth overlay চলে; cue বাংলা grapheme-ভিত্তিক approximation, phoneme-accurate lip-sync নয়।
- sprite extraction green-screen foreground crop করে; আলাদা অঙ্গের cutout এখন rig landmark ও joint mask দিয়ে তৈরি হয়।
- Fish Audio API key ও Voice ID ছাড়া cloud speech generation হবে না; audio তৈরি না করলে voice-synced mouth movement হবে না।
- environment SVG preview-তে CSS animation আছে; MP4 renderer নির্বাচিত rain/storm/water/birds/fire effect frame drawing দিয়ে যোগ করে।

- চরিত্রের চেহারা ও পোশাক অক্ষুণ্ণ রাখার জন্য original full-pose sprite থেকে অঙ্গের pixel নেওয়া হয়; কোনো generative redraw করা হয় না।
ডিপ্লয়
------
Render-এ repository connect করে Python web service চালান। Start command:
    uvicorn app.main:app --host 0.0.0.0 --port $PORT

স্বাস্থ্য পরীক্ষা:
    /api/health

রিগ renderer আসল character artwork থেকে পৃথক joint cutout layer তৈরি করে এবং calibrated pivot অনুযায়ী নড়াচড়া করায়। পোশাকের একটানা অংশ (যেমন শাড়ি) প্রয়োজনমতো একসঙ্গে রাখা হয়।
