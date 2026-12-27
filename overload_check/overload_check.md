# Overload check: are the cards readers open already in the top five?

An extra measurement (26 Dec 2026). Nothing in the model, dataset, app, report or slides was changed.

**Setup.** 377 held-out artworks with real Wikipedia clicks (17 languages, 12 months; no article-link fallback labels).
An artwork has 13.1 cards on average; the app hides oil paint, canvas and panel, which leaves 11.2. It shows five.
The numbers are for the five cards a new user sees on the first artwork in the app. I ran the app's own code on all 377
artworks and got the same click numbers. Swipes and the tour variety rule are not part of this.

## Clicks on the artwork's own cards

Every artwork counts equally. Brackets are 95% bootstrap intervals over artworks.

| Which five cards | Share of clicks covered | Share of clicked cards covered | Clicks, without artist cards (222 artworks) |
|---|---|---|---|
| **App (model v2)** | **97%** [96, 98] | **93%** [91, 95] | **86%** [82, 90] |
| Model v2, before hiding materials | 97% [96, 98] | 93% [91, 94] | 86% [82, 89] |
| Random five, materials hidden | 51% [49, 53] | 51% [49, 53] | 50% [47, 52] |
| Random five of all cards | 43% [41, 44] | 43% [41, 44] | 41% [40, 43] |
| Most connected cards in our graph, materials hidden | 59% [54, 63] | 57% [53, 61] | 27% [22, 33] |
| Most clicked card types first (artist, main subject, ...) | 98% [97, 98] | 94% [93, 96] | 88% [85, 92] |

With all clicks in one pot, so that famous artworks count more, the app covers 94% of clicks (random 44%),
and 81% without artist cards (random 44%).

"Without artist cards" keeps the same five cards and ignores clicks on the artist.

## Other denominators (app)

| Clicks counted | Mean per artwork | All clicks in one pot |
|---|---|---|
| On the artwork's own cards | 97% | 94% |
| On any context in our catalogue, also when it is not a card of this artwork | 93% | 85% |
| On any Wikipedia article | 57% | 39% |

## What to keep in mind
- **A simple rule does as well.** Sorting cards only by type, using the click rates of the other half of the artworks, covers
  98%, slightly more than our model (difference 0.6 points, interval 0.0 to 1.2). Model v2 already uses the same type weights.
  So this supports showing five well-chosen cards. It does not show that the full model beats a simple type order.
- **Artist cards carry much of it.** They get 66% of the clicks on own cards, so give the 86% next to the 97%.
- **Readers open few cards.** 184 of the 377 artworks have only one clicked card. Wikipedia also leaves out links with
  fewer than 10 clicks in a month, so rarely opened cards look like cards nobody opened.
- **What the five miss:** mostly influence cards. Readers clicked 50 of them and the five contain 2.
- **It is not a measure of overload.** Clicks show what Wikipedia readers open, not that somebody feels less overloaded.

Code: `overload_check.py`. Tables: `results/` (28 artworks have five or fewer cards to show; without them the app is still at 97%).
