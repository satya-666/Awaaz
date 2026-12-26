# Awaaz — Labeling Guide

> **Important note on synthetic data:** All initial rows in `data/complaints.csv` with `source=seed` are **synthetic seed complaints** written to bootstrap baseline training and pipeline testing. They are **not** real student complaints and must **never** be placed in `data/golden_test.csv`. Every metric we quote publicly must come from real, consented student complaints (`source=real`) in the frozen golden test set.

---

## 1. CSV Schema

`data/complaints.csv` uses these exact 10 columns:

```text
id,text,language,category,priority,building,floor,room,source,duplicate_group
```

| Column | Allowed values / rules |
|---|---|
| `id` | Unique positive integer (`1, 2, 3, ...`). |
| `text` | Original complaint text as spoken/typed. **Do not** spell-correct Hinglish (`"wifi ni chal rha"` stays as-is). Never include real student names, phone numbers, or emails. |
| `language` | `hindi` (primarily Devanagari), `hinglish` (Romanized Hindi + English code-mix), or `english`. |
| `category` | One of the 9 fixed categories in Section 2. |
| `priority` | One of `low`, `medium`, `high`, `urgent` (see Section 3). |
| `building` | Standardized building/area name if mentioned (e.g., `Hostel A`, `Hostel B`, `Hostel C`, `Hostel D`, `Library`, `Mess`, `Academic Block`, `Admin Block`, `Main Gate`, `Canteen`, `Auditorium`, `Sports Complex`, `Lab 1`, `Lab 2`, `Parking`, `Medical Room`), else blank. |
| `floor` | Floor number or label if mentioned (e.g., `Ground`, `1`, `2`, `3`, `4`), else blank. |
| `room` | Room number/identifier if mentioned (e.g., `214`, `B-305`, `Lab 2`), else blank. |
| `source` | `seed` (synthetic starter rows), `augmented` (paraphrases of seeds), or `real` (real student submissions). |
| `duplicate_group` | Shared ID (e.g., `dup-water-b3-001`) when two or more rows describe the **exact same physical issue at the same location**. Leave blank for unique tickets and hard negatives. |

---

## 2. Category Taxonomy (Fixed)

Choose the **single primary category** matching the team that must fix the issue.

### 1. `water_plumbing`
**Definition:** Water supply outages, low pressure, dirty/muddy drinking water, broken taps, leaking pipes, geyser/hot-water issues, blocked drains/washbasins, or clogged/leaking toilets and water coolers.
- `"Hostel B ke third floor par paani nahi aa raha, kal se problem hai"`
- `"वॉशरूम का नल टूट गया है और पूरा पानी बह रहा है"`
- `"Water cooler on Academic Block 2nd floor is dispensing warm muddy water"`

### 2. `electricity`
**Definition:** Power cuts, tripped MCB/breakers, voltage fluctuation, broken ceiling fans, tube lights/LEDs not working, faulty power sockets/switches, AC/heater electrical faults, or elevator outages.
- `"Room 214 ka fan band ho gaya hai, bahut garmi hai"`
- `"Hostel A 2nd floor me subah se bijli nahi hai, inverter bhi down"`
- `"Power socket near row 3 in Lab 1 is sparking when plugging in a charger"`

### 3. `internet_wifi`
**Definition:** Campus/hostel Wi-Fi outages, slow speed, authentication/captive-portal failures, DNS issues, dead LAN/Ethernet ports, router faults, or weak signal inside rooms/labs/library.
- `"wifi ni chal rha library me, exam kal hai"`
- `"Hostel C fourth floor par router ki red light jal rahi hai, net band"`
- `"LAN port in Room 108 stopped connecting after last night's outage"`

### 4. `mess_food`
**Definition:** Food quality, stale/uncooked/cold meals, hygiene in mess/canteen kitchen, foreign objects in food, shortage of items, menu mismatch, dirty plates/glasses, or irregular mess timings.
- `"mess me aaj khana bilkul thanda tha aur roti kachchi thi"`
- `"दाल में कीड़ा निकला था आज लंच में, हॉस्टल मेस में बहुत गंदा है"`
- `"Canteen is charging extra for boiled eggs and half the menu is unavailable"`

