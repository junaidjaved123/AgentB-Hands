# AgentB Hands — Phone + PC (ready to paste/install)

Original Hermes-CoAgent ka code dekh kar, us se **saaf aur safe** apni app banayi hai.
Original mein SMS, contacts, call log, background location, camera, mic, files, shell,
app install/uninstall aur stealth photo/mic tak tha. Is version mein woh sab **hai hi nahi**.

## Files
- `AgentB-Hands.apk` — phone app (29 KB, signed)
- `AgentB-Hands-PC.py` — PC controller (single file, koi install nahi, Python 3 chahiye)
- `AgentB-Hands-PC.bat` — Windows par double-click launcher

## Phone par lagao (2 minute)
1. `AgentB-Hands.apk` phone mein bhejo aur install karo ("unknown apps" allow karna parega).
2. App kholo → **"1) Accessibility ON karo"** → list mein **AgentB Hands control** ON karo.
3. App mein wapas aao → **"2) Server START karo"**.
4. Screen par **Phone IP** aur server ON dikhega. Notification hamesha dikhegi jab control active ho.
5. **Token copy karo** button dabao. Token chat mein kisi ko mat bhejo.

## PC par chalao
1. PC aur phone **ek hi Wi-Fi** par hon.
2. `AgentB-Hands-PC.bat` double-click karo (ya `python AgentB-Hands-PC.py`).
3. Phone IP dalo, phir token paste karo. Ek dafa save ho jayega.
4. Window khulegi: screen dikhegi, click = phone par tap. Back/Home/Recents buttons, type box.
   - Live screen view ke liye optional: `pip install pillow` (bina is ke screenshot file save hoti hai, CLI chalti hai).
5. CLI chahiye to: `python AgentB-Hands-PC.py --cli`
   Commands: `ping, info, dump, shot, tap X Y, swipe X1 Y1 X2 Y2, type TEXT, find_tap TEXT, key back, launch PKG, latency`

## Speed (sach, jhooti claim nahi)
- Ek hi **keep-alive connection** dobara use hoti hai, har command par reconnect nahi.
- TCP_NODELAY dono taraf, koi polling delay nahi, command queue mein artificial wait nahi.
- Screenshot default aadhi size + JPEG quality 55 (fast), dump capped 300 nodes.
- Expected LAN latency: ping/tap aam tor par **5–30 ms** (Wi-Fi quality par hai).
  PC app mein `latency` command se khud measure karo. Screenshot 100–400 ms lag sakta hai.
- Mock test (localhost) mein client ka ping ~1 ms tha; asal number phone+Wi-Fi par milega.

## Safety
- Har request par token lazmi, ghalat token 5 dafa = 1 minute lockout, rate limit 600/min.
- Sirf ye actions hain: ping, info, dump, find, find_tap, tap, long_press, swipe, scroll,
  type, set_text, key, launch, screenshot, foreground, screen_size. Is ke ilawa kuch nahi.
- Toggles app mein: Typing, Screenshot, App launch (launch default OFF hai).
- Server sirf tab chalta hai jab tum START karo; STOP button aur notification se band.
- **Risk jo baaki hai:** LAN par HTTP plain hai, is liye sirf apne ghar ke Wi-Fi par use karo,
  public Wi-Fi par nahi. Token leak ho to app mein "Naya token banao" dabao.
- Android 11+ par screenshot chalega; purane par baaki sab chalega, screenshot nahi.
