"""v0.4.90 Example narration for trying a graphic type before you add it (motiontry.py).

Every name, place, club, company and figure here is made up. An example is shown only when your own narration has no
passage that type can be made from, it is always labelled "Example" on the screen, and it can never be added to your
edit (only a graphic made from your own narration can). Written the way a documentary narrator writes, one script per
kind of story, so every graphic type of every collection is found in them (tests/test_v090.py checks it).

The *_MORE scripts were the tests' sample scripts (tests/niche_scripts.py imports them from here, unchanged).
"""
from __future__ import annotations

# v0.4.90 The six original true-crime graphics: findings, timeline, contradiction, legal, digital evidence, turning point.
TRUECRIME = """# The Quiet Road — Lena Marsh
**Recording date:** November 24, 2026
## Chapter 1 — The last day
On March 2, 2023, Lena Marsh finished her shift at the Harlow clinic. At 6:10 p.m., a coworker watched her drive out of the parking lot. At 8:40 p.m., a neighbor saw her car turn into the lane. At 11:15 p.m., her phone connected to a tower near the farmhouse for the last time.
The valley was quiet that night. Nobody heard a thing. The road outside stayed dark until morning.

## Chapter 2 — What investigators said
Sheriff Ruth Calder outlined the investigation at a March 9 briefing. Calder said robbery and a break-in were possibilities. She said investigators had found no indication Lena was involved in drug activity. Calder said the broken kitchen window was being examined. No motive had been publicly announced as of March 20.
The farmhouse was sealed for weeks. Neighbors kept their children inside.

## Chapter 3 — Two stories
Daniel Marsh told detectives he never left the truck stop in Corwin that night. His sister told reporters she saw his truck in the farmhouse lane just after midnight.
Only one of them could be right. Detectives went back to the evidence.

## Chapter 4 — The evidence
Detectives recovered surveillance video from a gas station on Route 9, cell phone records from the night of the killing, and a fingerprint on the kitchen door. Police said the truck drove north on Route 9, crossed the Corwin bridge, and turned onto the farm road.
It took months to put the pieces together. The file grew thicker every week.

## Chapter 5 — The break
Would anyone ever be held responsible? On October 12, 2023, Daniel Marsh was arrested at a truck stop in Corwin.
Everything changed after that day. The questions were about the clock now.

## Chapter 6 — The court
On November 3, 2023, Daniel Marsh was charged with second-degree murder and pleaded not guilty before Judge Alan Reyes. On May 9, 2025, a jury found him guilty, and he was sentenced to life in prison.
The family sat in the front row. They held hands when the verdict was read.
"""

# v0.4.90 Fictional versions of the passages the remaining graphics are found in.
COMBAT = """# Iron — Marcus Vane
## Chapter 1 — The tape
Marcus Vane stood five feet ten inches tall, with a 71-inch reach and a record of 50 wins, 6 losses and 44 knockouts. Tommy Rourke stood six feet one inch, with a 76-inch reach and a record of 10 wins, 1 loss and 7 knockouts.
On paper it made no sense. The promoters sold it anyway. Millions of people bought the fight.
The arena was full hours before the first bell. Nobody knew what to expect.

## Chapter 2 — The belts
In 1986, Vane defeated Carl Benton to win the WBC heavyweight title. In 1987, he beat Jimmy Shaw for the WBA title and then defeated Tony Tull to take the IBF belt. In 1990, he lost to Buddy Doyle in Osaka and the titles were gone.
The shock went around the world. Bookmakers had made Doyle a forty-two to one outsider. Nobody had seen it coming.
Vane never quite recovered his aura. The years that followed were turbulent.

## Chapter 3 — The legacy
The Gravedigger's rivalry with Shane Michael defined an era of wrestling. In 2009, he beat Michael at Night of Legends in a match many still call the greatest ever. In 2014, his streak ended when Bruno Larsen pinned him. In 2020, he returned one final time before announcing his retirement.
The crowd fell silent when the streak ended. Fans still argue about that night.
His farewell was emotional. The lights went out for the last time.
"""

ENTERTAINMENT = """# Midnight — Marcus Gray
## Chapter 1 — From king to chaos
In 1982, Marcus Gray released Midnight and broke through to a global audience. In 1984, he won eight Grammy Awards in a single night. In 1993, he was accused of fraud and the scandal followed him for years. In 2001, he returned with Afterglow and filled stadiums again.
Few careers have climbed so high or fallen so hard. Fans never stopped arguing about him.
The music outlived the headlines. The world kept dancing.

## Chapter 2 — The numbers
Midnight sold more than 70 million copies worldwide and spent 37 weeks at number one. It won 8 Grammy Awards, and its videos drew 500 million views on YouTube.
Critics called it the album that changed pop. Radio stations played it around the clock.
Other artists spent decades chasing it. Nothing quite caught up.
"""