### 5. `cleanliness`
**Definition:** Sweeping/mopping missed, garbage overflowing, foul smell, uncleaned washrooms (when plumbing itself works), cobwebs, pests/mosquitoes/rats/cockroaches, dirty corridors, or stained common areas.
- `"corridor me kachra pada hai do din se, safai nahi hui"`
- `"हॉस्टल D के ग्राउंड फ्लोर वॉशरूम से बहुत बदबू आ रही है, सफाई करवाओ"`
- `"Dustbins outside the Auditorium have been overflowing since yesterday evening"`

### 6. `hostel_room`
**Definition:** Non-electrical/non-plumbing physical furniture and room fittings: broken beds/cots, worn mattresses, wobbly study tables/chairs, damaged cupboards/wardrobes, jammed doors/locks/windows, broken latches, cracked walls/mirrors, or missing curtains/mosquito nets.
- `"Room 302 ka cupboard lock tut gaya hai, band nahi ho raha"`
- `"Hostel A ke room 115 ki window ka glass crack ho rakha hai"`
- `"My study chair wheel broke in Hostel C room 209, need replacement"`

### 7. `academics_admin`
**Definition:** Timetables, attendance discrepancies, exam scheduling, admit cards, grade/result portals, ID cards, fee receipts, bonafide certificates, leave approvals, scholarship forms, classroom projector/whiteboard/mic issues, or library book/membership administration.
- `"my admit card has wrong name spelling, exam is tomorrow"`
- `"attendance portal me kal ki lab absent mark ho gayi jabki main present tha"`
- `"प्रोजेक्टर चालू नहीं हो रहा है रूम 204 में, क्लास शुरू नहीं हो पा रही"`

### 8. `safety_security`
**Definition:** Broken streetlights creating dark zones, non-working CCTV cameras, unauthorized outsiders entering campus/hostels, missing/unresponsive guards, damaged fire extinguishers/exits, stray dog threats, harassment/ragging reports, theft, or unsafe exposed wiring/open manholes.
- `"main gate ke paas street light band hai, raat ko andhera rehta hai"`
- `"Hostel B ke piche boundary wall ke paas outsiders ghus rahe hain raat ko"`
- `"There is an open manhole near the Sports Complex pathway, someone will fall"`

### 9. `other`
**Definition:** Valid campus issues that do not clearly fit the 8 categories above — e.g., shuttle/bus timings, sports equipment, gym maintenance, parking congestion, laundry vendor issues, lost-and-found, courier/parcel desk, medical room stock, or ambiguous/underspecified complaints.
- `"college shuttle bus aaj 25 minute late thi subah"`
- `"Parking area me bikes itni galat khadi hoti hain ki nikalna mushkil hai"`
- `"जिम में ट्रेडमिल खराब पड़ी है पिछले हफ्ते से, ठीक करवा दीजिए"`

---

## 3. Priority Rules

Assign priority by **impact and urgency**, not by how angry the student sounds.

| Priority | Rule | Examples |
|---|---|---|
| `urgent` | Immediate **safety/health hazard**, **many students** without water/electricity/essential service, **exam-blocking** failure, or **security incident**. | Live sparks/burning smell; zero water on an entire hostel floor for >12 hrs; Wi-Fi down in Library the night before an exam; insect/foreign object in mess food; open manhole; unauthorized intruder; wrong name on admit card with exam tomorrow. |
| `high` | Severe disruption affecting a **room/wing/class** or a **safety-adjacent** issue that is not yet an immediate emergency; significant hygiene or connectivity failure lasting hours/days. | Broken streetlight at night; power out in one wing for 4 hrs; hostel Wi-Fi down all day; water leaking heavily onto a floor; uncleaned washrooms for multiple days; attendance/fee deadline issue due within 48 hrs. |
| `medium` | Standard individual or localized inconvenience with a **workaround available**; normal repair queue. | Single room fan/light broken; cold/salty mess food (one meal); broken chair or cupboard lock; slow Wi-Fi during peak hours; projector glitch in one lecture. |
| `low` | Minor cosmetic, comfort, or **non-blocking** issue; routine request. | Corridor dustbin slightly full or sweeping missed for a day; loose curtain rod; faded signboard; request for extra sports equipment; slightly uneven parking. |

