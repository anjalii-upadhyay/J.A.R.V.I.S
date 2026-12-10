<!-- FILE MAP (python tools/file_map.py refreshes it)
L17 Part 1: create the Jarvis project (once, in your personal account)
  L41 About "Testing" and weekly sign-ins
L49 Part 2: connect each account (on the laptop)
  L70 Creating new Google files (D158)
L78 Trying it
L85 If something goes wrong
END FILE MAP -->
# Connecting your Google accounts to Jarvis

How to give Jarvis read-only access to your personal and college Google accounts: Gmail, Calendar, Drive and (for
college) Google Classroom. It takes about 15 minutes. You do the Google steps; Jarvis's side is already built (D91).

Jarvis can only **read**. It cannot send, change or delete anything through this sign-in, because only read-only
permissions are requested.

## Part 1: create the Jarvis project (once, in your personal account)

Use your **personal** Google account for every step in Part 1. A project made in the college account belongs to the
college and disappears when that account is closed.

1. **Create the project.** Open https://console.cloud.google.com/projectcreate, name it `Jarvis`, leave
   "Location" as "No organization", and click **Create**. Make sure `Jarvis` is the project selected at the top of
   the page for the next steps.
2. **Turn on the four APIs.** Open each link and click **Enable**:
   - Gmail: https://console.cloud.google.com/apis/library/gmail.googleapis.com
   - Calendar: https://console.cloud.google.com/apis/library/calendar-json.googleapis.com
   - Drive: https://console.cloud.google.com/apis/library/drive.googleapis.com
   - Classroom: https://console.cloud.google.com/apis/library/classroom.googleapis.com
3. **Set up the sign-in screen.** Open https://console.cloud.google.com/auth/overview and click **Get started**.
   - App name: `Jarvis`. User support email: your personal address.
   - Audience: **External**. (Internal would only allow accounts of one organisation, so your college account could
     not sign in.)
   - Contact email: your personal address. Agree to the policy and click **Create**.
4. **Add yourself as a test user.** In the same section, open **Audience**, and under "Test users" click **Add
   users**. Add both your personal and your college address, then **Save**.
5. **Create the client.** Open **Clients**, click **Create client**, choose application type **Desktop app**, name
   it `Jarvis desktop`, and click **Create**. Click **Download JSON** and save the file somewhere you can find it,
   for example `Downloads\jarvis_client.json`. Keep this file private.

### About "Testing" and weekly sign-ins

While the app is in **Testing** (the default), Google ends the sign-in after 7 days for Gmail and Drive, and you
would have to sign in again every week. To avoid that, open **Audience** and click **Publish app** ("In production").
Google does not review a personal app like this; instead you will see a "Google hasn't verified this app" warning
when signing in. Click **Advanced**, then **Go to Jarvis (unsafe)**. It is your own app, so this is expected. Up to
100 people can use an unverified app; only you will.

## Part 2: connect each account (on the laptop)

Open a terminal in `D:\JARVIS` and run:

1. **Personal account:**
   ```
   .venv\Scripts\python.exe tools\setup_google.py personal --client C:\Users\anjal\Downloads\jarvis_client.json
   ```
   A browser opens. Choose your **personal** account and approve. You will see read-only permissions for Gmail,
   Calendar and Drive.
2. **College account:**
   ```
   .venv\Scripts\python.exe tools\setup_google.py college
   ```
   Choose your **college** account. This one also asks for read-only Classroom access (your classes and your own
   assignments and submissions).
3. **Restart Jarvis** from the tray icon ("J", then Restart).

Each account is kept in its own folder: `~\.jarvis\google\personal` and `~\.jarvis\google\college`. Your old gws
setup (project outreach-sales, in `~\.config\gws`) is not touched and no longer used by Jarvis.

### Creating new Google files (D158)

The personal account also asks for `drive.file`: Jarvis may create new Google Docs, Sheets and Slides in my Drive
("make a Google Doc with my notes on X"), and it can only see and change the files it made itself, never my other
files. If I connected the personal account before this, I run the personal command again once (add
`--calendar-write` if I use the roadmap calendar, so that permission is kept). `--no-documents` leaves it out. The
Drive API from Part 1 is all it needs; Docs, Sheets and Slides are converted by Drive on upload.

## Trying it

- "Any unread email?" (both accounts, each labelled)
- "Anything from my professor in my college mail?"
- "What's on tomorrow?" and "When am I free on Friday?" (both calendars together)
- "What assignments are due this week?" and "Anything I haven't turned in?"

## If something goes wrong

- **"Access blocked: Jarvis has not completed the Google verification process"**: your address is not in the test
  users (Part 1, step 4), or the app is still in Testing with an address that is not listed.
- **"Access blocked: … has not been approved by your organisation" or `admin_policy_enforced`** (college only): your
  college's IT admin blocks apps it has not approved. Ask IT to allow it: they can trust the app by its client ID
  (in the downloaded JSON, `client_id`) under Admin console → Security → API controls → App access control. Until
  then, you can share your college calendar with your personal account; Classroom due dates appear in it.
- **The personal account stops working after you connect the college one**: run step 1 of Part 2 again and log
  it (see `troubleshooting.md`); both sign-ins are stored with the same Windows key and this has not been tried
  yet with two accounts.
- **The sign-in expired after a week**: the app is in Testing; publish it (see above) and sign in again.