DOCUMENTARY = """# The Empire That Sold Everything — Norvik
## Chapter 1 — The giant
By 2007, Norvik employed more than 100,000 people in 120 countries. It sold 437 million phones that year and held 40 per cent of the global market.
Executives believed the lead could never be lost. Analysts agreed. Few imagined what was coming.
The company had reinvented itself before. It expected to do so again.

## Chapter 2 — The fall
In 1998, Norvik became the world's largest phone maker. In 2007, a rival launched the first touchscreen phone and Norvik struggled to respond. In 2013, Norvik sold its phone business to a software giant. In 2016, the brand returned under a new licence.
It was one of the fastest collapses in corporate history. Thousands of jobs went with it.
The country felt the loss for years. A generation of engineers moved on.
"""

DOCUMENTARY_TIMELINE = """# The Bridge — Halden Works
## Chapter 1 — Building the bridge
On April 3, 1961, engineers broke ground on the Halden river crossing. On August 19, 1963, the two halves of the main span met over the water. On May 30, 1964, the bridge opened to traffic.
Crowds lined both banks for the opening. Children were given the day off school.
For a generation it was the pride of the valley.
"""

FOOTBALL = """# The Long Season — Rafael Costa
## Chapter 1 — The road to the final
Harbor City's 2022 campaign in the Champions Cup was relentless. In the round of 16, Harbor City beat Milano Rossa 2-1 on aggregate. In the quarter-final they knocked out Lisbon Athletic 6-4 on aggregate. Harbor City beat Valle Amarillo 5-2 on aggregate in the semi-final, but lost to Castellan 1-0 in the final.
The players walked off in silence. The supporters stayed long after the whistle. It was a season that deserved more.
Some of them would never get that close again. The dressing room was quiet for a long time.

## Chapter 2 — The system
Anders Kell set up his side in a 4-3-3 formation built on a relentless high press. When they won the ball, they hit teams on the counter-attack, and the full-backs pushed forward down the right flank.
It changed the league. Other managers copied it within a season. Pundits called it heavy metal football.
Few teams could live with the intensity. The league had never seen anything quite like it.

## Chapter 3 — The arc
In 2009, Rafael Costa joined Castellan for a world-record fee. In 2014, Costa suffered a serious knee injury that kept him out for months. In 2016, Costa returned and won the European Championship with his country.
Nobody had written a story like it. His critics went quiet. The boy from the island had done it again.
"""

# v0.4.90 Sports editorial graphics (sportsgfx.py): a name, a date and venue, numbered goals, the big number, a step
# back in time, stacked figures and a headline.
SPORTS = """# The Number Nine — Dario Velez
## Chapter 1 — The boy
Dario Velez.
The sixth of April, twenty ten. Estadio Mirador.
One. Twenty-one minutes, from the edge of the box. Two. Thirty-seven, calmly past the keeper. Three. Forty-two, a chip.
Four goals. One night.

## Chapter 2 — The years
Ten years earlier, he was a boy kicking a ball against a garage door.
By nineteen he had 12 goals, by twenty-one he had 31 goals, and by twenty-three he had 58 goals.
This team was a one-man show.
"""

