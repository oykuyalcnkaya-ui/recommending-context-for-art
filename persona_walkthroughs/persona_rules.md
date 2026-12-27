# Persona rules (written before any run)

These are five invented characters played by a script. They are not study participants.
The rules below were fixed before looking at any output, and each persona uses the same rules with feedback ON and OFF.

Common to all: 10 artworks, same first artwork in every run (drawn once with a fixed random seed from the app's 9 starting artworks), then always the app's own "next artwork". The rules look at the card's type and depth layer (L1 basics, L2 context, L3 details), never at whether feedback is on. "Generic material" means the cards the app already marks as generic, such as oil paint or canvas. No reaction times and no 1-5 usefulness score are recorded, because a script has neither.

| Persona | Onboarding answers (familiarity, quiz, wants) | Card rules | Leaves early? |
|---|---|---|---|
| Art expert | Very, correct, details | L1: Too basic. Generic material: Pass. L2: Good fit. L3: More detail. | No |
| Complete beginner | New, "I don't know", basics | L1: Good fit. L2 and L3: Basics first. | No |
| Curious beginner | New, "I don't know", basics | More detail on every card, except generic material: Good fit. | No |
| Artist stories only | Somewhat, "I don't know", basics | Artist card: More detail. Influence card (another artist): Good fit. Everything else: Pass. | No |
| Easily bored | Somewhat, "I don't know", context | Pass if this type of card was also rated on the previous artwork, otherwise Good fit. | Yes: moves on after 3 cards, or after the second Pass. Still opens all 10 artworks. |
