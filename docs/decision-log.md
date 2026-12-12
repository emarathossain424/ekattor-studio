# AI Studio: Decision Log

What we decided while discussing the product, and why. Newest at the bottom.
Status: **Decided** = agreed. **Open** = still discussing. **Parked** = later.

Sources: `plan/plan-v3.pdf`, `PRODUCT.md`, `DESIGN.md`, `studio.html` (prototype, not final).

---

## 2026-12-01

### D1. Focus now: screens, behaviour, user journey
**Status:** Decided
We focus on how each feature looks, behaves, and what the user does. Not on how the backend works, and not on credit numbers.

### D2. Prices and credit numbers
**Status:** Parked
Try-on price (5 vs 8), HD photo, number of results per generate: all later.

### D3. What costs credits and what is free
**Status:** Decided
- Anything that runs AI again costs credits: regenerate, "make new ones", edit by prompt, new background, change one area.
- Small adjustments after the result are free, because no AI runs: text, price, font, colors, entrance/exit animation, music, crop, re-layout.
- The cost is shown on the button before the tap. (Changed by D69: the total shows once on the upload screen; buttons show a number only for extra cost.)
- Proposal (to confirm when we design editing): two clear buttons, "Adjust · free" and "Change with AI · credits". The prototype's single "Change something · Free" mixes both.

### D4. Too many questions
**Status:** Decided (details per tool, Open)
This is the core problem. Goal: high value for low effort. Questions get tailored to each tool and to what the seller sells. We decide them tool by tool.

### D5. Video
**Status:** Decided (details Open)
AI plans the video. Cheap tools render it (FFmpeg, Remotion, HyperFrames). OpenRouter video models when real motion is needed. After the result: light free tweaks (font, text, entrance/exit animation and similar), not a full Canva.
To check later: Remotion needs a paid license for companies.

### D6. Digital products
**Status:** Open
Not covered yet (no courses, ebooks, software in the product list). Brainstorm separately.

### D7. Language
**Status:** Decided
English first. Bangla interface later. Layouts leave room for longer Bangla text so the switch does not break screens. Generated captions are already Bangla and/or English.

### D8. Main direction: ask only what changes per post
**Status:** Decided
Things that do not change between posts are asked once and remembered. Each post asks only a few things (occasion, look, offer, where to post), and each has a default, so tapping nothing still gives a good result.
- No Quick / Detailed switch. One short form plus a closed "More control" section.
- The product photo upload is the main way in. The tool list stays in the sidebar.

### D9. Where will you post (ratio)
**Status:** Decided
- Asked **before** Generate, by platform name (Facebook post, Story/Reel, Instagram, TikTok, Cover/YouTube, Meta or Google ad), not by ratio.
- She picks **one main place**. Other places come after the result with "Make for other places".
- The result shows in the real shape, inside a phone preview of that platform.
- Why before: the platform also changes safe areas (Reels buttons cover parts), text amount (ads) and video length. Also, an AI photo cannot be made wider for free. It needs AI to paint more background.
- Free after the result: crops to a narrower shape, re-layout of video and poster text. Costs AI: making an AI photo wider.
- Note: Meta Pixel is a tracking code, not a place to post.

### D10. Shop profile is part of onboarding
**Status:** Decided
Logo, colors, phone, delivery charge, cash on delivery, caption language: filled once during onboarding. After onboarding the user lands on the dashboard and starts making.

### D11. Reuse past work from history, no "My products"
**Status:** Decided
No separate products list. History (past posts) already holds the photo and every answer. "Use again" on a past post starts a new post with the same photo, name, price and details. The upload step shows recent past posts as a shortcut row.
"Last place she posted" is not a feature. It is just a default taken from her last post.
Proposal (to confirm): remember only answers that stay the same (place, look, caption language). Do not carry over answers that change every time (occasion, offer, discount), because last week's "30% off" may be over. Occasion defaults to the next festival.
Note: the prototype already does part of this ("Using your last answers for Rina's Closet", `studio.html:960`).

### D12. Ads: no separate menu, merged into Photo and Video
**Status:** Decided
An ad is a photo or video made for an ad place. Picking "Meta ad", "Google ad" or "TikTok ad" in "Where will you post" adds 2 or 3 ad-only inputs (headline, button) and applies that ad's rules (sizes, less text, safe areas). Ad text comes ready to copy. "Ad Design" (sale poster) becomes Photo + an offer. Tools go from 6 to 5.
A "Make an ad" shortcut on the dashboard opens the same page with an ad place already picked.

### D13. Fewer questions, same prompt quality
**Status:** Open (proposal)
Inputs exist to make a better prompt. But information can come from places other than questions: the photo (AI reads it), the shop profile, history, the occasion, the place, and a per-product-type "expert recipe" we write once. A "Look" picture choice carries background, light, props, mood and angle in one tap.
Rule for keeping a question: ask it only if (1) AI cannot see it in the photo, (2) we do not already know it, (3) it changes from post to post, and (4) the answer changes the result a lot.
Before Generate, show what we decided as tappable chips: "We will use: luxury studio · warm light · roses". Hidden choices stay visible and easy to change.



### D14. Phone layout
**Status:** Open (proposal)
Plan v3's two tabs, "1. Set up" and "2. Result", with the main button always at the bottom.

## 2026-12-02

### D15. Look pictures and questions per product
**Status:** Open
- Agreed: reuse from history ("Use again"), no "My products" (D11).
- Discussed: static "look" pictures per category (about 10 categories x 4 looks). Preview made by cutting out her product and placing it on each look, no AI image generation. Problem: a fixed category list cannot cover every product (long tail, digital, services).
- User's idea: after upload, AI looks at the photo and makes 4 to 5 questions/options for that product. Save them, so the same or similar product gets the same questions next time without calling AI again.
- Proposal on top: AI picks questions from our own question bank instead of writing new ones, and saves them under a fixed category name. Hand-made sets for the top categories, AI-made sets for the rest, admin can fix a bad saved set.

### D16. Questions per product: who makes them, who sees them
**Status:** Replaced by D19
- Known categories (clothing, beauty, perfume, food...): our own hand-made questions. No AI call.
- Niche products: AI makes 3 to 4 questions with tap options, in English, from the uploaded photo. Then saved under that category.
- Proposal for scope: the **questions** are shared with all users of that category (they must be generic, no shop or brand names). The **answers** stay private to that user, inside her history. Admin sees new AI-made question sets and can fix or remove them.

### D17. Safety for AI-made questions, and question types
**Status:** Partly replaced by D19 (AI-made questions dropped). Question types (tap only: pick one, pick many, yes/no, "Other") still stand.
- Code check before showing: fixed format, 3 to 4 questions, every question has 2 to 6 options, no cut or empty text, no duplicates, no shop or brand names. Fails: try once more. Fails again: show a general question set that fits any product. The seller never sees a broken set.
- Irrelevant but well-formed questions: code cannot catch these. So a new AI-made set is **not** shared with everyone at first. It is used only for that seller until an admin approves it. Then it becomes global.
- Small link "These questions don't fit": switches to the general set and flags it for admin.
- Wrong questions never block her: every question has a default and is optional, and "Tell us more" is always there.
- Question types: tap only. Pick one (chips), pick many (chips), yes/no (toggle). Every question has an "Other" chip that opens a small text box. No dropdowns, no plain text questions.