# v0.4.80 Five more true-crime graphics (cinegfx/collections/truecrime_more.py). A fictional case, written the way a
# narrator writes, with one passage for each: the 911 call, the person file, the messages, the distance, the money.
TRUECRIME_MORE = """# The Quiet Road — Lena Marsh
**Recording date:** November 24, 2026
## Chapter 1 — The call
At 2:14 a.m. on March 3, 2023, a woman called 911 from a farmhouse outside Harlow. “He is in the house and he will not stop banging on the door,” she told the dispatcher.
The line went dead eleven seconds later. Nobody in the valley had heard a thing. The road outside was empty and dark.
By sunrise, the farmhouse was surrounded by patrol cars. Neighbors gathered at the end of the lane and waited for news.

## Chapter 2 — The husband
Investigators turned to Daniel Marsh, 41, Lena Marsh’s husband of twelve years and a long-haul truck driver who lived on the property. Within a week, detectives named him a person of interest.
Friends described a quiet man who kept to himself. Some of them had not seen him in months. Others refused to talk at all.
The house sat empty for the rest of that spring. The family kept the curtains closed.

## Chapter 3 — The messages
At 9:12 p.m., Lena texted her sister: “Dan is back early and something is wrong.” At 9:20 p.m., her sister replied: “Call me right now.” At 9:31 p.m., Lena called her sister, and the call lasted four minutes.
Her sister would later say it was the last time they spoke. She remembered the silence on the line more than the words. She has never forgotten it.
For months, nobody outside the family knew those messages existed. The investigation moved slowly through the summer.

## Chapter 4 — The drive
Daniel Marsh told detectives he spent the night at a truck stop in Corwin. The drive from the truck stop in Corwin to the farmhouse is 38 miles, about a 45-minute drive at night. A receipt put him at the truck stop at 1:05 a.m., and the 911 call came at 2:14 a.m.
Detectives drove the route themselves more than once. They timed every stretch of the road. They wanted to know if it could be done.
The answer changed the direction of the case. From that point on, the questions were about the clock.

## Chapter 5 — The money
In January 2023, Daniel Marsh took out a $750,000 life insurance policy on his wife and named himself the sole beneficiary. Two weeks before her death, $18,000 was transferred from the couple’s joint account to an account in his name. He was also $64,000 behind on loans for his truck.
None of it proved anything on its own. But together, it gave investigators a reason to keep looking. The file grew thicker every month.
The family waited. They still wait for an answer today.
"""


# v0.4.96 Seven clean true-crime graphics (cinegfx/collections/truecrime_clean.py), in the style of the producer's
# reference video. A fictional case with one passage for each: the key fact, the sequence of events, the numbered
# list, the statement, the relationships, the place and the evidence.
TRUECRIME_CLEAN = """# The Orchard House — Clara Voss
**Recording date:** November 24, 2026
## Chapter 1 — The house
Clara Voss was last seen at the Hollow Creek Motel in Brandt, Oregon. The town was small and everybody knew her car.
Her family reported her missing the next afternoon. Nobody had heard from her since the weekend.

## Chapter 2 — The family
Detectives spoke first to her husband, Peter Voss, and then to her brother, Owen Hale. Both men said they had not seen her that week.
The house on Mill Road stayed dark. The neighbors kept their distance.

## Chapter 3 — The night
First, the porch light went out. Then a car pulled away from the house. Minutes later, a dog started barking. Finally, the street went quiet.
Nobody called the police that night. The neighbors said they thought it was nothing.

## Chapter 4 — The search
Investigators searched the house and seized three items: a laptop, a kitchen knife, and a pair of muddy boots.
The search took most of the day. The boots were sent to the state lab.

## Chapter 5 — The statement
“I never touched her and I was never in that house,” Peter Voss said later that week.
Detectives wrote down every word. They had heard the same story twice before.

## Chapter 6 — The lab
DNA on the boots matched a sample taken from Peter Voss.
The result came back in October. It changed the case overnight.

## Chapter 7 — The review
The review identified two accounts. They could not both be true.
Prosecutors spent the winter on the file. The trial date was set for spring.
"""


# v0.4.81 Six more football graphics (cinegfx/collections/football_more.py). Fictional players and clubs, written the
# way a narrator writes: the match, two strikers, the transfers, the honours, the clubs, the line-up.
FOOTBALL_MORE = """# The Number Nine — Dario Velez
## Chapter 1 — The night at Harbour Park
On April 6, 2010, Kingsport United beat Ashford City 4-1 at Harbour Park in the Champions League. Dario Velez scored in the 21st minute, again in the 37th minute and completed his hat-trick in the 42nd minute. Tomas Brandt added a fourth in the 88th minute.
The stadium shook for an hour after the final whistle. Nobody who was there has forgotten it. It was the night a city fell in love.
The newspapers ran out of words the next morning. Old supporters said they had never seen anything like it.

## Chapter 2 — Two strikers
Dario Velez scored 412 goals in 520 games and won 6 league titles. Marco Reyes scored 389 goals in 498 games and won 4 league titles.
For a decade the argument never stopped. Every bar in the country had an opinion. Neither man ever said a bad word about the other.
They met on the pitch more than twenty times. The rivalry made both of them better.

## Chapter 3 — The moves
In 2014, Dario Velez joined Valemont FC from Kingsport United for £85 million, a club-record fee. In 2019, he moved to Sporting Lagoa for £20 million.
The fans in Kingsport felt betrayed. Some of them burned their shirts outside the ground. Others simply wished him well.
Money had changed the game. Nobody could pretend otherwise any more.

## Chapter 4 — The cabinet
Over his career, Velez won 6 league titles, 3 Champions League trophies, 4 domestic cups and 2 Ballons d'Or.
Few players of his generation came close. Fewer still did it with such style. The trophies told only part of the story.
His old coach said the medals mattered less than the way he played.

## Chapter 5 — The road
Velez began his career at Sporting Lagoa in 2006. He joined Kingsport United in 2008, moved to Valemont FC in 2014 and returned to Sporting Lagoa in 2019.
He came home to the club that had believed in him first. The crowd sang his name before he touched the ball. It felt like the end of a long journey.
He retired two seasons later in front of his own people.

## Chapter 6 — The team
For the 2012 final, Kingsport United lined up in a 4-3-3 with Okafor in goal, Lindqvist, Duarte, Mensah and Petrov at the back, Brandt, Haller and Sousa in midfield, and Velez, Moreau and Adeyemi up front.
It was the best side the club ever had. Every one of them became a legend in the city.
People still recite the names in the pubs around the ground.
"""


