# Artwall gathers before the Curator judges

> **Status:** Accepted, on 2026-12-24. Since later that day, WikiArt is not asked any more for a description of a work that another source found. In three runs over 101 works, that took 38 to 52 lookups a run, of up to three requests each, and gave at most one description a run. Such a work is described by what Wikipedia or else the result itself tells.

What Artwall can find out about a work by fixed rules, it finds out before the Curator's model is asked. The model gets that as evidence with its request, decides, and goes on by itself only where judgment is needed.

Until now the model did all of it with tools. A run over 101 works on 2026-12-24 showed that it nearly always takes the same way:

- Every work began with reading it, looking at its picture, and searching the sources for its artist and title. 62 were recognized in that first search.
- 38 went on to the works of the artist, always after a search that recognized nothing, and with the artist's name as Artwall has it in 43 of 47 times. 16 were recognized there.
- 89 read about the match in Wikipedia, and 51 then looked in WikiArt.

That took a median of 8 requests to the model for each work, and at most 31. Each request carries all that came before it, such as a search with a median of 10,000 characters, of which one result matters once the work is recognized.

## How it works

A task can have something that gathers its evidence. The engine runs it within the time of the task, before the first request. For a work of art (`curator/curating/gathering.py`) that is, in this order:

1. what is stored about the work, what a save can change about it, and its picture when the model sees pictures
2. a search of the sources for the artist and title, then for the title alone, and then for the title without its ending, comparing pictures
3. the works of the artist in those sources, compared with the picture

It stops as soon as Artwall recognizes the work in a result by its artist. Then the model gets only the recognized results, the likeliest first, the pictures of the first three, and what Wikipedia or else the result itself tells about the first when the work needs a description. Otherwise it gets all that was found, the closest first.

- WikiArt, Wikipedia, and the web are left to the Curator while a work is not recognized. WikiArt answers only so often in an hour, and the other two need judgment.
- What fails is part of the evidence, and never ends the task. A silent source is left alone while Artwall gathers, and asked for all of it before the work is given up.
- A picture that comes with the evidence counts as looked at, as one from a tool does.
- While the hour of WikiArt is spent, a task goes on as if it were off. Only a match that Artwall confirmed counts then. Otherwise the work waits and is curated again, so that the limit loses no match. In a second run on 2026-12-24, 18 of 101 works stopped at WikiArt and started over, and 13 of them were then found elsewhere.
- The evidence is the last part of the request, because a model server can keep the start of a request for the next work.

Nothing changes about what confirms a match and what may be saved. The Curator still says which result is the same work, and Artwall checks it.

The same holds when the Curator saves: what Artwall can settle by fixed rules, it settles, and does not ask the model to do again. In the same run, 58 of the 101 works had a save refused or questioned, such as for a tag that is not in the lists or a description that is too long. Artwall now leaves such a tag out and cuts such a description after a whole sentence. It keeps the save, and tells the Curator what it changed, so that the notes can be right. It still refuses what needs judgment, such as a style that is not in the lists.

## Considered options

- **Telling the model in its goal to do all of this in one program:** small models forget steps, and a program that fails starts over.
- **Saving a recognized work without asking the model:** a recognized picture can be a copy, and the style, tags, notes, and description are the Curator's work.
- **Gathering from WikiArt and the web too:** simpler to tell, but it would use up the searches of the hour and the month for works that need none.

## Consequences

- Artwall searches with the words of the file, while a model leaves out what it takes for wrong. So the words are cleaned of what files add, such as the number of a copy, and the Curator can still search with others.
- The model is asked later in a task, so a slow source takes from its time. Each source gets a share, and 150 seconds are always left for the model.
- Tasks that a user asks for in their own words can start without evidence, or with their own.