### D18. How a new product type is saved and found again
**Status:** Replaced by D19
- Words: **category** = big group (Perfume). **Product type** = exact thing (Perfume › Attar). "Niche" = a product type not on our list yet; we stop using that word.
- Day one: the 22 categories in the prototype, each with our own hand-made questions. A product type uses its category's questions.
- On upload, AI reads the photo and checks the list of all saved product types. Match found: show those questions, AI writes nothing new. No match: AI makes a new name (short, English, general, no brand) and 3 to 4 questions.
- Saved for a new type: name, questions with options, who made it, who sees it (trial: only that seller, until admin OK, then everyone). The seller's answers are not saved there, only in her own history.
- Admin can OK, fix, or join two names for the same thing ("Kitty food" into "Cat food"); both names then lead to the same questions.
- Wrong type: seller taps "change". Questions don't fit: "These questions don't fit" gives 3 general questions and flags the type.
- Honest note: the photo is read on every upload anyway, so saving questions saves little money. The real gain is checked, consistent questions.

### D19. Fixed category list, no AI-made product types
**Status:** Decided (replaces D16 and D18). Questions part replaced by D27 (producer writes questions per post); the fixed category list still stands.
Why: letting AI create and save product types makes duplicates ("cat food", "kitty food", "cat food 1kg"), a list that grows without control, and a big search list for the seller. Cheap OpenRouter models are reliable at picking from a short fixed list, not at naming things the same way every time.
- **Category:** our own fixed list, about 25 (the prototype's 22 plus a few like Pet supplies, Car and bike, Sports). AI pre-selects one from the photo; the seller confirms or taps another. Shown as an icon grid that fits on one screen. No search.
- **Product type:** not a global list. Only 4 to 8 common types of that category as chips, plus "Other" (type it). It is a hint for the prompt. Nothing new is saved to any shared list.
- **Questions:** hand-made per category by us. "Other" category gets the general questions (look, how to show it, what to highlight) plus "Tell us more".
- **Growth:** admin looks at what sellers type under "Other" each month. When something shows up often, we add it by hand.
- Repeat posts skip this step through history "Use again" (D11).


### D20. AI reads the photo after upload (AI #1)
**Status:** Replaced by D21 if D21 is agreed (cost research still useful)
- Two AI steps: AI #1 reads the photo (suggests category, describes the product for the prompt). AI #2 makes the result after Generate.
- AI #1 does use tokens. Estimate from OpenRouter prices (Gemini 3.1 Flash Lite, $0.25/M in, $1.50/M out) and Gemini's image rule (258 tokens per 768x768 tile): about ৳0.04 to ৳0.09 per read. A photo generation is about ৳3, so the read is around 2 to 3% of it. Not measured yet.
- Time: not proven. OpenRouter shows about 0.5 to 0.9 s before the first word for this model, but upload on a slow connection adds more. Realistic guess: a few seconds. Measure with real phone photos on Bangladeshi mobile data.
- Whether she is charged for it: business choice, parked with prices (D2). Simplest: include it in the Generate cost.
- UI: the read runs in the background. She can pick occasion, look and place while it runs; only the category line shows "Reading your photo...".

### D21. Category comes from the shop, not from an AI guess
**Status:** Decided (2026-12-02). The "no AI step before Generate" part is replaced by D27 (producer step); category from the shop still stands.
- What category is used for: which 4 look pictures show, which hand-written questions show (text tools), and the hidden expert recipe in the prompt. Type is only an extra word in the prompt and is optional; questions are per category, not per type.
- Onboarding asks "What do you sell?" as **multi-select** chips, no hard limit, plus "Other" (type it). Saved in the shop profile, editable later.
- On upload, category is already set. One category: zero taps. Several: her categories shown as chips, the category of her last post picked by default. "Other" always there.
- No separate AI step before Generate. The AI that writes the prompt inside Generate reads the photo anyway.
- Why: no extra AI call, no waiting, no wrong guess before Generate. With an unclear photo, her own choice is more reliable than an AI guess.
- Not "detect after generate": category changes the looks and the recipe, so finding out after means she pays again to redo.
- "Other" words for admin: clean them (lower case, trim spaces and dashes) and sort them, so "Solar-Panel" and "solar panel" count together. Different words ("solar plate", typos) stay separate but sit next to each other in the sorted list. It is only a report for a person, so small miscounts never reach sellers.

### D22. Full journey: onboarding, photo, video
**Status:** Open (proposal, built from D3, D8 to D12, D19, D21)
- **Onboarding:** phone + OTP, shop name and logo, "What do you sell?" (multi-select), shop details (phone, delivery charge, cash on delivery, caption language; can skip), then dashboard with free trial credits.
- **Photo:** upload (or "Use again" from recent posts), category pre-set, optional type chip, where to post (default: last place), occasion (default: next festival), look (4 pictures of that category), optional offer, "We will use" chips, Generate with cost shown, result in phone preview, then Adjust (free), Change with AI (credits), Make for other places, Download.
- **Video:** same start (upload, category, place, occasion). Video-only questions not decided yet (D5). Result tweaks are free: text, font, animation, music.
- Open: where she picks Photo or Video (before upload from the tool, or after upload on the same page).

### D23. How the Look pictures work
**Status:** Parked (2026-12-10, see D30)
- A "look" = one picture + a hidden recipe we write once (background, light, things around, angle, mood). One tap replaces the prototype's separate Background, Light, Things around and Angle chips; those move under "More control" to fine-tune the picked look.
- Looks come from a fixed table: category -> 4 to 6 looks, made by us once (pictures can be made with AI one time, offline). About 25 categories x 5 = about 125 pictures. No AI runs when she opens the page.
- Dynamic parts: (1) the occasion adds one festival look first (Eid -> "Eid moon"), (2) her last picked look for that category is shown first, (3) "Other" category gets general looks that fit any product (Plain white, Luxury studio, Home, Outdoor).
- Type does not change the looks; it only adds a word to the prompt.
- At Generate, the prompt is built from: look recipe + category expert tips + type word + occasion + place + what the AI sees in her photo.
- Multi-category seller: category of her last post is pre-set. If it is wrong, the look row shows the wrong products (bottles for a bag photo), so she notices before Generate. First post ever: nothing pre-set, she taps one.
- Later idea: show her own product cut out on each look picture (background removal, no image generation).

### D24. Her own words ("Tell us more")
**Status:** Decided (2026-12-02)
- Yes, she can always add her own words. One optional text box under Look, always visible (not hidden in "More control"). Placeholder example: "put it on a wooden table with red roses".
- Her words win: if they clash with the look recipe, we follow her words.
- She can write in Bangla or English; the AI that writes the prompt turns it into English.
- No extra credits: it is part of the same Generate.
- Most useful for "Other" category sellers, where our looks are general.
- She can skip the look and use only her words. Tapping the picked look again un-picks it.
- Words + no look: her words + category expert tips (basic light and angle for that category). Look + words: her words win, the look fills the rest. No look + no words: the first look is used, so Generate never gets nothing.

### D25. Video: what kind, and what we ask
**Status:** Open (proposal)
- Two kinds (plan v3 cost table): **template video** (her photos + moving text, zoom, music, made by FFmpeg on our server, about ৳0.5 to make, 4 credits) and **AI motion video** (the product really moves, Seedance / Veo Lite, about ৳35 to 40 to make, 60 credits, plan says "later").
- Proposal: launch with template video only. AI motion video later.
- Prototype asks about 20 things for video. Proposal, using the D13 rule:
  - Asked: photos (1 to 6), category (pre-set), where to post, occasion, **video style** (shown as short moving previews, like the photo looks), offer and price (only when the style is "Promo offer"), "Tell us more".
  - From other answers: shape and length from the place (Reel 9:16, about 10 s), music from occasion + category, ending logo and phone from the shop profile.
  - "Many products" style shows only when she uploads 2 or more photos.
  - Under "More control": length, voice reads the offer, highlights (tap chips suggested per category).
  - Free after the result (D5): text, font, animation, music, ending.
- **Length (update):** the place only sets the **default** length, she can change it with chips (6 s, 10 s, 15 s, 30 s). For template video, AI is used only once to plan the video, whatever the length; the longer render is server time, not AI tokens, so length barely changes our cost (not measured yet). Longer videos need more material: about one scene per 2 to 3 s, so 30 s from one photo looks repeated. Suggest 30 s only with 3+ photos. AI motion video (later) is charged by the clip, so its length stays fixed.
- **Style (update, proposal):** split into two taps. **Scene** = where the product is (studio, nature, home, festive...), reusing the photo looks from D23, made by AI photo first and then animated. Plus "my photo as it is" (no scene, cheapest). **Movement** = how the video moves and cuts (slow cinematic, motion graphics promo, benefits one by one, minimal). 5 scenes x 4 movements = 20 results from 2 taps. Scene costs extra credits (one AI photo per scene). Real motion (cloth flowing, pouring) needs AI motion video, later.
- **What "template video" means (clarified):** still pictures that move (slow zoom, slide), with text, price and logo appearing on top, plus music. No template gallery like Canva: she does not pick and edit a template. The AI writes the text, picks the order and timing, and uses the occasion and shop colors. Honest limit: it never looks like real filmed video.
- **Canva concern (user, 2026-12-02):** a plain template video is close to what Canva already does. Our difference without AI motion: no editing work, Bangla text written for her, product put into an AI scene. But "realistic" needs real motion.
- **Research (2026-12-02): can OpenRouter make "real" product videos?** Checked 4 sample videos (Cloud Nine lip product, perfume unboxing, a coffee ad made on InVideo, a course page of AI food clips). Yes, this kind of video can be made with OpenRouter's image-to-video models (30 video models in OpenRouter's live list today; 9:16, first-frame image, many with sound). But every sample is many short shots (3 to 11 cuts) joined by an editor, not one AI clip. Our pipeline would be: AI plans shots, AI photo per shot, image-to-video per shot (or one multi-shot Seedance call), FFmpeg joins and adds text, price, logo. Cost for one 10 s 9:16 clip, raw model price at ৳122/$ (no retries): about ৳38 (Grok Imagine 1.5 Lite) to ৳92 (Seedance 2.0 mini) to ৳184 (Seedance 2.0 / 2.5 Flash). The plan's 60 credits (about ৳36 cost cap) only fits the cheapest models. Not tested: motion quality of cheap models, and whether her real label text (Bangla, Arabic) stays sharp. Must test with real seller photos before deciding.
- **Option to decide:** mixed video. One short AI motion shot (about 5 s, the product really moves) at the start, then template parts for name, price, offer and logo. Realistic where it matters, about one motion clip of cost instead of three for 15 s.