# v0.4.81 Combat sports additions (cinegfx/collections/combat_more.py). Fictional fighters, wrestlers and events.
BOXING_MORE = """# Hard Rounds — Andre Cole
## Chapter 1 — The cards
Judge Lisa Ortega scored it 115-113 for Cole, Judge Ray Mendes had it 114-114, and Judge Paul Akers scored it 116-112 for Cole. Andre Cole won by majority decision.
The crowd booed for a long time. Lenko's corner said they had been robbed. Nobody left the arena happy.
The rematch was signed within a month.

## Chapter 2 — The record
Andre Cole retired in 2021 with a record of 41 wins, 2 losses and 1 draw, with 29 knockouts.
He walked away on his own terms. Few fighters ever manage that. He still trains young boxers in his old gym.
The sport did not forget him.

## Chapter 3 — The scales
At the weigh-in, Cole came in at 224 pounds, and Tomasz Lenko weighed 241 pounds.
The two men stared at each other for a full minute. Security had to step between them. The tension was real.
Nobody slept much that night.

## Chapter 4 — The finish
In the rematch, Cole knocked out Tomasz Lenko at 2:12 of the ninth round.
The arena exploded. Lenko's team rushed into the ring. It was over in a single punch.
Cole climbed the ropes and pointed at the crowd.

## Chapter 5 — The numbers
Cole landed 211 of 540 punches. Lenko landed 132 of 498 punches.
The numbers told the story of the night. One man had controlled the fight from the start.
Even the judges agreed on that.
"""

WRESTLING_MORE = """# The Warden — Rex Dalton
## Chapter 1 — The reigns
Rex Dalton held the Continental Championship for 412 days, from 2011 to 2012. His second reign lasted 287 days, and his third reign lasted 530 days.
No one in the company had carried the belt for longer. The fans called him the Warden. The name stuck for good.
He wore it with pride.

## Chapter 2 — The card
At Iron Summit 12, the card featured Rex Dalton against Kade Mercer in the main event, Nina Voss against Carla Reyes, and Jax Rourke versus Eli Stone.
The arena sold out in minutes. Fans travelled from across the country. It was the biggest night the promotion ever had.
The atmosphere was electric from the opening bell.

## Chapter 3 — The feud
In 2013, Dalton beat Kade Mercer at Iron Summit 9. In 2014, Mercer beat Dalton in a steel cage. In 2016, Dalton pinned Mercer at Iron Summit 12 to end their feud.
It was the story of a decade. Fans still argue about who was the better man.
Both of them say the other made their career.

## Chapter 4 — The count
By the end of his career, Dalton was a 9-time world champion and a 3-time Tag Team champion.
Only a handful of wrestlers have done more. His name hangs from the rafters today.
The younger wrestlers still talk about him.
"""


# v0.4.81 Entertainment additions (fictional singer, songs, film and figures): release timeline, chart run, awards,
# a social post and box office, one per paragraph opening.
ENTERTAINMENT_MORE = """# Velvet Hour — Lena Marsh
## Chapter 1 — The records
Lena Marsh released "Paper Moons" in 2009, "Velvet Hour" in 2012 and "Northern Lights" in 2016.
Each album sounded nothing like the last. Her label worried every time.
Her single "Glass Heart" debuted at number 40 on the Hot 100, climbed to number 7 and peaked at number one.
It stayed there through the summer. Radio could not get enough of it.

## Chapter 2 — The awards
Across her career, Lena Marsh received 14 Grammy nominations and won 6 of them.
The ceremony became her second home. She thanked her mother every time.
On March 3, 2019, she posted on social media: "I wrote this album in a hospital waiting room. Thank you for listening."
Fans called it her bravest moment. Nobody had known she was ill.

## Chapter 3 — The film
Her concert film, Velvet Hour Live, cost $18 million to make. It opened to $42 million in its first weekend and grossed $310 million worldwide.
Studios had passed on it twice. Nobody passed on her again.
The tour that followed sold out in minutes. She was everywhere that year.
"""