**Tie-breaker:** When unsure between two adjacent levels (e.g., `medium` vs `high`), pick the higher level only if **multiple people** are affected or **deadlines/safety** are involved.

---

## 4. Edge-Case Rules

### Multi-issue complaints
- **Rule:** Assign the **single highest-impact category** (safety > water/power > internet/academics > hygiene/food > furniture > other) and the **highest priority** among the mentioned issues.
- Example: `"Room 205 me fan bhi band hai aur corridor me kachra bhi pada hai"` → `electricity`, `medium` (room-level electrical failure outweighs corridor trash).
- Example: `"Hostel B 3rd floor pe paani band hai aur light bhi gayi hui hai, exam kal hai"` → `electricity` or `water_plumbing` (pick the first/most blocking one; here `water_plumbing` or `electricity`, priority `urgent` because both essential services are out for many students).
- Never drop the original text — the full sentence stays intact so the ticket assignee sees both issues.

### Sarcasm and indirect complaints
- **Rule:** Label the **underlying real issue**, not the literal positive words.
- Example: `"Wah bhai, mess me aaj itna garam khana mila ki fridge se nikal kar seedha serve kar diya"` → `mess_food`, `medium` (complaint is cold food).
- Example: `"Shukriya wifi ke liye, bas 2 kbps ki superfast speed mil rahi hai exam week me"` → `internet_wifi`, `high` or `urgent` (complaint is unusable Wi-Fi before exams).
- Example: `"Great job maintenance team, Hostel C washroom me swimming pool ban gaya hai pipe tootne se"` → `water_plumbing`, `high` (complaint is burst/leaking pipe).

### No location mentioned
- **Rule:** Leave `building`, `floor`, and `room` **blank** (`""`). **Never guess** a building or floor from previous rows.
- Still assign the best `category` and `priority` based on the issue described.
- Example: `"wifi bilkul nahi chal raha subah se, zoom class bar bar cut rahi hai"` → `internet_wifi`, `high`, `building=""`, `floor=""`, `room=""`.
- Example: `"hostel me paani khatam ho gaya hai kisi ke paas nahi aa raha"` → `water_plumbing`, `urgent`, `building=""`, `floor=""`, `room=""`.

### Duplicate pairs vs hard negatives
- **Duplicate pair (`duplicate_group` set):** Two complaints referring to the **same issue at the same location** (e.g., both about water outage on Hostel B floor 3, phrased differently in Hinglish vs English/Hindi). Both rows share the exact same `duplicate_group` value.
- **Hard negative (`duplicate_group` blank):** Same category and very similar wording as another complaint, **but a different building, floor, or room** (e.g., water outage on Hostel B floor 3 vs water outage on Hostel D floor 1). Never merge these.

### Hinglish spelling & code-mixing
- Keep raw spellings (`ni`, `nhi`, `rha`, `kr`, `bht`, `plz`, `thk`, Devanagari + English mix).
- Label `language` by dominant script/form:
  - `hindi`: mostly Devanagari script (`"पानी नहीं आ रहा"`)
  - `hinglish`: Romanized Hindi mixed with English (`"paani nahi aa raha, plumber bhejo"`)
  - `english`: English grammar and vocabulary (`"No water supply on the third floor since morning"`)

### Non-complaints / too vague to triage
- If a real submission is pure noise or completely ambiguous (e.g., `"bhai issue aa raha hai"`), label `other` with `low` priority in training seeds — at runtime, Awaaz's low-confidence path will ask one clarifying question instead of guessing.

### Privacy & anonymization
- Replace any real student name with nothing or generic role (`"warden"`, `"guard"`).
- In real collected data (`source=real`), avoid publishing individual students' exact room numbers on public views.
