# Player's guide

> **Spoilers.** This covers the whole year, the shops, the friends and every way the story can end. If you want to find
> things out for yourself, come back after a first playthrough.

## The year

- A year is four seasons (Spring, Summer, Autumn, Winter) of 13 weeks each, 52 weeks in all. A week starts on Sunday
  here, as the game's calendar does.
- Each day has six parts: Morning, Noon, Evening, Night, Late Night, Midnight.
- Money is shown as "G" and the status screen shows up to 9999G.
- Mari's training ends on the last Saturday of the year. Two weeks before, and again in the last week, Mimi counts down
  ("Two more weeks and your fashion training's over!").
- In the last weeks you can no longer take a job: the job board says "we have to go back to the Land of Magic soon".

## Stats, style levels and designs

**The six stats.** Mari trains six numbers: **Stamina, Intelligence, Refinement, Style sense, Kindness and Humor**. Each
can reach **999**. A seventh number, **Style points**, goes up by 1 each time an activity raises any stat ("Experience
up!"), and by 1 to 3 for a Fashion Festival result (below). What Style points are used for is not known.
After an activity the game lists what rose, for example "Refinement 1 went up! Style sense 1 went up! Kindness 2 went
up!" after a sweets-shop meal.

**What trains what.** Eating and drinking is decoded exactly and is in the next section. Most other activities give a
fixed amount of 1 to 4 to one to three stats; their exact values are not known. By their names, reading and study probably
raise Intelligence, jogging, skating and swimming Stamina, and tea and kimono Refinement.

**Style levels.** There are eight styles, and each has a level from 0 to 4 (the *View levels* screen shows them). A style
level is **not** earned directly: it is computed from the stats. First each stat is turned into a **rank**, which is the
stat divided by 20, rounded down, and capped at 15 (so a stat of 300 is the top rank). Then each style takes the *lowest*
rank among the stats it depends on, and looks up its level in a table. A test with Intelligence set to 256
(rank 12) gave Basic level 4, as the table says.

| Style | Depends on (lowest of) | Stat needed for level 1 / 2 / 3 / 4 |
| --- | --- | --- |
| Casual | Style sense | 20 / 40 / 80 / 140 |
| Basic | Intelligence | 20 / 40 / 120 / 220 |
| Boyish | Stamina, Humor | 40 / 80 / 140 / 260 |
| Sexy | Stamina, Style sense, Humor | 40 / 100 / 160 / 280 |
| Street | Style sense, Humor | 60 / 120 / 180 / 280 |
| Romantic | Style sense, Kindness, Humor | 60 / 100 / 200 / 280 |
| Feminine | Refinement, Kindness | 40 / 120 / 220 / 280 |
| Elegant | Intelligence, Refinement, Style sense, Kindness | 20 / 140 / 240 / 300 |

"Stat needed" is the lowest value every listed stat must reach. So Casual and Basic come easily from one stat, while
Elegant level 4 needs four stats at 300. Casual level 4 needs only 140 Style sense.

**Designs.** Each time a style level goes up, the game says "(Style) level went up!" and four new designs "pop into her
head". There are 128 of them: 8 styles, 4 levels, 4 designs. Style level and stat values decide what you can
make; the lists below are what each level gives.

| Style | Level 1 | Level 2 | Level 3 | Level 4 |
| --- | --- | --- | --- | --- |
| Casual | Relaxed Ethnic, Bunny Mambo, Autumn Dress, Star Sign Skirt | Pleated Dress, Summer Fun Dress, Jumper Skirt, Ribbon Cutie | Spring Maiden, Lovely Dress, Autumn Knit, Cozy Dress | Relaxed Slim Pants, Pretty Denim, Plaid Coat, Liberty Check |
| Basic | Prim and Proper, Sleeveless Dress, Blazer & Beret, School Duffle | Terry Hoodie, Fluffy Dress, Argyle Club, Beret & Peacoat | Basic Variation, Bermuda-chan, Ivy Cardigan, School Mod | Knit Vest, Little Marine, Club Jacket, Saint School |
| Boyish | Sporty Leisure, Summer Military, Snow Sweater, Duffle & Turtleneck | Onion Boy, Pirate Boy, Leather Vest & Pants, Varsity Jacket Look | Marshmallow Hat, Hoodie & Mini, Pantsuit, Denim on Denim | Seashell Cap, Pumpkin Head, Safari Mood, Knit Cap Boy |
| Sexy | Sexy Metallic Pants, Paradise Resort, Mini Paris Suit, Long & Hot | Active Heart, Hot Pants Look, Snow Leopard Look, Mannish Coat | Dancing Night, Sheer Girl, Western Girl, Cruising Night | Sexy Slit, Tropical Summer, Exotic Night, Sexy Lion |
| Street | China Kids, Sailor Bloomers, Punk Fan, Layered Look | Sweet Girl, Little Girl, Black Tiers, Bunny Mood | Puppy Cap, Street Gunman, Friday Night, Mini Duffle | Pretty Frills, American Girl, Pumpkin-chan, Fur Mania |
| Romantic | Frilly Spring, Daisy Romance, Double Blouse Frills, Winter Rose | Flower Petticoat, Sunflower Girl, Frills on Apron, White Scene | Layered Spring, Romance Breeze, Layered Autumn, Layered Deluxe | Rose Collection, Layered Summer, Pirate Romance, Frilly Teddy |
| Feminine | Light Suit, Summer Holiday, Double Long Coat, Fur Mini Coat | Soft Elegance, Feminine Dress, Mini Knit Dress, Roomy Down Jacket | Frill Jacket & Pants, Summer Vacation, Down Jacket Madame, Leather Ensemble | Sash Belt Suit, Travel Culottes, Flared Pants Look, Mini Tweed Coat |
| Elegant | White Chiffon, White Cocktail, Velvet Rose, Milky Way | Sunset Light, Summer Angel, Alyssum Lady, Platinum Elegance | Night Funny, Oriental Night, Formal Night, Blackbird | Floral Princess, Flower Decoration, Romantic Bell, White Elegance |

- Mari starts with a few basic designs in each style (Basic Dress, Spring Coat and so on).
- **Outfits are seasonal.** Clothes are sorted into Spring, Summer, Autumn and Winter. If you have made an outfit and it
  does not show up in the wardrobe, or you cannot wear it, check the season: it is probably meant for a different one.
  Make or buy clothes for the season you are in, and keep a set for each. (Seen in play; the exact rule, and whether
  year-round clothes exist, is not yet checked in the code.)
- The special outfits (work uniforms, sports wear, gifts, weddings, kimono) probably come from events and activities, not from
  levels.
- A stat of 300 or more is the top rank, so there is no gain in training one stat past 300.
- Tip: Casual and Basic are cheapest, Elegant dearest. To fill the notebook you need every style at level 4, which
  means Humor, Style sense, Kindness, Refinement, Stamina and Intelligence all high.
- For many outings Mimi has the matching outfit ready ("I went ahead and made it for you!").

## What food and drink do

Every meal raises stats; the amounts are fixed per item. Columns are Stamina (Sta), Intelligence (Int), Refinement
(Ref), Style sense (Sty), Kindness (Kin) and Humor (Hum). Prices and menus are in the next section. A
sweets-shop order (Tasty Juice and Exciting Parfait) gave exactly the sum shown here.

| Menu | Item: stats gained |
| --- | --- |
| Park stall | Ice Pop, Ramune, Shaved Ice: Sta +2 each |
| Cafe | Relaxing Coffee: Sta 1, Kin 1. Romantic Tea: Ref 1, Kin 1. Pretty Cake: Kin 2. Crispy Toast: Sta 1, Kin 1. Hearty Sandwich: Sta 2, Kin 1 |
| Sweets shop | Tasty Juice: Sty 1, Kin 1. Exciting Parfait: Ref 1, Kin 1. Kelp Tea & Crackers: Kin 2. Happy Anmitsu: Sta 1, Kin 1. Foie Gras Rice Pot: Sta 2, Kin 1 |
| Coffee | Grown-up Coffee: Int 1, Ref 2. Warming Coffee: Int 1, Kin 2 |
| Set-meal diner | Mom's Curry: Kin 2. Pork Cutlet: Sta 1, Kin 1. Grilled Fish: Int 1, Kin 1. Fried Platter: Sta 1, Int 1, Kin 1. Rice & Miso Soup: Sta 1 |
| Miracle Burger | Dream Cola, Shake, Fries, Miracle Burger: Hum +1 each. Double Miracle Burger: Hum 2. Jumbo Drink: Sta 1, Hum 1. Big Big Parfait: Sta 1, Hum 2. Greedy Lunch: Sta 2, Hum 2 |
| Italian | Fluffy Cappuccino: Int 1, Ref 1. Grown-up Tiramisu: Int 1, Ref 1. Spaghetti: Sta 3. Pizza: Sta 4 |
| Ramen shop | Tasty Ramen: Sty 1, Kin 1. Huge Gyoza: Sta 1, Kin 1. Heaped Rice: Sta 1 |
| Hotel Tea Room | Every item: Ref 2, Sty 1 |
| Hotel Sky Lounge | Soft Drink, Barley Tea: Ref 1. Sky Lunch: Ref 1, Sty 1, Kin 1 |
| Hotel Fancy Restaurant | Orange Juice: Int 1, Ref 1. Grape Juice: Int 1, Sty 1. Barley Tea: Ref 1. Real Grape Juice: Int 2, Ref 2, Sty 2. Grown-up Drink: Int 1, Ref 2, Sty 1. Special Lunch: Int 2, Ref 3, Sty 2. Special Dinner: Int 2, Ref 4, Sty 2 |
| Festival stalls (probably) | Sta +1 each |

- The big meals are the best value for the trained stats: the hotel's Special Dinner (100G) gives the most of any food,
  and cheap Italian food is the fastest way to raise Stamina. The 100G Foie Gras Rice Pot gives only Sta 2, Kin 1.
- Spaghetti is marked 10G on the menu, but the game's price table says 9G; the cause has not been seen on screen.

## The year-end verdict

On the last day Mimi sums up the year by how many designs are in the notebook. There are five messages, from "you
didn't pick up very many designs" to "you filled your design notebook". The more designs, the happier the
epilogue (below). The exact cut-offs are not known; the safe plan is to reach level 4 in as many styles as you can.

## Places, menus and prices

Every price is in G. Menus list what you can do or buy. Where a row sits is read from its name; the building each
group belongs to is a likely reading unless it names itself.

| Group (likely place) | Items |
| --- | --- |
| Home or bookshop | Funny Manga, Stylish Fashion Mag, A Difficult Book, Grown-up Magazine, Nap |
| Park (free) | Stroll the Grounds, Read on a Bench, Light Jog, Inline Skating, Rest in the Shade, Go for a Walk |
| Park stall | Ice Pop 2, Chilled Ramune 2, Strawberry Shaved Ice 3 |
| Library | Look Around, An Interesting Book, A Difficult Book |
| Cafe | Relaxing Coffee 4, Romantic Tea 4, Pretty Cake 5, Crispy Toast 4, Hearty Sandwich 6, Tasty Juice 5, Exciting Parfait 7 |
| Sweets shop | Kelp Tea & Crackers 4, Happy Anmitsu 7, Foie Gras Rice Pot 100 |
| Coffee | Grown-up Coffee 6, Warming Coffee 8 |
| Set-meal diner | Mom's Curry 6, Pork Cutlet 7, Grilled Fish 7, Fried Platter 8, Rice & Miso Soup 2 |
| Miracle Burger (as a customer) | Dream Cola 2, Dream Shake 3, Dream Fries 2, Miracle Burger 3, Double Miracle Burger 5, Jumbo Drink 6, Big Big Parfait 9, Greedy Lunch 12 |
| Italian restaurant | Fluffy Cappuccino 6, Grown-up Tiramisu 8, Spaghetti 10, Pizza 12 |
| Ramen shop | Tasty Ramen 5, Huge Gyoza 5, Heaped Rice 1 |
| Hotel, Tea Room | Black Tea 8, Cheesecake 8, Shortcake 8, Chiffon Cake 9, Mille-feuille 10 |
| Hotel, Sky Lounge | Soft Drink 5, Barley Tea 5, Sky Lunch 15 |
| Hotel, Fancy Restaurant | Orange Juice 7, Grape Juice 7, Real Grape Juice 60, Grown-up Drink 40, Special Lunch 60, Special Dinner 100 |
| Clothes shop | Long Socks 10, Navy Socks 10, Baggy Shirt 20, Loose Pants 30, Padded Vest 50 |
| High-class boutique | Designer Sunglasses 80, Designer Handbag 100, Lady's Hat 100, Waist Chain 200, Stylish Stole 500 |
| Fancy Shop | Spring Perfume 30, Shuriken 30, Alice Doll 80, Teddy Bear 150, Witch Hat 300 |
| Festival stalls | Candied Apricot 2, Cotton Candy 2, Fried Noodles 2, Takoyaki 2, Something Dark 2 |
| Sports club (10G a visit) | Swimming, Aerobics, Weight Machines |
| Tennis | Just Play, Get Coaching, Go All Out |

- The hotel only opens parts at some hours; at some times of day "only the sky lounge is open".
- Shops and the like ask "Go into the (place)? Yes No" at the door. The town also has a bowling alley, a bookstore, an
  arcade (with a crane game), an observation deck, a supermarket ("nothing we really need right now"), a karaoke place
  and the Fashion House.
- If you cannot pay, Mimi stops you: "there isn't enough money!"
- What the foods and goods *do* (stats, mood, new outfits) is not known.

## Part-time jobs

There are four, advertised on the notice boards in town. Mimi asks "are you going to try a part-time job?", then lets
you read the ads and pick one. All four pay by the hour and work **Monday to Friday, daytime**.

| Job | Pay | Notes |
| --- | --- | --- |
| Miracle Burger, counter staff | 40G an hour | Uniform change at the shop. "Welcome! Would you like fries with that?" |
| Family Restaurant, waitress | 40G an hour | Cute uniform. |
| Fancy Shop, sales staff | 35G an hour | Surrounded by cute goods. |
| Mach Express, rider | 30G an hour | Needs a bike. Mari has no licence, so **Mimi turns into a bike** each shift. |

- You can quit any job from the prompt "You can quit your current part-time job", and go back later by asking again
  ("Could I possibly have a part-time job here again?").
- Before a shift Mimi reminds you ("it's almost time for your part-time job!"). Going to the workplace too early gets
  "it's not time for your job yet!".
- Each job has its own uniform outfit in the notebook (Miracle Burger, Family Restaurant, Fancy Shop); the Mach Express
  rider suit is shown as "It's a rider suit! Cool, huh?".
- Hours worked and the exact paid total per shift are not known; the posted rate is the one to count on.

## Lessons and clubs

- **Kimono dressing class**: once a week, **10G a lesson**. If you skip it or lack the money, Mimi says so. If the day or
  time is wrong the school tells you ("there's no class today", "it's not time for the kimono class yet"). The kimono outfits
  (Hakama, Furisode, Yukata) are in the notebook, and a kimono is worn for the lesson. Which lesson unlocks
  which is not known.
- **Cooking class**: also once a week, **10G a lesson**; Mimi asks Mari to change into cooking clothes first.
- **Sports club**: **10G a visit**; swimming, the gym (training room) and aerobics. The club also has an indoor
  tennis court, a jacuzzi and a sauna.
- **Tennis**: with Erika's group, or coached by Ichijo. You choose Just Play, Get Coaching or Go All Out. Tennis Wear
  is needed.
- **Skating**: Kanako teaches Mari in the park and finally gives her the skates ("You're a real skater now!"). After
  that you can skate in the park for free.
- **Karaoke**: Ichijo works at the karaoke place at certain times; if he is out you are told. He is also
  seen working at a restaurant ("Hahaha, I work part-time here!").
- **Library, park, arcade, observation deck**: free or cheap ways to pass time (see the price table).

## Friends and outings

Friends phone or walk up with an invitation; you can usually answer "Yes" or "Sorry, I can't...". The same invitation
is worded for "this Saturday" and for "tomorrow", and on the day Mimi checks that you remember it.

| Who | Outings seen in the script |
| --- | --- |
| **Kanako Hirose** | Her own birthday party, the beach, a barbecue, a hot pot party at her place, skating, cooking together |
| **Haruki Ichijo** (Kanako's senpai from high school) | Baseball games (Mari plays too), a festival, the houseboat and fireworks, skiing, his birthday party at Kanako's, karaoke, dinner after work, a drive |
| **Akemi** | Horse riding, a concert, martial arts |
| **Ayaka Kirishima** | A classical concert, the art museum, fireworks, moon viewing |
| **Erika** | A cruise, tennis with her group |
| **Tsujii** | Invitations passed on through Ayaka |
| **Itsuki Sakuragi** | A live show, a jazz concert (his sister plays), a drive out Hakone way, the houseboat and fireworks |

For most outings Mimi has the right outfit ready, and the summer events (beach, barbecue, fireworks, festival) have a
yukata or swimsuit. Who invites you to what depends on the date; the exact conditions are not known.

## The Fashion Festival

At the Fashion House, in the evening, there is a contest: **Fashion Festival '99**. Entry is **10G**, and the winner
takes **100G**.

- You can enter or just watch. Mari has been entry number 15 in the scenes seen.
- Five judges react to what you wear, so the outfit's style presumably decides the result.
  - **Micchi**, a high school girl, comments on how trendy a look is.
  - **Ginji**, an old man, likes brides and modest looks, and objects to a bare belly button.
  - **Ota-kun**, an anime fan, is happy with animal looks, fairies and nightgowns.
  - A **tipsy old man** reacts to every look by asking you to have a drink.
  - **Hanamori-kun**, a young flirt, falls for glamorous looks and sometimes spouts poetry.
- After the results Mimi says either "today was a total disaster", "you did it today!" or "congratulations on your big
  win!", so there are three outcomes: a poor result, a prize, and winning. There is also a Special Prize and a Judges'
  Prize.
- You can enter more than once (Mimi's lines refer to "next time"). The contest gives 1 to 3 Style points.

## The last weeks

1. Two weeks from the end: Mimi reminds you.
2. In the final week Mimi urges you to say goodbye to your friends, naming them one by one. You decide whom to tell, and
   the story is "I have to move back in with my parents overseas".
3. A farewell party is held at Mari's house on the last Saturday ("Let's have a blast at your farewell party!").
4. Mimi gives the year-end verdict by the number of designs (above).

## How it ends

On the last day, Mari decides to tell one friend the truth: "I'm going to tell (Ichijo-san / Tsujii-san /
Sakuragi-san) everything!" Mimi guesses who it is first.

- Before this scene the game counts up to six story flags and keeps the total (and which ones are set). That
  total decides the scene that follows, but which flag belongs to which friend, and what sets each one, is not known.
  The more time and outings you share with a friend, the likelier they are to be the one.
- The three friends with a confession scene are **Ichijo**, **Tsujii** and **Sakuragi**. Kanako, Akemi,
  Ayaka and Erika probably get a goodbye at the farewell party only.
- Each confession scene is the same: Mari says she came from the Land of Magic, that she has to return today, and
  that meeting them made her happy; the friend reacts, then goodbyes are shared.
- **April 1st epilogue.** Months later, a new season begins. Mari (now a high school student in the human world) calls
  you to "the usual park on April 1st". Each of the three friends comes, finds her, and promises to keep seeing her
  as before. Her little sister **Emi** introduces herself to everyone.
- The epilogue has **three versions**, picked by how well the year went:
  1. "I wish I'd picked up a few more designs first!" (few designs).
  2. "People now call me pretty stylish" (a fair number).
  3. "I'm the most stylish girl in school!!" (a full notebook).
  How the three are chosen is not fully known; it probably follows the year-end verdict.
- The game's staff roll plays after that, then the save screens and the title.