# v0.4.82 History, business, psychology and faith additions (fictional people, places, companies and figures; the one
# scripture quotation is the King James text of John 3:16). One graphic per paragraph opening.
HISTORY_MORE = """# The Last Crossing — Elias Varga
## Chapter 1 — The order
On 14 March 1848, the city of Brennholt woke to gunfire.
The garrison had expected nothing. By noon the square was full.
The telegram from the capital read: "Hold the bridge at all costs. No reinforcements are coming."
Nobody in the garrison slept that night. The bridge held until dawn.

## Chapter 2 — The march
Elias Varga led his regiment from Brennholt to Kassow, then to Telin, and on to the port of Marrow. It took them forty-one days.
Half the men never reached the sea. Those who did never spoke of it.
The officers kept no records of the dead. The families kept their own.

## Chapter 3 — The family
Elias Varga married Anna Roth in 1852. Their children were Karl, Mina and Josef.
The house in Marrow still stands. Their descendants live there today.
"""

BUSINESS_MORE = """# Cloud Harvest — Orbit Foods
## Chapter 1 — The money
Orbit Foods raised $2 million in a seed round in 2012, $15 million in a Series A in 2014 and $120 million in a Series C in 2017.
Investors queued at the door. The founders barely slept.
Revenue grew from $40 million in 2016 to $310 million in 2019 and $1.2 billion in 2022.
Few grocery start-ups had ever grown so fast. Then the market turned.

## Chapter 2 — The crash
On 9 May 2023, Orbit Foods shares fell 38 per cent in a single day, from $64 to $39.70.
Analysts called it a reckoning. Customers kept shopping.
In 2024, Orbit Foods was acquired by Halvorsen Group for $2.3 billion.
The founders left within the year. The brand lives on.
"""

PSYCHOLOGY_MORE = """# The Obedient Mind — Mara Quill
## Chapter 1 — The idea
Cognitive dissonance is the discomfort we feel when our actions contradict our beliefs.
We rarely notice it. We simply change the story we tell ourselves.
In a 1974 study at Halden University, Mara Quill followed 240 volunteers for six months and found that most of them rewrote their memories to match their choices.
The paper was cited thousands of times. Critics called it unsettling.

## Chapter 2 — The brain
The amygdala, the brain's alarm system, reacted before the volunteers were even aware of the choice.
Fear arrived first. Reasons came later.
By the end, 68 per cent of the volunteers defended a decision they had once called wrong.
Quill never forgot that number. Neither did her students.
"""

FAITH_MORE = """# The Road to the Mountain — Tomas Hale
## Chapter 1 — The word
The verse he carried everywhere was John 3:16: "For God so loved the world, that he gave his only begotten Son."
He wrote it inside every book he owned. He read it every morning.
The Monastery of Saint Aurel, built in 1126 on a cliff above the Varna valley, became his home.
Pilgrims still climb the stairs to its gate. The bells ring at dawn.

## Chapter 2 — The ages
The first chapel there was raised around 400 AD, the monastery walls in the 12th century, and the great library in 1650.
Each generation added something. Nothing was ever torn down.
"""


# kind of story (cinematic collection) -> [(niche, script)]: the examples, searched in this order
SCRIPTS = {
    "truecrime": [("truecrime", TRUECRIME), ("truecrime", TRUECRIME_MORE), ("truecrime", TRUECRIME_CLEAN)],
    "combat": [("boxing", COMBAT), ("boxing", BOXING_MORE), ("wrestling", WRESTLING_MORE)],
    "documentary": [("history", DOCUMENTARY_TIMELINE), ("business", DOCUMENTARY), ("history", HISTORY_MORE),
                    ("business", BUSINESS_MORE), ("psychology", PSYCHOLOGY_MORE), ("faith", FAITH_MORE)],
    "entertainment": [("entertainment", ENTERTAINMENT), ("entertainment", ENTERTAINMENT_MORE)],
    "football": [("football", FOOTBALL), ("football", FOOTBALL_MORE)],
}
SPORTS_SCRIPTS = [("football", SPORTS)]
CLASSIC_SCRIPTS = [("truecrime", TRUECRIME), ("truecrime", TRUECRIME_MORE)]  # findings, timeline, contrast, legal
