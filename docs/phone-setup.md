<!-- FILE MAP (python tools/file_map.py refreshes it)
L25 1. Install and allow
L34 2. Make one macro called "Jarvis"
  L38 Trigger
  L42 Local variables
  L49 Actions
L76 3. Give Jarvis the link
L87 4. Try it
L93 If something does not work
END FILE MAP -->
# Connecting your Android phone to Jarvis

> **Update (D147): the Jarvis Android app now does all of this by itself.** Open the app and keep it listening: Jarvis
> sends it the commands (torch, battery, location, sound modes, alarms, timers, volume, ring) and no MacroDroid is needed.
> The MacroDroid setup below is optional now: Jarvis only uses it when the app is not connected.

With this, Jarvis can find your phone (it rings at full volume even on silent and locked), set alarms and timers,
switch silent, vibrate and Do Not Disturb, set the volume, turn the flashlight on or off, tell you the phone's battery
and where it is, and send you links, notes or the laptop's clipboard. The phone must be on and online (mobile data or
Wi-Fi). About 20 minutes, once. Design: D111.

It uses **MacroDroid** (free; the free version allows 5 macros and this needs only 1) and the **ntfy** app you already
have.

## 1. Install and allow

1. Install **MacroDroid** from the Play Store and open it.
2. Give it, when asked (or in MacroDroid → Settings → permissions):
   - **Do Not Disturb access** (to ring on silent and switch DND).
   - **Location: Allow all the time** (for "where's my phone?").
   - **Modify system settings** and **Display over other apps** if offered.
3. Phone **Settings → Apps → MacroDroid → Battery → Unrestricted**, so it works while the phone is locked.

## 2. Make one macro called "Jarvis"

MacroDroid → **Macros → +**. Name it `Jarvis`.

### Trigger
**Add trigger → Connectivity → Webhook (URL)** (it is not under Applications; or tap 🔍 and type `webhook`). Set the identifier to `jarvis`. MacroDroid shows a
link like `https://trigger.macrodroid.com/abcd-1234-…/jarvis`. **Copy it** (you will give it to Jarvis in step 3).

### Local variables
In the macro, open **Local variables** and add these (exact names, type in brackets). The webhook fills them from the
link Jarvis calls:

`cmd` (string), `mode` (string), `state` (string), `label` (string), `hour` (integer), `minute` (integer),
`seconds` (integer), `level` (integer).

### Actions
Add one **If clause** per command (**Actions → Conditions/Loops → If clause → Local variable `cmd` = …**), with these
actions inside it, then **End if**. Every If has exactly ONE condition on `cmd` (two-condition Ifs failed in practice).
Type the intent action in lowercase (`android.…`, not `Android.…`: Android then finds no app), and allow MacroDroid
**Display over other apps**, or Android blocks the alarm and timer screens from the background.

| cmd | Actions inside the If |
|---|---|
| `ring` | **Priority mode / Do Not Disturb → Allow all**; **Ringer mode → Normal**; **Volume change**: ringer, notification, alarm and media to 100 %; **Torch → On**; **Play/Stop sound** (pick a loud ringtone); **Wait 20 s**; **Torch → Off** |
| `alarm` | **Send intent** (Activity): action `android.intent.action.SET_ALARM`; extras: `android.intent.extra.alarm.HOUR` (int) = `{lv=hour}`, `android.intent.extra.alarm.MINUTES` (int) = `{lv=minute}`, `android.intent.extra.alarm.MESSAGE` (string) = `{lv=label}`, `android.intent.extra.alarm.SKIP_UI` (boolean) = `true` |
| `timer` | **Send intent** (Activity): action `android.intent.action.SET_TIMER`; extras `android.intent.extra.alarm.LENGTH` (int) = `{lv=seconds}`, `android.intent.extra.alarm.SKIP_UI` (boolean) = `true` |
| `sound_silent` | **Silent mode → Enable** |
| `sound_vibrate` | **Vibrate** mode on |
| `sound_normal` | **Silent mode → Disable** |
| `sound_dnd_on` | **Priority mode → Priority only / Total silence** |
| `sound_dnd_off` | **Priority mode → Allow all** |
| `volume` | **Volume change**: media and ringer to `{lv=level}` % (if your version only takes fixed numbers, make nested Ifs for 0, 25, 50, 75 and 100) |
| `torch_on` | **Torch → On** |
| `torch_off` | **Torch → Off** |
| `status` | **Force location update** (or **Location → Get location**); then **HTTP Request**: method **POST**, URL `https://ntfy.sh/<your reply topic>`, body `battery=[battery];charging=[power];lat=…;lon=…;acc=…` |

For the `status` body, fill `lat`, `lon` and `acc` with the **Magic text** button (the latitude, longitude and accuracy
of the last location; names differ a little between versions). `[battery]` is the battery percent and `[power]` is
whether it is charging. Get your reply topic by running `.venv\Scripts\python.exe tools\setup_phone.py` on the laptop.

Save the macro and make sure it is **enabled**.

## 3. Give Jarvis the link

On the laptop, in `D:\JARVIS`:

```
.venv\Scripts\python.exe tools\setup_phone.py "https://trigger.macrodroid.com/<your device id>/jarvis"
```

Put the link in double quotes. It saves the link (outside the project; it is a secret, anyone with it could ring your
phone) and asks your phone for its battery to check that both directions work.

## 4. Try it

"Find my phone", "set an alarm on my phone for 6:30", "start a 10 minute timer on my phone", "put my phone on silent",
"phone volume to 40", "turn on my phone's flashlight", "where's my phone?", "what's my phone battery?",
"send this link to my phone", "send my clipboard to my phone".

## If something does not work

- Nothing happens: is the macro enabled, MacroDroid's battery use Unrestricted, and the phone online? Open the
  webhook link in a browser with `?cmd=torch&state=on` at the end; the flashlight should come on.
- "Where's my phone?" times out: check the HTTP Request URL ends with your reply topic, and location is allowed all the
  time.
- The alarm opens the clock app instead of setting quietly: your clock app ignores SKIP_UI; the alarm is still set.
