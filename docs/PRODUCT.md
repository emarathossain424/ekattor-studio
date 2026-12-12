# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Static HTML with Tailwind CSS loaded from CDN (user's choice). Production app later: Laravel API + React. The HTML design should be easy to port to React components.

## Users

Facebook sellers ("F-commerce") and small online shops in Bangladesh: clothing, cosmetics, food, gift shops, home businesses, and small digital agencies managing many shops. Most have little AI or software skill. Many work mainly on a phone. Their job: make good product posts for their Facebook page every day, without a designer or copywriter.

## Product Purpose

Ekattor Studio turns one product photo into ready-to-use marketing content. Three tools: Image, Video and Campaign (a matching set of images and videos). A Facebook caption is written only when she asks for it. Users download the files and post them themselves. Success: a seller with no design skill makes a post they are proud of in about a minute, and comes back every week and every festival.

## Positioning

Built for Bangladeshi Facebook sellers specifically: Bangla + English captions written for Facebook, local festival themes (Eid, Pohela Boishakh, Puja, Victory Day, 11.11), prices in Taka, payment by bKash, no prompts or AI skill needed. It sells finished marketing content, not access to AI models.

## Operating Context

- Sellers take product photos on their phone, often on a table or floor at home.
- Content is posted to Facebook pages: square posts, 4:5 feed, 9:16 story/reel.
- Sales peak around festivals; sellers plan campaigns around them.
- Payment by bKash; login by phone number + SMS code.
- Support is expected through WhatsApp / Messenger.

## Capabilities and Constraints

- Outputs: AI product image, short video (Standard or Pro), campaign set, caption on request. One flow for all three: upload, a few quick choices from the AI producer, result (decision log D27).
- Credit cost per action is still being tuned (decision log D2). Numbers in the Figma screens are examples.
- Rules: anything that runs AI costs credits (making, "Change with AI", caption). Text, font, color and music tweaks after the result run no AI and cost nothing. Failed jobs return credits automatically.
- Plans (monthly, BDT): no free trial for now (D53). Starter ৳299 / 300 credits; Pro ৳699 / 750; Business ৳1,499 / 1,600; Agency ৳3,499 / 3,800. Top-ups: 100 credits ৳120, 500 credits ৳550. Plan credits reset monthly; top-ups last 6 months.
- Unlimited shops (brand kits: logo, colors, phone number on posters).
- No direct posting to Facebook; download only.
- App interface language: English. Generated captions: Bangla and/or English.
- Bangla text on images and video must render correctly (drawn as text, not by AI).

## Brand Commitments

- Name: Ekattor Studio (short: 71 Studio).
- Voice: simple English, short sentences, common words. Users are not technical.

## Evidence on Hand

- No real customers, testimonials, reviews, user counts, or results exist yet. Do not invent any. Demo content (shop names like "Rina's Closet", sample products, sample captions) must be clearly example material.
- Prices and credit costs above are confirmed starting values.

## Product Principles

1. Show the result, not the AI. Users see their product as a finished Facebook post before anything else.
2. One task per screen, big targets, plain words. Desktop screens are designed first; phone comes later (D14, D60).
3. Every cost is visible on the button before the tap. Show cost only where there is a cost; never label things "Free" (D57).
4. Local first: Taka, bKash, Bangla captions, Bangladeshi festivals.
5. Never punish trying: edits are free and failures refund.

## Accessibility & Inclusion

Users with low digital literacy and mostly mid-range Android phones. Large touch targets, readable text sizes, strong contrast, no jargon, works on slow connections.

## Design

- Figma (desktop screens and design system): https://www.figma.com/design/48KBqKKolimZvuYkjLmeFC/Ekattor-Studio
- Visual system: DESIGN.md (bright navy #2340A8, Plus Jakarta Sans + Noto Sans Bengali).
- Every product and design decision, with the reason: decision-log.md.