## 2026-12-02 (competitor study)

### D26. Competitor study: Zeely and URLToVideo
**Status:** Open (in progress; nothing generated yet)
Seen in Chrome and on the pricing pages. Zeely was used logged in. URLToVideo was seen logged out, plus the user's screenshots.
- **Zeely, what it does:** a product is saved once (name, description, link, and auto "market intelligence": pain points and purchase triggers). Image ad = product + photo + reference ad from a 2,093-ad gallery + written prompt, then Generate (3 credits). Video ad = product + avatar + written prompt, then "Generate start frame" (3 credits), then a separate video step. Also: "Ad animation" (turns a still ad into motion), ad variations, resize.
- **Zeely, pain points seen:** a big empty prompt box comes first (3,000 to 5,000 characters); "Generate idea" did nothing after 2 clicks; AI model names shown to the user (Nano Banana Pro, GPT Image 2); avatars are mostly Western, and the "Asian" filter mixes in costume and fantasy characters; the reference gallery is US ads (jeans, golf, dog chews); the video is 2 paid steps (start frame, then video); many popups; terms box before the first generate; USD only ($29.95 for 325 credits, so a 3-credit image ad is about $0.28, about ৳34).
- **Zeely, worth learning from:** product saved once and reused; a photo tip panel (good vs bad product photo); auto pain points and buying reasons from the product; "Ad animation" is close to our mixed-video idea.
- **URLToVideo, what it does:** starts from a product URL (Amazon, Etsy, Shein, eBay). Template video = pick a template from a big gallery (helicopter, stick figure, orbit...), upload one image, Generate. Ad video form = name and description (both required), up to 7 images, platform icons, a separate size dropdown, language, length slider 8 to 30 s, target audience.
- **URLToVideo, pain points seen:** sellers on Facebook have no product URL; a login wall before even the manual path; the template screen shows the raw prompt to the user ("Motion Level: Middle, Camera Movement: Zoom In, Clockwise Rotation", "recommended to keep the default"); platform and size asked twice; 22 credits per second, so a 10 s video is about $2.5 to $2.9 (about ৳300 to ৳356) on paid plans; free plan is 50 daily credits with a 7-day expiry and a watermark.
- **Next:** generate one image ad and one video in each tool (needs the user to accept Zeely's terms and log in to URLToVideo), then judge the output quality and write "how we solve it".

## 2026-12-10

### D27. One generation flow for Image, Video and Campaign (team flow)
**Status:** Decided (flow, by the user's team). Details below marked Open.
Source: the user's hand-drawn diagram, discussed with the team.
- **Tools:** three main ones. Image, Video, Campaign (Campaign makes a set of images and videos together). Editing after the result is not planned yet.
- **Steps:**
  1. Upload the product photo. Optional short text from her (about 20 to 30 words), for example a festival or what she wants.
  2. Onboarding data (business category, product types) is pre-selected and can be changed on this screen.
  3. **Producer** (an AI step) reads the photo, her text and the shop data, checks they make sense together, decides what kind of image or video fits best, and writes 3 to 4 questions for this post. It may also ask how many results she wants.
  4. She answers. Answers are simple inputs (tap options, short text).
  5. Video mostly: if the producer thinks more angles are needed, it asks for 2 to 3 more photos. It also detects a low quality photo and enhances it (higher resolution).
  6. The producer turns everything into a final prompt.
  7. **Summary screen:** she reviews the plan, can change it. If she changes it, it is checked again.
  8. Total cost shown (producer step + generation), then Generate.
  9. A prompt can be saved to a "Saved prompts" library for later.
- **What this changes:**
  - D19 and D21: questions are no longer only hand-made per category. The producer writes them per post. Category from the shop (D21) still stands as input.
  - D20: an AI step before Generate is back (the producer). Its cost is now shown to her as part of the total.
  - D17: the safety checks for AI-made questions are needed again.
  - D12: tools go from 5 to 3. Writer and Try-On are not in this list.
- **Open:** see discussion on 2026-12-10 (saved prompt timing, what she sees on the summary screen, where Look pictures fit, input types, who pays if she leaves before Generate, Writer and Try-On).

### D28. Saving a style
**Status:** Decided (2026-12-10)
- "Save this style" is on the **result** screen, not before Generate. She saves only after she likes what she sees.
- It saves only the style part (look, light, mood, angle, occasion feel). The product part of the prompt is left out, so the style works for any product later.
- Same product again: "Use again" from history (D11), not saved styles.

### D29. Checking the producer's questions
**Status:** Decided that the check must exist and be solid (2026-12-10). Exact rules below are a proposal, Open. Question count updated by D44.
- The producer must answer in a fixed format (schema). Each question has: the question text, an input type, options, and a default.
- Input type decides the UI: pick one = chips, pick many = chips, yes/no = toggle, short text = small box, photo = upload (video angle photos).
- Code checks before showing: 3 to 4 questions, known input type only, 2 to 6 options for chips, no empty or cut text, no duplicates, every question has a default, photo questions only for video.
- Fails the check: ask the producer once more. Fails again: show a fallback question set instead. She never sees a broken set.
- Code cannot catch a question that is well formed but does not fit her product. Cover: every question is optional with a default, and a small "These questions don't fit" link switches to the fallback set and flags it for admin.
- **Fallback set (Decided 2026-12-10, confirmed again after the experiment was dropped):** a small set of fallback questions per product category, picked by our code from her category and the tool (image or video), so the result stays close to what she expects. Kept simple, no extra AI. Starts from the hand-made questions per category in D19. "Other" category uses the general questions (look, how to show it, what to highlight). Same set is used for the "These questions don't fit" link.

### D30. No Look pictures or templates in the first release
**Status:** Decided (2026-12-10)
- First release: the producer (D27) chooses the style itself and asks about it with word chips. No Look picture library.
- Look pictures (D23) and image/video templates are **Parked** for a later release.
- Why (user): a picture or template library needs research on what is trending, experiments with our own system, and a tested prompt saved behind each item. That is long and costly. Better to ship first and make the producer good on its own.
- Why (agreed): making the pictures is cheap; the costly part is testing that each recipe gives a result that matches its picture on many different real photos. A picture that promises one thing and gives another is worse than words.
- Later idea: saved styles (D28) come from real results, so they can become a picture library that grows by itself.

### D31. Who pays for the producer step, and the questions experiment
**Status:** Decided (2026-12-10)
- **Charging (user's decision):** the producer step takes credits from her account when it runs. Generate takes the rest. The total she sees includes both. We do not absorb the producer cost.
- Why (user): it is part of the service, needed to make a good result. The producer will be refined over time, so it is worth its tokens.
- Follows from D3 (cost shown before the tap): the button that starts the producer shows its cost, for example "Next · 1 credit". (Replaced by D69: Next shows no number; the 1 credit is part of the total on the upload screen.)
- **Producer failure (Decided):** no refund for the producer step. It tries up to 2 times; after 2 failures the fallback question set (D29) is shown and generation goes on with her answers. The producer cost is taken either way. Our job is to keep failures low.
- **Low balance (Decided):** if her balance is less than the full job, warn her before the producer runs, in simple words: "This job needs about 11 credits, you have 2. Recharge first." with a Recharge button.
- **Final generation gives no output at all (Decided):** at least half of the generation credits come back. The producer credits do not.
  - Research (2026-12-10): providers differ. OpenRouter's Runway Gen-4.5 page says failed generations are not billed (upstream 502 error). OpenAI's Sora 2 API has user reports of being charged for a failed run. So sometimes a failed job costs us, sometimes not.
  - **Rule (Decided 2026-12-10):** provider charged us nothing -> all generation credits come back. Provider charged us -> half comes back. The code decides from the job cost OpenRouter returns. She only sees "10 credits returned" or "5 credits returned".
- **Automatic refunds must be safe (user, 2026-12-10).** Proposed rules, Open:
  - Refund only after the provider's **final** status (failed, cancelled, expired). Our own timeout is not a failure: the job may still finish later, and then she would get the video and the refund.
  - One job can be refunded only once. The provider may send the "failed" message twice (OpenRouter webhooks carry a repeat-safe key for this).
  - The refund can never be more than what that job took from her.
  - Every credit change is saved as its own row (job, amount, reason, system or admin). No silent balance edits. Admin can see and reverse any of them.
  - Alert admin if refunds suddenly jump (for example a provider is down).
  - Manual refunds from the SaaS admin panel are done by a person and saved the same way, with a note.
- **Experiment: dropped (2026-12-10, user).** All questions come from the producer, based on the photo, her text, product type and shop type. Why: the experiment costs time and tokens and is not needed now. The text below is kept only as history.
- ~~Experiment (development stage):~~ run both ways on real products. (A) our own predefined questions, (B) the producer decides everything from the photo. Compare results, then choose: all producer, or predefined for some fixed categories (for example attar, perfume) and producer for the rest.
  - Known risk (user): even a "fixed" category like attar has many kinds, so predefined questions may not fit all.
  - Note: predefined questions do not remove the AI step (the prompt writer still reads the photo), so the saving is small. The real thing to compare is result quality.
  - Proposed setup: about 12 real seller photos from 4 categories, same image model for both, team rates results without knowing which way made them. Also note cost and waiting time per run.

### D32. Summary screen before Generate
**Status:** Decided (2026-12-10). Video only since D46; Image goes straight from answers to the result.
- Shows the plan as simple chips ("Facebook post · Studio · Warm light · Roses · Eid"). Tapping a chip changes it.
- ~~The full prompt is behind a closed "See full prompt" link.~~ Replaced (2026-12-10): no raw prompt is shown. Instead a "Want something different?" text box where she types a change in her own words (Bangla or English); the producer rewrites the plan. Why: editing the raw prompt can remove protective lines (like "keep the label exactly as in the photo") and break the result after she paid. Matches the API design doc's anti-goal.
- Generate button shows the total cost (D31).

### D33. Festival / occasion for image and video
**Status:** Decided (2026-12-10). Exact festival list and the "close" window (about 3 weeks) can be tuned later.
- Festival is not only for ads. It applies to Image and Video too (and Campaign).
- One optional "Occasion" chip row on the upload screen, not a producer question, because it is the same kind of input for every post and the producer should not guess it.
- Default: the next festival only when it is close (about 3 weeks or less). Otherwise "Regular day". Why: if Eid is 2 months away and Eid is pre-picked, her normal posts come out with moons and lanterns. This changes D8's "defaults to the next festival".
- If her own text already says the festival ("Eid offer"), the producer uses that.

### D34. The upload screen (before the producer)
**Status:** Decided (2026-12-10)
- Inputs, in order: product photo (or "Use again" from recent posts), her own text (optional), category (from the shop, can change), occasion chips (D33), "Post on" chips (D9, last place pre-picked).
- Button: "Next". The total cost shows above it (D69). Inputs also include Quality and Length for video (D67). Low balance warning before it runs (D31).
- The producer gets: photo + her text + category + occasion + place. It asks only what is left: scene, style, offer, extra angle photos for video, ad headline and button for ad places.
- "Post on" stays before the producer because it changes what the producer asks (ad fields, vertical shape, video length).

### D35. Extra angle photos for video
**Status:** Decided (2026-12-10). Replaced by D64 (1 photo at the start, the director asks for angles).
- Video: the upload screen takes up to 4 photos from the start, with a tip "More angles = better video (front, back, close-up of the label)". Image: 1 photo.
- The producer asks for more photos only when really needed. That question always has "Skip, use only my photos". A video from 1 photo is weaker but still works.
- Why: asking after the producer runs means she may not have the product with her, leaves, and loses the producer credit.
- Note: D25 said 1 to 6 photos for video; this sets the limit to 4.

### D36. Caption (was Writer) and Try-On
**Status:** Decided (2026-12-10)
- **Caption cost (Decided):** it costs the credits it needs (D3: anything that runs AI costs credits). The button shows the cost before the tap, for example "Write a caption · 1 credit".
- No separate Writer tool. After the result, she is offered a post caption, only if she wants it. Not written automatically.
- Proposal: shown as a button on the result screen ("Write a caption for this post"), not a popup. Zeely's many popups were a pain point (D26).
- The caption uses what the producer already knows (product, occasion, place, shop details like phone and delivery charge) and her caption language from the shop profile.
- Try-On: not in the MVP. Parked for later.
- MVP tools: Image, Video, Campaign.
- **Caption note (Decided 2026-12-11):** tapping "Write a caption" opens a small area in the same panel (not a popup): an optional box "Anything to add?" (example: "free delivery in Dhaka, friendly tone"), language chips pre-picked from her shop (Bangla, English, Mix), then "Write caption · 1 credit".
- After it is written: the caption sits in a text box she can edit herself for free (no AI runs), with Copy. "Rewrite with a note" sends a new note to the AI and costs credits again (D45).

### D37. Pick the tool first, then upload
**Status:** Decided (2026-12-10). Closes the open question in D22.
- Dashboard (and sidebar) has three big buttons: Make an image, Make a video, Campaign. She picks one, then sees that tool's upload screen.
- Why: Image and Video upload screens differ (1 photo vs up to 4, D35), so the screen should be right from the start, not change after she uploads.

### D38. Campaign
**Status:** Decided (2026-12-10)
- One upload (1 photo since D64), occasion, and **several** "Post on" places instead of one.
- The producer runs once and asks its questions once for the whole set.
- Result: one matching item per place, same style so they look like one campaign. Example: Facebook post image, Story image, Reel video, ad image.
- Total cost before Generate is the sum of all items (D31 rules apply).

### D39. Merging with the Generation API design doc
**Status:** Done (2026-12-10). All 5 ideas discussed (D40 to D45).
- `2026-12-09-generation-api-design.md` (written separately, before D27) is updated to match D27 to D38: tool first, upload screen inputs, up to 4 photos for video, 3 to 4 questions with more input types and defaults, fallback questions, ads from the place, Campaign, edits that run AI cost credits.
- Ideas from that doc to discuss one by one, then add here: (1) check image for video (done, D40), (2) Standard vs Pro video (done, D41), (3) text drawn by our code, never by AI (done, D42), (4) director never guesses name, price or offer (done, D43), (5) changes and edits typed by the customer, edits remake only what changed (done, D45).
- Conflict settled: the plan screen uses chips + a typed change box, no raw prompt (D32 updated).

### D40. Check image for video
**Status:** Decided (2026-12-10). From the API design doc (D39, idea 1). Now shown on the same screen as the plan (D46).
- Video only. After her answers, the app makes one picture and asks "Is this still your product?" Yes: continue. No: she types what to change, and it is made again.
- The approved picture becomes the base for every later scene, so it is not wasted.
- Image has no check step: the final image is that picture, and fixing it costs about the same as checking.
- Each remake runs AI, so it costs credits (D3), shown on the button.

### D41. Standard and Pro video
**Status:** Decided (2026-12-10). From the API design doc (D39, idea 2). Answers part of D25.
- Standard: AI makes 2 to 3 still scene pictures, FFmpeg adds camera movement (zoom, slide, light shine, fades), text and music. Cheap, about 1 minute.
- Pro: AI makes a start picture per shot, a video AI turns each into a real moving clip. Expensive, several minutes.
- She picks on the video upload screen, before the producer, because it changes the questions and the price. Each chip shows a 3 second sample (the price shows only in the total, D69), so she sees the difference instead of reading it.
- Still open from D25: real-photo test of video models, and the "mixed video" idea (could become a cheaper Pro later).

### D42. Text as a layer, and light tweaks after the result
**Status:** Decided (2026-12-10), including the tweak list below for the first version. From the API design doc (D39, idea 3).
- All text (name, price, offer, phone, logo) is drawn by our code as a separate layer on top of the picture or video. Never painted by the AI. Why: AI breaks Bangla letters and can get the price wrong; a separate layer also makes text changes free (D3).
- **Principle (user):** after the result she can only tweak the version that is ready. No full editor. Same rule for Image, Video, audio and Campaign. Keep the code simple and still give her some freedom.
- Tweak list (all free, no AI, just a re-render):
  - Text: edit the words, pick from 3 to 4 fonts, size slider. ~~Position presets (top, middle, bottom)~~ removed by D56: the AI already places text where it looks best.
  - "+ Add text": add one new text line (for example a price the result does not have), with the same font, size, position and color options. (Decided 2026-12-10)
  - Colors: text and badge color from her shop colors plus a few ready gradients.
  - Video: the same text tweaks, swap music from a short list, music on/off, ending card on/off.
  - Not included: free drag, layers panel, timeline, cutting clips, effects.
- Technical risk to test early: code-drawn Bangla can break too if the drawing tool does not shape Bangla properly (Pillow needs its "raqm" text layout; FFmpeg's text drawing needs text shaping turned on). Must be tested with real Bangla text before building the tweaks.

### D43. Name, price, offer, phone on the result
**Status:** Decided (2026-12-10). From the API design doc (D39, idea 4).
- No fixed "Text on the post" section. Not every post needs a price, offer or phone, so we do not show those fields to everyone.
- The producer decides what text fits the post, but uses only what she gave (her text, her answers, shop profile). It never makes up a price or an offer. If the post clearly needs a price (an offer poster, an ad) and she gave none, it can ask as one of its 3 to 4 questions.
- If the text comes out wrong or broken, she fixes it after the result with the free text tweaks (D42).

### D44. How many producer questions
**Status:** Decided (2026-12-10). Updates the "3 to 4" in D27 and D29. Numbers replaced by D66 (5 to 6).
- Image: 2 to 4 questions. Video (and Campaign): 2 to 5. The producer asks fewer when it already knows enough.
- Why: the upload screen already gives photo, her text, category, occasion, place and Standard/Pro (D34, D41). What is left: scene, mood or movement, offer or price if needed, angle photos for video, one product-specific question.
- The code check (D29) enforces the range. The numbers are settings, tuned from real use.

### D45. Changes typed in her own words
**Status:** Decided (2026-12-10). From the API design doc (D39, idea 5).
- Three places take a typed change, and each runs AI, so each costs credits (D3), shown on the button: check image remake (video, D40), plan change on the summary screen (D32), "Change with AI" after the result.
- Plan changes: every change costs its small amount. No free changes. Why (user): the amount is tiny, and one simple rule is easier for everyone than special free counts.
- "Change with AI" remakes only the parts that changed (API doc 7.4). A change that is only text ("make the price bigger") needs no AI and is a free tweak (D42).

### D46. Plan and preview screen: video only
**Status:** Decided (2026-12-10). Changes D32 and D40. Updated by D65 (every upgraded photo shown, before and after).
- **Image:** no plan screen. The producer asks its questions, she answers, and the image is made right away. The last button on the questions screen is "Generate" (no number since D69; the total was shown on the upload screen). If something is off, she fixes it on the result (free tweaks D42, or Change with AI D45).
- **Video (and Campaign when it has a video):** one extra screen before the costly step, and it is required. It shows two things together:
  1. **The plan as chips** (place and length, scene, movement, occasion, offer), so she understands what kind of video is coming.
  2. **A preview image** made with her real product, in the video's shape and mood, like one frame of the video.
- **Why the preview image (user's motive):**
  - **The vibe:** she sees how the video will look and feel before paying for it.
  - **Her product is still her product:** when the AI cleans up or upscales her photo, it can change the product itself. Example: she uploads green, unripe strawberries and the AI turns them into ripe, shiny red ones. Then the video shows something she does not sell. The preview catches this before the expensive video is made.
- This merges the check image (D40) and the summary screen (D32) into one screen for video. One look, one approval.
- The approved preview image becomes the base for every scene of the video (API doc 9.2), so it is not wasted.
- Still on this screen: "Want something different?" text box (D32). Each change costs credits, shown on the button (D45).

### D47. Keep her product as it is (Image and Video)
**Status:** Decided (2026-12-10)
- Image has no confirmation step (D46). We keep her product as close to the original as possible, and only make the presentation and look better.
- How: use a good image model, and the producer's prompt always carries a fixed rule: "keep the product exactly as in her photo: color, shape, label, ripeness, texture". Same rule for video.
- No free redo if the product comes out changed. She fixes it with "Change with AI" (credits, D45).
- To watch: which image model keeps products most faithful must be checked when picking the model (separate from the dropped questions experiment).

### D48. Onboarding steps
**Status:** Decided (2026-12-10). Updates the onboarding part of D22.
- Required (only 3): phone number + SMS code, shop name, "What do you sell?" (multi-select categories + "Other", D21).
- Optional: logo, product types (chips shown after tapping a category), shop phone for posters, shop colors, caption language, delivery charge, cash on delivery. Can be skipped and are asked later, the first time they are needed (example: shop phone the first time a caption or poster text needs it).
- Shop colors: if she uploads a logo, our code picks its 2 main colors (no AI, free). She can change them.
- Onboarding makes only her first shop. More shops later from settings (PRODUCT.md: unlimited shops / brand kits).
- ~~Ends with free trial credits.~~ No free trial planned for now (D53).

### D49. Dashboard
**Status:** Decided (2026-12-10), including the 4 checklist items: Create your shop, Make your first image, Add your logo and shop phone, Make your first video. The checklist hides when done and can be closed earlier. Layout like Zeely's Home (D26): sidebar + big tool cards. On a phone the sidebar becomes a bottom bar.
- **Next steps (first visits):** a short "Get started" checklist. Replaces the "go straight into the first image" idea: after onboarding she lands on the dashboard, and the first checklist item is "Make your first image".
- **Tools:** big cards for Make an image, Make a video, Campaign (D37).
- **Past work:** recent posts with "Use again" (D11), link to all posts.
- **Credits and plan:** credits left, plan name (Starter, Pro...; no free trial, D53), when plan credits reset, top-up credits and their expiry (PRODUCT.md: plan credits reset monthly, top-ups last 6 months), Recharge button. ~~Trial shows that results have a watermark.~~ (no free trial, D53)
- Left out from Zeely: competitor spy, Meta campaigns, avatar galleries.

### D50. Where plan v3 is now out of date
**Status:** Noted (2026-12-10). The decision log wins where they differ.
- Plan v3 "AI edit: free 3 times per item, then 2 credits" -> replaced by D45 (every AI change costs credits, shown on the button).
- Plan v3 / PRODUCT.md "Failed job: all credits back" -> replaced by D31 (producer credits never back; generation credits all back if the provider charged us nothing, half if it did).
- Still valid from plan v3 (not discussed yet): daily limits per plan (AI images per day, jobs at once, longest video, files kept: trial 30 days, paid 180 days), monthly AI budget with alerts, per-user cost check. The dashboard (D49) can show the daily limit next to credits.

### D51. Onboarding "What do you sell?" screen
**Status:** Decided (2026-12-11). UI for D21/D48.
- 12 most-picked category tiles on screen, plus "See all 25".
- A search box on top that understands everyday words: each category has a word list (saree, panjabi, three-piece -> Clothing; attar -> Perfume; common Banglish spellings too). No AI.
- No match: "+ Add 'her words' as my own" (the "Other" from D19, goes to the admin's monthly report).
- Product types show as chips only after she taps a category.
- **"+ Add your own" (clarified 2026-12-11):** her words are saved only in her own shop profile, as an "Other" category with her text (trimmed, 2 to 40 characters). Nothing is added to the shared category list. Her uploads with it use the general "Other" questions, and her words are just a hint in her own prompts, so rubbish text only affects her own results. Admin sees these words in the monthly report (D21) and adds a real category by hand when many sellers type the same thing. Helper text under the box: "Only for your shop."
- Picked from 3 versions (tiles + search, type first, big groups). Why: one tap for most sellers, search for the rest.

### D52. Onboarding "Where your details go" preview
**Status:** Decided (2026-12-11). UI for D48 steps 2 and 4.
- One neutral preview for every category, no sample product photos (making and maintaining one per category is work for a screen seen once).
- The product area is an empty dashed box saying "Your product photo goes here", so she does not think every post will look like this.
- Her real details are drawn on it live as she types (logo, shop name, phone, cash on delivery), with small labels pointing at each.
- Title "Where your details go", and a line under it: "Every post gets a new photo and design. Only these details stay the same."

### D53. No free trial for now
**Status:** Decided (2026-12-11)
- No free trial credits and no watermark plan are planned yet. Do not show "Free trial" anywhere in the UI. (Plan v3 and PRODUCT.md still mention a 25 credit trial; that is out of date, see D50.)
- Sidebar bottom shows her plan instead: plan name, credits left, when they reset. It can also show a short video tutorial, or what the next plan adds (an upgrade nudge). Only real, planned things.
- Placement (Decided 2026-12-11): this plan box is pinned to the very bottom of the sidebar, with empty space between the menu and it. The menu stays at the top.

### D54. Product name and details on the upload screen
**Status:** Decided (2026-12-11)
- Upload screen gets "Product name" (optional, short). The AI cannot read the real name reliably from a photo, and the name is used in text on the post and in captions.
- ~~"About this product" (optional): price, size, what makes it special, in her own words. Shown closed as "+ Add product details" so the form stays short.~~ Merged into "Product description" by D72.
- Not Zeely's long product form (niche, value proposition, pain points, purchase triggers). Too much for our sellers.
- "Use again" from history fills these back in (D11).
- **Label (Decided 2026-12-11):** her free text box is called "Product description" (not "Tell us what you want"). It is the only free text box (D72).

### D55. Waiting for questions, and the step 2 summary
**Status:** Decided (2026-12-11)
- After "Next", there is no separate loading screen. Step 2 opens right away; the questions area shows grey placeholder rows (skeleton) with "Preparing your questions...", then the real questions appear in the same place.
- The right column on step 2 is a summary of what she chose in step 1 (photo, product name, category, occasion, place), titled "From step 1", with "Edit" to go back.

### D56. Editing text on the result: layers
**Status:** Decided (2026-12-11). Updates the tweak list in D42.
- No position presets. The AI already places text where it looks best.
- The right panel lists the text layers on the post: product name, offer, price, phone, logo. Each layer: show/hide, and tap to open its edit box (words, font, size slider or - / +, color from shop colors).
- Tapping a text on the preview opens that same layer in the panel.
- Video uses the same layer panel, plus Music and Ending tabs.

### D57. Show cost only where there is a cost
**Status:** Decided (2026-12-11). Narrowed by D69: the total shows once on the upload screen; only extra-cost buttons show a number.
- No "Free" or "No credits" labels anywhere (layers panel, caption edit box, and so on). Free is the normal case, so we do not say it.
- Only places that cost something say so, on the button itself, for example "Write caption · 1 credit". (Generate shows no number since D69.)

### D58. Visual direction: plain but premium
**Status:** Decided (2026-12-11). Brand color: Bright navy (see below).
- Plain colors, not gradients. White and soft grays, plus one brand color used only for what she acts on: main button, selected chip, current step, focus.
- Feel: calm and premium like Shopify admin and Zeely, not "AI tool" looking (no purple-blue AI gradient, no glow, no cream plus terracotta).
- Gradients only in a few special places: empty screen illustrations, maybe the upgrade card. Not on normal buttons (proposal: a gradient button looks like every AI tool; the premium feel comes from crisp borders, soft layered shadows and good spacing instead).
- Why plain: her photos and posts are the colorful part; a calm UI makes them stand out.
- Not black and white like Zeely: Zeely's UI is black and white because its logo is. Our UI color must come from our own brand and logo the same way. (Decided 2026-12-11)
- No green: Helpxon, another product of ours, already uses green. Bottle green, Ink and Jamun in color-options.html were all rejected. (Decided 2026-12-11)
- **Brand color: Bright navy `#2340A8`** (Decided 2026-12-11). Hover `#1C3490`, soft tint `#E8EDFA` (current step, selected sidebar item), text on it white. Picked from navy-shades.html after the color board (color-board.html). Rejected on the way: bottle green, ink, jamun, marigold, deep blue.
- Neutrals: page `#FAFAFB`, cards and sidebar `#FFFFFF`, borders `#E8EAEE` / `#D2D6DD`, text `#191B20` / `#545862` / `#676B75`. Page and sidebar stay white like Zeely, not gray.
- Warmth comes from pictures (her photos, Bangladeshi examples on Home and tips), not from the UI.
- **Fonts (Decided 2026-12-11):** Plus Jakarta Sans for English, Noto Sans Bengali for Bangla (option B in fonts.html). Jakarta is friendly and premium; Noto Bangla renders joined letters cleanly. These are the app's UI fonts; the fonts offered for text on her posts (D56) are a separate list.
- The old DESIGN.md (Alpana, cream and terracotta) is replaced by this direction. It will be rewritten once the brand color and fonts are picked.

### D59. "Library" for past work
**Status:** Decided (2026-12-11)
- The sidebar item for everything she has made (images, videos, campaigns) is called "Library", not "My posts". A video or campaign is not a "post". Same page as D11 history, with "Use again".

### D60. Figma: desktop only, in 3 parts
**Status:** Decided (2026-12-11)
- Screens go into Figma file "Ekattor Studio" at desktop size (1440 wide). No phone versions for now.
- Link: https://www.figma.com/design/48KBqKKolimZvuYkjLmeFC/Ekattor-Studio (pages: Design system, Onboarding, Image, Video).
- Order: Design system page first (variables, text styles, ~8 components), then Onboarding, Image, Video. Campaign later.
- Review after each part before the next one.

### D61. Copy: name the thing she makes, not "post"
**Status:** Decided (2026-12-11)
- "Post" made it sound like we publish to Facebook for her. We do not; she makes things here and uses them herself.
- Use the real thing: image, video, campaign. For all of them together: "your work" and "Library". "Post" stays only for the Facebook kind (for example the "Facebook feed" place chip).
- "Post on" becomes "Where will you use it?". Keep "Recharge" (familiar from mobile recharge).
- Full rewritten copy for onboarding, Home and upload was reviewed in chat (copywriting skill): plain words, every line says what she gets.

### D62. Real pictures and Hugeicons
**Status:** Decided (2026-12-11)
- Product pictures in the designs are made with Figma AI (generate_image, uses Figma AI credits), not pastel placeholder boxes. Placeholder shapes made the screens feel like an AI template.
- Icons come from Hugeicons free set (stroke rounded, MIT license, package @hugeicons/core-free-icons), replacing the hand-written outline icons.
- Sidebar tutorial link becomes a small video thumbnail with play button, title "Make your first image" and "1 min".
- Onboarding to be redone as a split screen: form on one side, brand panel with real product images on the other. Bigger, bolder titles; fewer boxes and borders.

### D63. Account row and menu in the sidebar
**Status:** Decided (2026-12-11)
- Sidebar bottom gets an account row: her shop logo (or the first letter of the shop name), shop name and login phone number.
- Clicking it opens a small menu: Your account, Plan and billing, Help and tutorials, Log out.
- The plan box drops the "Pro adds HD quality..." line to make room. The Home page no longer has its own Credits card; the sidebar plan box already shows credits on every page.

## 2026-12-11 (flow review)

### D64. One photo at the start, the director asks for angles
**Status:** Decided (2026-12-11). Changes D35 and the "up to 4" in D37 and D38.
- Image, Video and Campaign: the upload screen asks for **1 photo**. No extra photo slots and no "more angles" tip.
- Video (and Campaign with a video place): if the director needs an angle, it asks for that exact angle among its questions. Example: "Add a close-up of the label." She uploads it or taps "Skip, use only my photo".
- Image (and Campaign with only image places): the director never asks for angle photos.
- Why (user): most sellers do not know which angle helps. The director knows what the video needs. We assume she has the product with her, so she can take the photo when asked.

### D65. Preview screen: check every upgraded photo, then the look
**Status:** Decided (2026-12-11). Updates D46.
- The AI upgrades (cleans, sharpens) every photo she gives, and any of them can change her product. So the preview screen shows **every** photo, before and after the upgrade, side by side.
- If an upgraded photo looks wrong (color or label changed), she taps "Use my original" for that photo. Free.
- Below the photos: 1 preview image of the scene and the plan chips (D46), for the look of the video.
- Showing the upgraded photos costs nothing extra: the upgrade happens anyway.
- Example screen:
  ```
  Check your photos
  Before      After
  [front]  →  [front]   ✓
  [label]  →  [label]   [Use my original]

  How your video will look
  [ bottle in gold studio ]
  Reel 10 s · Gold studio · Slow · Eid · 30% off

  [ Change · 2 more credits ]     [ Generate ]
  ```

### D66. Director asks 5 to 6 questions
**Status:** Decided (2026-12-11). Replaces the numbers in D44 (Image 2 to 4, Video 2 to 5).
- Image, Video and Campaign: 5 to 6 questions. Campaign asks them once for the whole set (D38).
- The code check (D29) enforces the range.

### D67. Video quality and length on the upload screen
**Status:** Decided (2026-12-11). Adds to D41.
- Video upload screen: Quality (Standard or Pro) and Length (5 s, 8 s or 10 s). A video is never longer than 10 seconds.
- The director never asks about length or quality. These change the price, so they must be chosen before the price is shown (D68).
- Campaign: Quality and Length show only when she ticks a video place. One choice covers every video in the set.
- Campaign with only image places (for example Facebook post + Meta ad): no Quality, no Length, no angle question, no preview. It works like Image.

### D68. Price list: the total is exact from the start
**Status:** Decided (2026-12-11). Numbers are still examples (D2).
- The system does not guess the price. It adds up items from a fixed price list. Example:

  | Item | Credits (example) |
  |---|---|
  | Director (questions) | 1 |
  | Preview (video only) | 2 |
  | Image | 10 |
  | Video Standard 5 s / 8 s / 10 s | 10 / 13 / 15 |
  | Video Pro 10 s | 60 |

- Example: Campaign, Facebook post + Reel, Standard, 10 s = 1 + 2 + 10 + 15 = 28 credits.
- Rule: everything that changes the price (tool, places, quality, length) is picked on the upload screen. The director's questions change only the look, never the price. So the total she sees at the start does not change.
- Our real cost from the AI provider can change (for example a retry). We pay that difference, not her.
- Only extra actions add to the total: Change on the preview screen, Change with AI, caption.

### D69. Where the credit cost shows
**Status:** Decided (2026-12-11). Changes D3, D31, D34, D46 and D57 ("cost on every button").
- Why (user): showing credits many times makes the customer afraid she is paying again and again.
- The **total** shows **once**, at the bottom of the upload screen, for example "This video costs 18 credits". It updates when she changes a choice. In Campaign: "You will get 1 image + 1 video · 28 credits".
- Next, See preview and Generate show **no number**. Credits still go out at those points (Next: director, See preview: preview, Generate: the rest), but she already agreed to them in the total.
- A number shows again **only for extra cost**, on that button: "Change · 2 more credits", "Write caption · 1 credit", "Change with AI · 3 credits".
- Change on the preview screen asks once: "Changing the plan costs 2 more credits. Your total becomes 20." with [Cancel] [Change].
- Her balance shows small in the top corner and goes down quietly. No popup each time.
- The dashboard tool card may show a hint: "Video · from 18 credits".
- Low balance (D31) is checked against the full total before Next.

### D70. Campaign place cards
**Status:** Decided (2026-12-11). UI for D38.
- "Where will you use it?" (D61) shows each place as a card she can tick. Each card has: a small shape picture (square, tall, wide), "Image" or "Video", and one short line.
  ```
  [✓] Facebook post  ▢ square  Image  For your page
  [✓] Reel           ▯ tall    Video  Short video, new people see it
  [ ] Story          ▯ tall    Image  Shows for 24 hours
  [ ] Meta ad        ▢ square  Image  You pay Meta to show it
  ```
- Places (from D9): Facebook post, Instagram post, Story, Reel, TikTok, Facebook cover / YouTube, Meta ad, Google ad.
- She gets one result for each ticked place. The number is up to her.
- Image and Video use the same cards, but she can tick only one.

### D71. Waiting, drafts and partial failure
**Status:** Decided (2026-12-11)
- **Pro video wait:** Pro takes several minutes. She can leave the screen. She gets a notification when the video is ready.
- **Drafts:** if she leaves in the middle (for example after the questions), her work is saved as a draft. When she comes back, she does not pay again for steps she already paid for.
- **Campaign partial failure:** if one item fails and the others work, only the failed item's credits come back, with the D31 rules.

### D72. Upload screen: the full list
**Status:** Decided (2026-12-11). Collects D21, D33, D34, D54, D64, D67, D68, D69, D70 in one place.
- "About this product" (D54) and her free text (D34) are merged into **one** box: "Product description". It holds anything she wants to say: price, size, what is special, the offer. Example: "12 ml, ৳450, long-lasting, no alcohol. Eid offer 30% off." Shown closed as "+ Add product description" so the form stays short.
- Fields, in order:

  | # | Field | Required? | From |
  |---|---|---|---|
  | 1 | Product photo (1 photo) | Yes | D64 |
  | 2 | Product name | Optional | D54 |
  | 3 | Product description, closed behind "+ Add product description" | Optional | D54, this decision |
  | 4 | Category, pre-picked from the shop | Yes, can change | D21 |
  | 5 | Occasion, festival pre-picked when 3 weeks away or less | Yes, can change | D33 |
  | 6 | Where will you use it (place cards) | Yes | D70 |
  | 7 | Quality: Standard / Pro (video only) | Yes | D67 |
  | 8 | Length: 5 / 8 / 10 s (video only) | Yes | D67 |
  | 9 | Total cost line, then "Next" | — | D68, D69 |

- Campaign shows 7 and 8 only when a video place is ticked (D67).

### D73. Build scope: what waits until later
**Status:** Decided (2026-12-12)
- **Later (no card now):** free tweaks on the result (D42, D56), refunds and "credits returned" (D31), listing orders for drafts and Library (needs login), notification when a Pro video is ready (D71).
- **Credit prices:** all prices, including "Change with AI", are set only after the models for every job are chosen. Until then the price list holds example numbers.
- **Occasion:** for now the first chip, "Regular day", is always pre-picked. No festival auto-pick and no festival date list yet (D33 waits).

### D74. Models: a cheap test set and a production set, all in .env
**Status:** Decided (2026-12-12). Prices from model-lab runs (2–4 Dec 2026) and the OpenRouter list (12 Dec 2026), at ৳122 per $.
- Every model is a setting in `.env`, one per job, so the owner can change a model without touching code.
- **Test set (now, lowest cost):**

  | Job | Setting | Model | Cost |
  |---|---|---|---|
  | Director | `DIRECTOR_MODEL` | `google/gemini-3.1-flash-lite` | about ৳0.6 per order |
  | Image, preview, scenes | `IMAGE_MODEL`, `IMAGE_API=images` | `black-forest-labs/flux-3-image-klein` | ৳1.7 per image |
  | Photo upgrade | `UPGRADE_MODEL` (empty = same as image) | same as image | ৳1.7 |
  | Pro video | `VIDEO_ENGINE=comfyui` | LTX-Video on the owner's Mac | ৳0 (Mac power only) |

  Test cost per order: image about ৳2.3, Standard 10 s about ৳7.4, Pro (Mac) about ৳5.7. Fake mode stays ৳0 for code tests.
- **Production set (later, after a test on 4–5 real seller photos):** director `google/gemini-3.8-flash` (backup `anthropic/claude-haiku-5.5`), images `google/gemini-3.1-flash-lite-image` with `IMAGE_API=chat` (backup `bytedance-seed/seedream-5-5`), Pro video `x-ai/grok-imagine-video-1.5-lite` (needs an OpenRouter video engine, later).
- **Never use** `qwen/qwen-image-2.1-turbo`: in the attar test it turned the yellow oil into clear glass.
- Flux Klein left small smudge marks on the glass. Fine for tests, not for customers.

### D75. Campaign: a lead order and one campaign address
**Status:** Decided (2026-12-12, owner). Built in card #33. Adds to D38, D70.
- **Lead order:** a Campaign makes one order per place. One of them is the **lead**: the first video place, or the first place if there is no video. The lead holds the questions, answers and preview, and React uses the normal order routes on it (`/answers`, `/photos`, `/preview`). The lead's id is the campaign id. No new table.
- The other items wait (status `waiting_campaign`). At Generate (or at the answers, if the set has no video), her answers are copied to them and each item is made. The lead's approved preview is the first reference picture for every item, so they look like one set.
- **Credits:** the lead's total is director + preview (if video) + its item. Every other item's total is only its own price, taken at Generate. The sum is the price she saw (Facebook post + Reel, Standard 10 s = 28).
- **One campaign address:** `GET /api/campaigns/{campaign_id}` gives every item's status, progress and results, plus the totals, in one answer. React asks it every 1–2 seconds.
- After Generate, each item is a normal order: "Change with AI" and "Try again" work on one item alone.
- Refunds for a failed item wait for the refund work (D73).
